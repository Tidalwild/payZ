"""Stripe Link World for the Grok Bot shopping path.

Agent never calls Link. Allow creates the spend request. inspect_remote = retrieve.
apply returns None while Link Ask is out of band (user taps the Link app).
Live off unless PAYZ_LINK_LIVE=1 and link-cli is on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any, Optional

LANDED = frozenset({"succeeded"})
NOT_LANDED = frozenset({"denied", "expired", "failed", "canceled"})


def status_to_landed(status: str, approved_is_landing: bool = False) -> Optional[bool]:
    if status in LANDED:
        return True
    if approved_is_landing and status == "approved":
        return True
    if status in NOT_LANDED:
        return False
    return None


class RecordingLink:
    def __init__(self):
        self.reqs: dict[str, dict[str, Any]] = {}
        self._n = 0

    def create(self, merchant: str, cents: int, currency: str, context: str) -> str:
        self._n += 1
        rid = f"lsrq_rec_{self._n}"
        self.reqs[rid] = {
            "id": rid,
            "status": "pending_approval",
            "merchant_name": merchant,
            "amount": cents,
            "currency": currency.lower(),
            "context": context,
        }
        return rid

    def retrieve(self, rid: str) -> Optional[dict[str, Any]]:
        return self.reqs.get(rid)

    def set_status(self, rid: str, status: str) -> None:
        if rid in self.reqs:
            self.reqs[rid]["status"] = status


class LiveCli:
    def create(self, merchant: str, url: str, cents: int, currency: str, context: str) -> str:
        cmd = [
            "link-cli", "spend-request", "create",
            "--merchant-name", merchant,
            "--merchant-url", url or f"https://{merchant}",
            "--amount", str(cents),
            "--context", context,
            "--request-approval", "--format", "json",
        ]
        if not shutil.which("link-cli"):
            cmd = ["npx", "--yes", "@stripe/link-cli", *cmd[1:]]
        out = subprocess.check_output(cmd, text=True, timeout=60)
        data = json.loads(out)
        rid = data.get("id") or data.get("spend_request_id")
        if not rid:
            raise RuntimeError("link-cli create returned no id")
        return str(rid)

    def retrieve(self, rid: str) -> Optional[dict[str, Any]]:
        cmd = ["link-cli", "spend-request", "retrieve", rid, "--format", "json"]
        if not shutil.which("link-cli"):
            cmd = ["npx", "--yes", "@stripe/link-cli", *cmd[1:]]
        out = subprocess.check_output(cmd, text=True, timeout=60)
        return json.loads(out)


class LinkWorld:
    def __init__(self, live: bool = False, map_path=None):
        self.live = live and os.environ.get("PAYZ_LINK_LIVE") == "1"
        self.approved_is_landing = os.environ.get("PAYZ_LINK_APPROVED_IS_LANDING") == "1"
        self.map_path = map_path
        self.rec = RecordingLink()
        self.cli = LiveCli() if self.live else None
        self.by_attempt: dict[int, str] = {}
        self.last_error: str = ""
        if map_path:
            self._load()

    def apply(self, to: str, cents: int, attempt_id: int, merchant: str = "", currency: str = "USD"):
        name = merchant or to.lstrip("@")
        url = merchant if str(merchant).startswith("http") else (f"https://{name}" if "." in name else "")
        context = f"payZ attempt {attempt_id} to={to} cents={cents}"
        try:
            if self.live and self.cli:
                rid = self.cli.create(name, url, cents, currency, context)
            else:
                if self.live:
                    self.last_error = "PAYZ_LINK_LIVE set but link-cli missing"
                    return False
                rid = self.rec.create(name, cents, currency, context)
        except Exception as e:
            # Timeout / transport failure: money path unknown. Uncertain ≠ NotSent.
            self.last_error = str(e)
            return None
        self.by_attempt[attempt_id] = rid
        self._save()
        return None

    def inspect_remote(self, attempt_id: int) -> Optional[bool]:
        rid = self.by_attempt.get(attempt_id)
        if not rid:
            return None
        try:
            if self.live and self.cli:
                data = self.cli.retrieve(rid) or {}
            else:
                data = self.rec.retrieve(rid) or {}
        except Exception:
            return None
        return status_to_landed(str(data.get("status") or ""), self.approved_is_landing)

    def settle(self, attempt_id: int, landed: Optional[bool]) -> None:
        rid = self.by_attempt.get(attempt_id)
        if not rid or self.live:
            return
        if landed is True:
            self.rec.set_status(rid, "succeeded")
        elif landed is False:
            self.rec.set_status(rid, "denied")
        else:
            self.rec.set_status(rid, "pending_approval")

    def set_status(self, attempt_id: int, status: str) -> None:
        rid = self.by_attempt.get(attempt_id)
        if rid and not self.live:
            self.rec.set_status(rid, status)
            self._save()

    def _save(self) -> None:
        if not self.map_path:
            return
        payload = {
            "by_attempt": {str(k): v for k, v in self.by_attempt.items()},
            # Persist recording reqs so CLI inspect --link-status works across processes.
            "reqs": self.rec.reqs,
            "n": self.rec._n,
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
