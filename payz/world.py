"""World protocol. Stub records remote truth. Live rails stay unauthorized."""

from __future__ import annotations

from typing import Optional, Protocol


class World(Protocol):
    def apply(self, to: str, cents: int, attempt_id: int, merchant: str = "", currency: str = "USD"):
        """True=ack, False=refuse, None=drop ACK (Uncertain)."""

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        """True=landed, False=not landed, None=unknown. Kernel only closer."""


class StubWorld:
    def __init__(self, mode: str = "ack"):
        self.mode = mode
        self._remote: dict[int, Optional[bool]] = {}

    def apply(self, to: str, cents: int, attempt_id: int, merchant: str = "", currency: str = "USD"):
        if self.mode == "ack":
            self._remote[attempt_id] = True
            return True
        if self.mode == "refuse":
            self._remote[attempt_id] = False
            return False
        self._remote[attempt_id] = None
        return None

    def settle(self, attempt_id: int, landed: Optional[bool]) -> None:
        self._remote[attempt_id] = landed

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        return self._remote.get(attempt_id)
