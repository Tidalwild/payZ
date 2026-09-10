"""One map: grant → propose → ask → dispose → Sent | Uncertain | NotSent."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class Outcome(str, Enum):
    SENT = "Sent"
    NOT_SENT = "NotSent"
    UNCERTAIN = "Uncertain"
    REFUSED = "Refused"


class Refuse(str, Enum):
    NO_GRANT = "no_grant"
    OVER_CAP = "over_cap"
    NO_ASK = "no_ask"
    OPEN_UNCERTAIN = "open_uncertain"
    MODEL_DISPOSE = "model_dispose"


@dataclass(frozen=True)
class Grant:
    to: str
    max_cents: int
    max_uses: int


@dataclass(frozen=True)
class Propose:
    to: str
    cents: int
    by: str = "model"


@dataclass
class Attempt:
    id: int
    to: str
    cents: int
    outcome: Outcome
    note: str
    at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Kernel:
    """In-process disposer. Tape is jsonl. World is injected (stub or later binding)."""

    def __init__(self, tape: Path, world):
        self.tape = Path(tape)
        self.tape.parent.mkdir(parents=True, exist_ok=True)
        self.world = world
        self.grant: Optional[Grant] = None
        self.proposal: Optional[Propose] = None
        self.asked = False
        self.uses = 0
        self.attempts: list[Attempt] = []
        self._n = 0
        if self.tape.exists():
            for line in self.tape.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.attempts.append(Attempt(**row))
                    self._n = max(self._n, row["id"])

    def set_grant(self, grant: Grant) -> None:
        self.grant = grant
        self.uses = 0
        self.asked = False
        self.proposal = None

    def propose(self, p: Propose) -> dict[str, Any]:
        self.proposal = p
        self.asked = False
        return {"ok": True, "proposal": asdict(p), "next": "ask"}

    def ask(self, who: str) -> dict[str, Any]:
        if who == "model":
            return self._refuse(Refuse.MODEL_DISPOSE, "model cannot Ask")
        if self.proposal is None:
            return self._refuse(Refuse.NO_ASK, "nothing proposed")
        self.asked = True
        return {"ok": True, "asked": asdict(self.proposal), "next": "send"}

    def send(self, who: str = "kernel") -> dict[str, Any]:
        if who == "model":
            return self._refuse(Refuse.MODEL_DISPOSE, "model cannot dispose")
        if self.grant is None:
            return self._refuse(Refuse.NO_GRANT, "no grant")
        if self.proposal is None or not self.asked:
            return self._refuse(Refuse.NO_ASK, "Ask first")
        p = self.proposal
        if p.to != self.grant.to or p.cents > self.grant.max_cents:
            return self._refuse(Refuse.OVER_CAP, "cap is the spend, refuse whole")
        if self.uses >= self.grant.max_uses:
            return self._refuse(Refuse.OVER_CAP, "uses spent")
        if self._open_uncertain(p):
            return self._refuse(
                Refuse.OPEN_UNCERTAIN,
                "inspect or new Ask; do not retry Uncertain",
            )
        self._n += 1
        ack = self.world.apply(p.to, p.cents, self._n)
        if ack is True:
            outcome, note = Outcome.SENT, "ack"
            self.uses += 1
            self.asked = False
            self.proposal = None
        elif ack is False:
            outcome, note = Outcome.NOT_SENT, "world refused"
            self.asked = False
        else:
            outcome, note = Outcome.UNCERTAIN, "no ack"
            # keep ask spent; binding held — retry blocked until inspect
        att = Attempt(id=self._n, to=p.to, cents=p.cents, outcome=outcome, note=note)
        self._append(att)
        return {"ok": outcome != Outcome.REFUSED, "attempt": asdict(att)}

    def inspect(self, attempt_id: int, landed: Optional[bool]) -> dict[str, Any]:
        """Human/oracle: did this attempt land? Closes Uncertain without sending."""
        for i, a in enumerate(self.attempts):
            if a.id != attempt_id:
                continue
            if a.outcome != Outcome.UNCERTAIN:
                return {"ok": False, "error": "not Uncertain"}
            if landed is True:
                a.outcome = Outcome.SENT
                a.note = "inspected landed"
                self.uses += 1
            elif landed is False:
                a.outcome = Outcome.NOT_SENT
                a.note = "inspected not landed"
            else:
                return {"ok": False, "error": "still unknown"}
            self.attempts[i] = a
            self._rewrite()
            self.asked = False
            self.proposal = None
            return {"ok": True, "attempt": asdict(a)}
        return {"ok": False, "error": "missing attempt"}

    def log(self) -> list[dict[str, Any]]:
        return [asdict(a) for a in self.attempts]

    def dump_state(self) -> dict[str, Any]:
        return {
            "grant": asdict(self.grant) if self.grant else None,
            "proposal": asdict(self.proposal) if self.proposal else None,
            "asked": self.asked,
            "uses": self.uses,
        }

    def load_state(self, raw: dict[str, Any]) -> None:
        g = raw.get("grant")
        self.grant = Grant(**g) if g else None
        p = raw.get("proposal")
        self.proposal = Propose(**p) if p else None
        self.asked = bool(raw.get("asked"))
        self.uses = int(raw.get("uses") or 0)

    def _open_uncertain(self, p: Propose) -> bool:
        return any(
            a.outcome == Outcome.UNCERTAIN and a.to == p.to and a.cents == p.cents
            for a in self.attempts
        )

    def _refuse(self, kind: Refuse, note: str) -> dict[str, Any]:
        return {"ok": False, "refuse": kind.value, "note": note}

    def _append(self, att: Attempt) -> None:
        self.attempts.append(att)
        with self.tape.open("a") as f:
            f.write(json.dumps(asdict(att)) + "\n")

    def _rewrite(self) -> None:
        self.tape.write_text(
            "".join(json.dumps(asdict(a)) + "\n" for a in self.attempts)
        )
