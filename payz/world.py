"""World protocol. Stub only. Live rails live in world_link / world_xmoney."""

from __future__ import annotations

from typing import Optional, Protocol


class World(Protocol):
    def apply(self, to: str, cents: int, attempt_id: int):
        """True=ack, False=refuse, None=drop ACK (Uncertain)."""

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        """True=landed, False=not landed, None=unknown."""


class StubWorld:
    def __init__(self, mode: str = "ack"):
        self.mode = mode  # ack | drop | refuse

    def apply(self, to: str, cents: int, attempt_id: int):
        if self.mode == "ack":
            return True
        if self.mode == "refuse":
            return False
        return None

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        return None
