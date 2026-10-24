"""Card World — host vault Visa/Mastercard/Amex as Link alternative.

Agent never sees PAN/CVC. Allow arms a spend cite (brand+last4) → Uncertain.
Live off unless PAYZ_CARD_LIVE=1 and --world card-live. Live v0 is honest
"pending human checkout" arm (still Uncertain), not browser automation and
not a fake Sent.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from .card_vault import CardVault

LANDED = frozenset({"succeeded", "charged"})
NOT_LANDED = frozenset({"denied", "declined", "expired", "failed", "canceled"})


def status_to_landed(status: str) -> Optional[bool]:
    if status in LANDED:
        return True
    if status in NOT_LANDED:
        return False
    return None


class RecordingCard:
    def __init__(self):
        self.reqs: dict[str, dict[str, Any]] = {}
        self._n = 0

    def create(
        self,
        merchant: str,
        cents: int,
        currency: str,
        context: str,
        brand: str,
        last4: str,
        card_id: str,
        live_armed: bool = False,
    ) -> str:
        self._n += 1
        rid = f"card_rec_{self._n}" if not live_armed else f"card_live_{self._n}"
        self.reqs[rid] = {
            "id": rid,
            "status": "pending_checkout",
            "merchant_name": merchant,
            "amount": cents,
            "currency": currency.lower(),
            "context": context,
            "brand": brand,
            "last4": last4,
            "card_id": card_id,
            "live_armed": bool(live_armed),
        }
        return rid

    def retrieve(self, rid: str) -> Optional[dict[str, Any]]:
        return self.reqs.get(rid)

    def set_status(self, rid: str, status: str) -> None:
        if rid in self.reqs:
            self.reqs[rid]["status"] = status


class CardWorld:
    def __init__(
        self,
        live: bool = False,
        map_path: Optional[Path] = None,
        vault: Optional[CardVault] = None,
    ):
        # Live only when both --world card-live AND PAYZ_CARD_LIVE=1.
        self.want_live = bool(live)
        self.live = bool(live) and os.environ.get("PAYZ_CARD_LIVE") == "1"
        self.map_path = Path(map_path) if map_path else None
        self.vault = vault or CardVault()
        self.rec = RecordingCard()
        self.by_attempt: dict[int, str] = {}
        self.last_error: str = ""
        self.last_cite: dict[str, str] = {}
        if self.map_path:
            self._load()

    def apply(self, to: str, cents: int, attempt_id: int, merchant: str = "", currency: str = "USD"):
        name = merchant or to.lstrip("@")
        context = f"payZ card attempt {attempt_id} to={to} cents={cents}"
        # --world card-live without env flag: refuse create (NotSent), do not invent silent live.
        if self.want_live and not self.live:
            self.last_error = "PAYZ_CARD_LIVE not set; refuse live card create"
            return False
        pub = self.vault.active_public()
        if pub is None:
            self.last_error = "no active vault card; vault-add + vault-bind first"
            return False
        try:
            # Live v0: arm pending human checkout (Uncertain). No auto charge.
            rid = self.rec.create(
                name,
                cents,
                currency,
                context,
                brand=pub.brand,
                last4=pub.last4,
                card_id=pub.id,
                live_armed=self.live,
            )
        except Exception as e:
            self.last_error = str(e)
            return None  # Uncertain ≠ NotSent on transport/unknown failure
        self.by_attempt[attempt_id] = rid
        self.last_cite = {"brand": pub.brand, "last4": pub.last4, "card_id": pub.id}
        self._save()
        return None  # Uncertain until inspect

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        rid = self.by_attempt.get(attempt_id)
        if not rid:
            return None
        data = self.rec.retrieve(rid) or {}
        return status_to_landed(str(data.get("status") or ""))

    def settle(self, attempt_id: int, landed: Optional[bool]) -> None:
        rid = self.by_attempt.get(attempt_id)
        if not rid:
            return
        if landed is True:
            self.rec.set_status(rid, "succeeded")
        elif landed is False:
            self.rec.set_status(rid, "denied")
        else:
            self.rec.set_status(rid, "pending_checkout")
        self._save()

    def set_status(self, attempt_id: int, status: str) -> None:
        rid = self.by_attempt.get(attempt_id)
        if rid:
            self.rec.set_status(rid, status)
            self._save()

    def cite_for(self, attempt_id: int) -> dict[str, str]:
        """Public brand+last4 cite for an attempt. Never includes PAN/CVC."""
        rid = self.by_attempt.get(attempt_id)
        if not rid:
            return {}
        data = self.rec.retrieve(rid) or {}
        return {
            "brand": str(data.get("brand") or ""),
            "last4": str(data.get("last4") or ""),
            "card_id": str(data.get("card_id") or ""),
        }

    def _save(self) -> None:
        if not self.map_path:
            return
        payload = {
            "by_attempt": {str(k): v for k, v in self.by_attempt.items()},
            "reqs": self.rec.reqs,
            "n": self.rec._n,
            "last_cite": self.last_cite,
        }
        self.map_path.write_text(json.dumps(payload))

    def _load(self) -> None:
        if not self.map_path or not self.map_path.exists():
            return
        raw = json.loads(self.map_path.read_text())
        self.by_attempt = {int(k): v for k, v in raw.get("by_attempt", {}).items()}
        reqs = raw.get("reqs") or {}
        if isinstance(reqs, dict):
            self.rec.reqs = {str(k): v for k, v in reqs.items() if isinstance(v, dict)}
            self.rec._n = int(raw.get("n") or len(self.rec.reqs))
        cite = raw.get("last_cite") or {}
        if isinstance(cite, dict):
            self.last_cite = {str(k): str(v) for k, v in cite.items()}
