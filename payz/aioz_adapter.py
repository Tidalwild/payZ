"""aioZ ↔ payZ adapter. Lives in THIS repo only. Does not edit Tidalwild/aioZ.

Binding thesis
--------------
- Capability grant (aioZ) ≠ spend Grant (payZ). Two separate human asks.
- Agent seat may only POST /v1/propose on loopback.
- Allow / inspect stay human (or test harness with human token).
- Ledger pointer is a JSON cite: attempt_id + outcome (+ optional being/machine).
- HTTP envelope `{ok, pointer}` is what aioZ `cite_from_response` strips (#819).
- No Link plugin on Bot. No Stripe key on Bot. Recording Link first.

Typical flow (M2 acceptance)::

    adapter = AiozPayAdapter(base_url, agent_token, human_token)
    adapter.grant(...)          # human
    adapter.propose(...)        # agent
    allow = adapter.allow()     # human → Uncertain on Link recording
    # operator / recording settle status
    closed = adapter.inspect(attempt_id)
    pointer = ledger_pointer_from_attempt(closed["attempt"])
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from typing import Any, Optional

from .world_link import NOT_LANDED, status_to_landed


# Locked to aioZ userspace/payz_cite.POINTER_FIELDS (cite_from_response strip).
POINTER_FIELDS = (
    "attempt_id",
    "outcome",
    "source",
    "being_id",
    "machine_id",
    "to",
    "cents",
    "note",
)


@dataclass(frozen=True)
class LedgerPointer:
    """Cite for an aioZ ledger row. Pointer only — money stays in payZ."""

    attempt_id: int
    outcome: str
    source: str = "payZ"
    being_id: str = ""
    machine_id: str = ""
    to: str = ""
    cents: int = 0
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        return {k: raw[k] for k in POINTER_FIELDS}

    def to_json(self) -> str:
        # Preserve POINTER_FIELDS order (do not sort_keys).
        return json.dumps(self.to_dict(), ensure_ascii=False)


def _outcome_str(raw: Any) -> str:
    if raw is None:
        return ""
    if hasattr(raw, "value"):
        return str(raw.value)
    return str(raw)


def ledger_pointer_from_attempt(attempt: dict[str, Any], source: str = "payZ") -> LedgerPointer:
    return LedgerPointer(
        attempt_id=int(attempt["id"]),
        outcome=_outcome_str(attempt.get("outcome")),
        source=source,
        being_id=str(attempt.get("being_id") or ""),
        machine_id=str(attempt.get("machine_id") or ""),
        to=str(attempt.get("to") or ""),
        cents=int(attempt.get("cents") or 0),
        note=str(attempt.get("note") or ""),
    )


def map_link_status(status: str, approved_is_landing: bool = False) -> Optional[bool]:
    """succeeded→True(Sent); denied/expired/canceled/failed→False(NotSent);
    pending_approval/approved→None(still unknown) unless approved_is_landing.
    """
    return status_to_landed(str(status or ""), approved_is_landing)


def outcome_from_link_status(status: str, approved_is_landing: bool = False) -> str:
    landed = map_link_status(status, approved_is_landing)
    if landed is True:
        return "Sent"
    if landed is False:
        return "NotSent"
    return "Uncertain"


class AiozPayAdapter:
    """Thin HTTP client for the agent seat → propose loopback path."""

    def __init__(
        self,
        base_url: str,
        agent_token: str,
        human_token: Optional[str] = None,
        timeout: float = 10.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.agent_token = agent_token
        self.human_token = human_token
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        seat: str,
        token: str,
        body: Optional[dict[str, Any]] = None,
    ) -> tuple[int, dict[str, Any]]:
        url = f"{self.base_url}{path}"
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("content-type", "application/json")
        req.add_header("x-payz-seat", seat)
        req.add_header("x-payz-token", token)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode() or "{}"
                return resp.status, json.loads(raw)
        except urllib.error.HTTPError as e:
            try:
                raw = e.read().decode() or "{}"
            finally:
                e.close()
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = {"ok": False, "error": raw}
            return e.code, payload

    def propose(
        self,
        to: str,
        cents: int,
        merchant: str = "",
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Agent seat only. Never Allow."""
        code, out = self._request(
            "POST",
            "/v1/propose",
            "agent",
            self.agent_token,
            {
                "to": to,
                "cents": cents,
                "merchant": merchant,
                "currency": currency,
            },
        )
        out = dict(out)
        out["_http"] = code
        return out

    def _human(self) -> str:
        if not self.human_token:
            raise RuntimeError("human_token required for grant/allow/inspect/pocket")
        return self.human_token

    def grant(self, to: str, cents: int, uses: int = 1) -> dict[str, Any]:
        code, out = self._request(
            "POST",
            "/v1/grant",
            "human",
            self._human(),
            {"to": to, "cents": cents, "uses": uses},
        )
        out = dict(out)
        out["_http"] = code
        return out

    def allow(self) -> dict[str, Any]:
        code, out = self._request("POST", "/v1/allow", "human", self._human(), {})
        out = dict(out)
        out["_http"] = code
        return out

    def inspect(self, attempt_id: int) -> dict[str, Any]:
        code, out = self._request(
            "POST",
            "/v1/inspect",
            "human",
            self._human(),
            {"id": attempt_id},
        )
        out = dict(out)
        out["_http"] = code
        return out

    def bind_pocket(
        self,
        being_id: str,
        machine_id: str,
        cap_cents: int,
    ) -> dict[str, Any]:
        code, out = self._request(
            "POST",
            "/v1/pocket/bind",
            "human",
            self._human(),
            {
                "being_id": being_id,
                "machine_id": machine_id,
                "cap_cents": cap_cents,
            },
        )
        out = dict(out)
        out["_http"] = code
        return out

    def freeze_pocket(self) -> dict[str, Any]:
        code, out = self._request("POST", "/v1/pocket/freeze", "human", self._human(), {})
        out = dict(out)
        out["_http"] = code
        return out

    def thaw_pocket(self) -> dict[str, Any]:
        code, out = self._request("POST", "/v1/pocket/thaw", "human", self._human(), {})
        out = dict(out)
        out["_http"] = code
        return out

    def state(self, as_agent: bool = True) -> dict[str, Any]:
        seat = "agent" if as_agent else "human"
        token = self.agent_token if as_agent else self._human()
        code, out = self._request("GET", "/v1/state", seat, token, None)
        out = dict(out)
        out["_http"] = code
        return out

    def pointer(self, attempt_id: int) -> dict[str, Any]:
        """Human-token GET /v1/pointer — aioZ cites this JSON; does not import payZ."""
        code, out = self._request(
            "GET",
            f"/v1/pointer?id={int(attempt_id)}",
            "human",
            self._human(),
            None,
        )
        out = dict(out)
        out["_http"] = code
        return out

    def pointer_after_inspect(self, attempt_id: int) -> tuple[dict[str, Any], Optional[LedgerPointer]]:
        closed = self.inspect(attempt_id)
        att = closed.get("attempt")
        if not closed.get("ok") or not isinstance(att, dict):
            return closed, None
        return closed, ledger_pointer_from_attempt(att)


# Re-export closed Link status sets for docs/scripts.
LINK_SENT = frozenset({"succeeded"})
LINK_NOT_SENT = NOT_LANDED
LINK_STILL_UNKNOWN = frozenset({"pending_approval", "approved"})

__all__ = [
    "POINTER_FIELDS",
    "LedgerPointer",
    "ledger_pointer_from_attempt",
    "map_link_status",
    "outcome_from_link_status",
    "AiozPayAdapter",
]

