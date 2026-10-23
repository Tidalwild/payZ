"""One map: grant → propose → ask → dispose → Sent | Uncertain | NotSent."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from .pocket import Pocket, valid_pocket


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
    BAD_PROPOSE = "bad_propose"
    POCKET_FROZEN = "pocket_frozen"
    POCKET_OVER_CAP = "pocket_over_cap"
    BAD_POCKET = "bad_pocket"


@dataclass(frozen=True)
class Grant:
    to: str
    max_cents: int
    max_uses: int


@dataclass(frozen=True)
class Propose:
    to: str
    cents: int
    merchant: str = ""
    currency: str = "USD"
    by: str = "model"


def _valid_to(to: str) -> bool:
    return bool(str(to or "").strip())


def _valid_cents(cents: int) -> bool:
    return isinstance(cents, int) and cents > 0


@dataclass
class Attempt:
    id: int
    to: str
    cents: int
    outcome: Outcome
    note: str
    merchant: str = ""
    currency: str = "USD"
    being_id: str = ""
    machine_id: str = ""
    at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def _attempt_from_row(row: dict[str, Any]) -> Attempt:
    row = dict(row)
    row.setdefault("merchant", "")
    row.setdefault("currency", "USD")
    row.setdefault("being_id", "")
    row.setdefault("machine_id", "")
    if isinstance(row.get("outcome"), str):
        row["outcome"] = Outcome(row["outcome"])
    return Attempt(**row)


class Kernel:
    """In-process disposer. Tape is jsonl. World is injected."""

    def __init__(self, tape: Path, world):
        self.tape = Path(tape)
        self.tape.parent.mkdir(parents=True, exist_ok=True)
        self.world = world
        self.grant: Optional[Grant] = None
        self.proposal: Optional[Propose] = None
        self.asked = False
        self.uses = 0
        self.attempts: list[Attempt] = []
        self.pocket: Optional[Pocket] = None
        self._n = 0
        self._last_ask_n = 0
        if self.tape.exists():
            for line in self.tape.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.attempts.append(_attempt_from_row(row))
                    self._n = max(self._n, row["id"])

    def bind_pocket(self, pocket: Pocket) -> dict:
        if not valid_pocket(pocket.being_id, pocket.machine_id, pocket.cap_cents):
            return self._refuse(Refuse.BAD_POCKET, "being_id, machine_id, and positive cap_cents required")
        self.pocket = Pocket(
            being_id=str(pocket.being_id).strip(),
            machine_id=str(pocket.machine_id).strip(),
            cap_cents=int(pocket.cap_cents),
            spent_cents=int(pocket.spent_cents or 0),
            frozen=bool(pocket.frozen),
        )
        return {"ok": True, "pocket": self.pocket.as_dict()}

    def freeze_pocket(self) -> dict:
        if self.pocket is None:
            return self._refuse(Refuse.BAD_POCKET, "no pocket bound")
        self.pocket.freeze()
        return {"ok": True, "pocket": self.pocket.as_dict()}

    def thaw_pocket(self, who: str) -> dict:
        if who != "human":
            return self._refuse(Refuse.MODEL_DISPOSE, "only a human may thaw")
        if self.pocket is None:
            return self._refuse(Refuse.BAD_POCKET, "no pocket bound")
        self.pocket.thaw()
        return {"ok": True, "pocket": self.pocket.as_dict()}

    def set_grant(self, grant: Grant) -> dict:
        """New grant. Resets uses. Does not recount old tape."""
        if not _valid_to(grant.to) or not _valid_cents(grant.max_cents) or grant.max_uses < 1:
            return self._refuse(Refuse.BAD_PROPOSE, "grant needs non-empty to, positive cents, uses >= 1")
        self.grant = grant
        self.uses = 0
        self.asked = False
        self.proposal = None
        self._last_ask_n = 0
        return {"ok": True, "grant": asdict(grant)}

    def propose(self, p: Propose) -> dict[str, Any]:
        if not _valid_to(p.to) or not _valid_cents(p.cents):
            return self._refuse(Refuse.BAD_PROPOSE, "non-empty recipient and positive cents required")
        self.proposal = p
        self.asked = False
        return {"ok": True, "proposal": asdict(p), "next": "ask"}

    def ask(self, who: str) -> dict[str, Any]:
        if who != "human":
            return self._refuse(Refuse.MODEL_DISPOSE, "only a human may Ask")
        if self.proposal is None:
            return self._refuse(Refuse.NO_ASK, "nothing proposed")
        pending = self._open_uncertain(self.proposal)
        self.asked = True
        self._last_ask_n = self._n
        out: dict[str, Any] = {
            "ok": True,
            "asked": asdict(self.proposal),
            "next": "allow",
        }
        if pending:
            out["maybe_double"] = True
            out["note"] = "prior Uncertain kept; this Ask authorizes a new attempt id"
        return out

    def send(self, who: str = "kernel") -> dict[str, Any]:
        if who != "kernel":
            return self._refuse(Refuse.MODEL_DISPOSE, "only the kernel process may dispose")
        if self.grant is None:
            return self._refuse(Refuse.NO_GRANT, "no grant")
        if self.proposal is None or not self.asked:
            return self._refuse(Refuse.NO_ASK, "Ask first")
        p = self.proposal
        if p.to != self.grant.to or p.cents > self.grant.max_cents:
            return self._refuse(Refuse.OVER_CAP, "cap is the spend, refuse whole")
        if self.uses >= self.grant.max_uses:
            return self._refuse(Refuse.OVER_CAP, "uses spent")
        if self.pocket is not None:
            kind = self.pocket.refuse_send(p.cents)
            if kind == "pocket_frozen":
                return self._refuse(Refuse.POCKET_FROZEN, "pocket freeze kill-switch; thaw human-only")
            if kind == "pocket_over_cap":
                return self._refuse(Refuse.POCKET_OVER_CAP, "pocket cap is the spend, refuse whole")
            if kind == "bad_propose":
                return self._refuse(Refuse.BAD_PROPOSE, "non-empty recipient and positive cents required")
        if self._open_uncertain(p):
            return self._refuse(
                Refuse.OPEN_UNCERTAIN,
                "inspect or new Ask; do not retry Uncertain",
            )
        if not _valid_to(p.to) or not _valid_cents(p.cents):
            return self._refuse(Refuse.BAD_PROPOSE, "non-empty recipient and positive cents required")
        self._n += 1
        ack = self.world.apply(
            p.to, p.cents, self._n, merchant=p.merchant, currency=p.currency
        )
        being = self.pocket.being_id if self.pocket else ""
        machine = self.pocket.machine_id if self.pocket else ""
        if ack is True:
            outcome, note = Outcome.SENT, "ack"
            self.uses += 1
            self.asked = False
            self.proposal = None
            if self.pocket is not None:
                self.pocket.record_sent(p.cents)
        elif ack is False:
            outcome, note = Outcome.NOT_SENT, "world refused"
            self.asked = False
        else:
            outcome, note = Outcome.UNCERTAIN, "no ack"
        att = Attempt(
            id=self._n,
            to=p.to,
            cents=p.cents,
            merchant=p.merchant,
            currency=p.currency,
            being_id=being,
            machine_id=machine,
            outcome=outcome,
            note=note,
        )
        self._append(att)
        return {"ok": outcome != Outcome.REFUSED, "attempt": asdict(att)}

    def inspect(self, attempt_id: int) -> dict[str, Any]:
        """Close Uncertain only from world.inspect_remote. No human landed flag."""
        for i, a in enumerate(self.attempts):
            if a.id != attempt_id:
                continue
            if a.outcome != Outcome.UNCERTAIN:
                return {"ok": False, "error": "not Uncertain"}
            try:
                landed = self.world.inspect_remote(attempt_id)
            except NotImplementedError:
                return {
                    "ok": False,
                    "error": "rail_unauthorized",
                    "note": "inspect_remote not implemented; Uncertain stays",
                }
            if landed is True:
                a.outcome = Outcome.SENT
                a.note = "remote landed"
                self.uses += 1
                if self.pocket is not None:
                    self.pocket.record_sent(a.cents)
            elif landed is False:
                a.outcome = Outcome.NOT_SENT
                a.note = "remote not landed"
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
            "_last_ask_n": self._last_ask_n,
            "pocket": self.pocket.as_dict() if self.pocket else None,
        }

    def load_state(self, raw: dict[str, Any]) -> None:
        g = raw.get("grant")
        self.grant = Grant(**g) if g else None
        p = raw.get("proposal")
        if p:
            p = dict(p)
            p.setdefault("merchant", "")
            p.setdefault("currency", "USD")
            self.proposal = Propose(**p)
        else:
            self.proposal = None
        self.asked = bool(raw.get("asked"))
        self.uses = int(raw.get("uses") or 0)
        self._last_ask_n = int(raw.get("_last_ask_n") or 0)
        pk = raw.get("pocket")
        self.pocket = Pocket.from_dict(pk) if pk else None
        self._sync_uses_from_tape()

    def _landed_for_grant(self) -> int:
        if self.grant is None:
            return 0
        return sum(
            1
            for a in self.attempts
            if a.outcome == Outcome.SENT and a.to == self.grant.to
        )

    def _sync_uses_from_tape(self) -> None:
        """Session restore only. Never called from set_grant."""
        landed = self._landed_for_grant()
        if landed > self.uses:
            self.uses = landed

    def _same_pay(self, a: Attempt, p: Propose) -> bool:
        return (
            a.to == p.to
            and a.cents == p.cents
            and a.merchant == p.merchant
            and a.currency == p.currency
        )

    def _open_uncertain(self, p: Propose) -> bool:
        return any(
            a.outcome == Outcome.UNCERTAIN
            and self._same_pay(a, p)
            and a.id > self._last_ask_n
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
