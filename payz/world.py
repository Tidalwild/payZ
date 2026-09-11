"""World protocol. Stub records remote truth. Live rails stay unauthorized."""

from __future__ import annotations

from typing import Optional, Protocol


class World(Protocol):
    def apply(self, to: str, cents: int, attempt_id: int):
        """True=ack, False=refuse, None=drop ACK (Uncertain)."""

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        """True=landed, False=not landed, None=unknown. Kernel only closer."""


class StubWorld:
    """In-memory rail. apply writes the first report; settle is late truth."""

    def __init__(self, mode: str = "ack"):
        self.mode = mode  # ack | drop | refuse
        self._remote: dict[int, Optional[bool]] = {}

    def apply(self, to: str, cents: int, attempt_id: int):
        if self.mode == "ack":
            self._remote[attempt_id] = True
            return True
        if self.mode == "refuse":
            self._remote[attempt_id] = False
            return False
        self._remote[attempt_id] = None
        return None

    def settle(self, attempt_id: int, landed: Optional[bool]) -> None:
        """Harness only: the rail later knows. Not a human override on the kernel."""
        self._remote[attempt_id] = landed

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        return self._remote.get(attempt_id)
