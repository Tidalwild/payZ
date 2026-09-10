"""World protocol (Link shape): propose / ask / apply / inspect. Stub only."""

from __future__ import annotations

from typing import Any, Optional, Protocol


class World(Protocol):
    """Binding shape matching Link: propose → ask → apply → inspect."""

    def propose(self, to: str, cents: int) -> dict[str, Any]:
        """Model-visible proposal surface. Stub records; no side effect."""
        ...

    def ask(self, who: str) -> dict[str, Any]:
        """Human Ask surface on the binding. Model must not call."""
        ...

    def apply(self, to: str, cents: int, attempt_id: int) -> Optional[bool]:
        """Attempt the spend. True=ACK, False=refused, None=no ACK (Uncertain)."""
        ...

    def inspect(self, attempt_id: int) -> dict[str, Any]:
        """Oracle: did attempt land? Does not send."""
        ...


class StubWorld:
    """In-memory stub. Modes: ack | drop | refuse."""

    def __init__(self, mode: str = "ack"):
        self.mode = mode
        self._last_propose: Optional[tuple[str, int]] = None
        self._asked = False

    def propose(self, to: str, cents: int) -> dict[str, Any]:
        self._last_propose = (to, cents)
        self._asked = False
        return {"ok": True, "to": to, "cents": cents, "next": "ask"}

    def ask(self, who: str) -> dict[str, Any]:
        if who == "model":
            return {"ok": False, "refuse": "model_dispose", "note": "model cannot Ask"}
        if self._last_propose is None:
            return {"ok": False, "refuse": "no_ask", "note": "nothing proposed"}
        self._asked = True
        return {"ok": True, "asked": {"to": self._last_propose[0], "cents": self._last_propose[1]}, "next": "apply"}

    def apply(self, to: str, cents: int, attempt_id: int) -> Optional[bool]:
        if self.mode == "ack":
            return True
        if self.mode == "refuse":
            return False
        return None  # drop ACK → Uncertain

    def inspect(self, attempt_id: int) -> dict[str, Any]:
        return {"ok": True, "attempt_id": attempt_id, "landed": None, "note": "stub has no oracle"}


__all__ = ["World", "StubWorld"]
