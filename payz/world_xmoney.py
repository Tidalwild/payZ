"""X Money rail. API unpublished. Not implemented."""

from typing import Optional


class XMoneyWorld:
    def apply(self, to: str, cents: int, attempt_id: int):
        raise NotImplementedError("live X Money is unauthorized")

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        raise NotImplementedError("live X Money is unauthorized")
