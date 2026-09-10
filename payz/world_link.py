"""Stripe Link rail. Not implemented. No OAuth, no keys."""

from typing import Optional


class LinkWorld:
    def apply(self, to: str, cents: int, attempt_id: int):
        raise NotImplementedError("live Link is unauthorized")

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        raise NotImplementedError("live Link is unauthorized")
