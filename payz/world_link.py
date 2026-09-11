"""Stripe Link rail. Not implemented. No OAuth, no keys.

Predicted closer, if separately authorized:
  apply  -> spendRequests.create + requestApproval (Ask is still the kernel)
  inspect_remote -> spendRequests.retrieve
    succeeded / approved+paid -> True
    denied / expired / failed / canceled -> False
    pending_approval / created / requires_action -> None

Do not copy @stripe/link-sdk into this process until a founder binding lands.
The SDK shape is not a license to call Stripe.
"""

from typing import Optional


class LinkWorld:
    def apply(self, to: str, cents: int, attempt_id: int):
        raise NotImplementedError("live Link is unauthorized")

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        raise NotImplementedError("live Link is unauthorized")
