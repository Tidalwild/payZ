"""Per being/machine pocket: cap + freeze kill-switch.

Freeze blocks Allow/send. Thaw is human-only (enforced at the console).
Pocket id is written onto every Attempt row so the tape cites who/where.
Still Stub or Link recording — no X Money.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional


@dataclass
class Pocket:
    being_id: str
    machine_id: str
    cap_cents: int
    spent_cents: int = 0
    frozen: bool = False

    def remaining(self) -> int:
        return max(0, int(self.cap_cents) - int(self.spent_cents))

    def refuse_send(self, cents: int) -> Optional[str]:
        """Return refuse kind, or None if Allow may proceed."""
        if self.frozen:
            return "pocket_frozen"
        if not isinstance(cents, int) or cents <= 0:
            return "bad_propose"
        if cents > self.remaining():
            return "pocket_over_cap"
        return None

    def record_sent(self, cents: int) -> None:
        self.spent_cents = int(self.spent_cents) + int(cents)

    def freeze(self) -> None:
        self.frozen = True

    def thaw(self) -> None:
        self.frozen = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Pocket":
        return cls(
            being_id=str(raw.get("being_id") or ""),
            machine_id=str(raw.get("machine_id") or ""),
            cap_cents=int(raw.get("cap_cents") or 0),
            spent_cents=int(raw.get("spent_cents") or 0),
            frozen=bool(raw.get("frozen")),
        )


def valid_pocket(being_id: str, machine_id: str, cap_cents: int) -> bool:
    return bool(str(being_id or "").strip()) and bool(str(machine_id or "").strip()) and isinstance(cap_cents, int) and cap_cents > 0
