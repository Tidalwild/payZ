"""X Money binding — signatures only. No live keys, no network."""

from __future__ import annotations

from typing import Any, Optional


class XMoneyWorld:
    """Future X Money adapter. NotImplemented until authorized."""

    def propose(self, to: str, cents: int) -> dict[str, Any]:
        raise NotImplementedError("XMoneyWorld.propose: no live binding")

    def ask(self, who: str) -> dict[str, Any]:
        raise NotImplementedError("XMoneyWorld.ask: no live binding")

    def apply(self, to: str, cents: int, attempt_id: int) -> Optional[bool]:
        raise NotImplementedError("XMoneyWorld.apply: no live binding")

    def inspect(self, attempt_id: int) -> dict[str, Any]:
        raise NotImplementedError("XMoneyWorld.inspect: no live binding")
