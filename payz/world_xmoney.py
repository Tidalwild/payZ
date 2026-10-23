"""X Money rail. Agent API unpublished. Not implemented.

X Money (X Payments LLC, deposits at Cross River Bank) is a consumer
account + creator payouts as of 2026-09. That is not a send/inspect
agent API. docs.xmoney.com is a different company.

Until X publishes connect-agent send + retrieve-by-idempotency-key,
this file stays a signature. Do not infer endpoints from the consumer app.
"""

from typing import Optional


class XMoneyWorld:
    def apply(self, to: str, cents: int, attempt_id: int, merchant: str = "", currency: str = "USD"):
        raise NotImplementedError("live X Money is unauthorized")

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        raise NotImplementedError("live X Money is unauthorized")
