"""Host card vault. Visa / Mastercard / Amex under ~/.payz/cards/ (0600).

Secrets (PAN/CVC) never leave the host vault API surface that agents see —
public_view() returns brand + last4 (+ exp/holder) only. No Grok Bot vault
dependency: this is payZ's own host store.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional


BRANDS = frozenset({"visa", "mastercard", "amex"})


@dataclass
class CardPublic:
    id: str
    brand: str
    last4: str
    exp_month: int
    exp_year: int
    holder: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CardRecord:
    id: str
    brand: str
    last4: str
    exp_month: int
    exp_year: int
    holder: str
    pan: str
    cvc: str

    def public(self) -> CardPublic:
        return CardPublic(
            id=self.id,
            brand=self.brand,
            last4=self.last4,
            exp_month=self.exp_month,
            exp_year=self.exp_year,
            holder=self.holder,
        )


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def detect_brand(pan: str) -> str:
    d = _digits(pan)
    if not d:
        raise ValueError("empty pan")
    if d.startswith(("34", "37")) and len(d) == 15:
        return "amex"
    if d[0] == "4" and len(d) in (13, 16, 19):
        return "visa"
    # Mastercard: 51-55 or 2221-2720
    if len(d) == 16:
        two = int(d[:2])
        four = int(d[:4])
        if 51 <= two <= 55 or 2221 <= four <= 2720:
            return "mastercard"
    raise ValueError("unsupported brand or length (visa/mastercard/amex only)")


def _luhn_ok(pan: str) -> bool:
    d = _digits(pan)
    if not d.isdigit():
        return False
    total = 0
    alt = False
    for ch in reversed(d):
        n = ord(ch) - 48
        if alt:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        alt = not alt
    return total % 10 == 0


def validate_pan(pan: str) -> tuple[str, str, str]:
    """Return (brand, last4, digits). Raises ValueError on bad input."""
    d = _digits(pan)
    brand = detect_brand(d)
    if not _luhn_ok(d):
        raise ValueError("pan failed luhn check")
    return brand, d[-4:], d


class CardVault:
    """Filesystem vault. Default root: ~/.payz/cards."""

    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root else Path.home() / ".payz" / "cards"
        self.root.mkdir(parents=True, exist_ok=True)
        self._chmod_dir(self.root)
        self._meta = self.root / "meta.json"

    @staticmethod
    def _chmod_dir(path: Path) -> None:
        try:
            os.chmod(path, stat.S_IRWXU)  # 0700
        except OSError:
            pass

    @staticmethod
    def _chmod_file(path: Path) -> None:
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0600
        except OSError:
            pass

    def _card_path(self, card_id: str) -> Path:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", card_id or ""):
            raise ValueError("bad card id")
        return self.root / f"{card_id}.json"

    def _read_meta(self) -> dict[str, Any]:
        if not self._meta.exists():
            return {"active_id": None}
        return json.loads(self._meta.read_text())

    def _write_meta(self, data: dict[str, Any]) -> None:
        self._meta.write_text(json.dumps(data, indent=2) + "\n")
        self._chmod_file(self._meta)

    def _load_record(self, card_id: str) -> CardRecord:
        path = self._card_path(card_id)
        if not path.exists():
            raise KeyError(f"missing card {card_id}")
        raw = json.loads(path.read_text())
        return CardRecord(
            id=str(raw["id"]),
            brand=str(raw["brand"]),
            last4=str(raw["last4"]),
            exp_month=int(raw["exp_month"]),
            exp_year=int(raw["exp_year"]),
            holder=str(raw.get("holder") or ""),
            pan=str(raw["pan"]),
            cvc=str(raw.get("cvc") or ""),
        )

    def _write_record(self, rec: CardRecord) -> None:
        path = self._card_path(rec.id)
        payload = {
            "id": rec.id,
            "brand": rec.brand,
            "last4": rec.last4,
            "exp_month": rec.exp_month,
            "exp_year": rec.exp_year,
            "holder": rec.holder,
            "pan": rec.pan,
            "cvc": rec.cvc,
        }
        path.write_text(json.dumps(payload, indent=2) + "\n")
        self._chmod_file(path)

    def add(
        self,
        pan: str,
        exp_month: int,
        exp_year: int,
        cvc: str = "",
        holder: str = "",
        card_id: Optional[str] = None,
        make_active: bool = True,
    ) -> CardPublic:
        brand, last4, digits = validate_pan(pan)
        if not (1 <= int(exp_month) <= 12):
            raise ValueError("exp_month must be 1..12")
        if int(exp_year) < 2000 or int(exp_year) > 2100:
            raise ValueError("exp_year out of range")
        cvc_d = _digits(cvc)
        if cvc_d:
            if brand == "amex" and len(cvc_d) != 4:
                raise ValueError("amex cvc must be 4 digits")
            if brand != "amex" and len(cvc_d) != 3:
                raise ValueError("visa/mastercard cvc must be 3 digits")
        cid = card_id or f"card_{secrets.token_hex(4)}"
        if self._card_path(cid).exists():
            raise ValueError(f"card id already exists: {cid}")
        rec = CardRecord(
            id=cid,
            brand=brand,
            last4=last4,
            exp_month=int(exp_month),
            exp_year=int(exp_year),
            holder=str(holder or "").strip(),
            pan=digits,
            cvc=cvc_d,
        )
        self._write_record(rec)
        if make_active:
            self.bind(cid)
        return rec.public()

    def list_public(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        active = self.active_id()
        seen: set[str] = set()
        for path in sorted(self.root.glob("*.json")):
            if path.name == "meta.json":
                continue
            try:
                raw = json.loads(path.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            cid = str(raw.get("id") or path.stem)
            if cid in seen:
                continue
            seen.add(cid)
            # Never include pan/cvc even if present on disk.
            out.append(
                {
                    "id": cid,
                    "brand": str(raw.get("brand") or ""),
                    "last4": str(raw.get("last4") or ""),
                    "exp_month": int(raw.get("exp_month") or 0),
                    "exp_year": int(raw.get("exp_year") or 0),
                    "holder": str(raw.get("holder") or ""),
                    "active": cid == active,
                }
            )
        return out

    def remove(self, card_id: str) -> None:
        path = self._card_path(card_id)
        if not path.exists():
            raise KeyError(f"missing card {card_id}")
        path.unlink()
        meta = self._read_meta()
        if meta.get("active_id") == card_id:
            meta["active_id"] = None
            self._write_meta(meta)

    def bind(self, card_id: str) -> CardPublic:
        rec = self._load_record(card_id)
        self._write_meta({"active_id": card_id})
        return rec.public()

    def active_id(self) -> Optional[str]:
        return self._read_meta().get("active_id")

    def active_public(self) -> Optional[CardPublic]:
        cid = self.active_id()
        if not cid:
            return None
        try:
            return self._load_record(cid).public()
        except KeyError:
            return None

    def host_secret(self, card_id: Optional[str] = None) -> dict[str, str]:
        """HOST ONLY — full PAN/CVC for checkout fill on the kernel machine.

        Never call from agent seat, never put in pointer/tape/API responses.
        """
        cid = card_id or self.active_id()
        if not cid:
            raise KeyError("no active card")
        rec = self._load_record(cid)
        return {
            "id": rec.id,
            "brand": rec.brand,
            "last4": rec.last4,
            "exp_month": str(rec.exp_month),
            "exp_year": str(rec.exp_year),
            "holder": rec.holder,
            "pan": rec.pan,
            "cvc": rec.cvc,
        }
