# aioZ adapter (payZ side)

Module: `payz/aioz_adapter.py`. **This repo only** — does not edit `Tidalwild/aioZ`.

## Two-ask split (binding)

| Ask | Where | Who | Meaning |
|---|---|---|---|
| **Capability grant** | aioZ | human | Agent may act / tool budget / seat |
| **Spend Grant** | payZ `/v1/grant` | human | Cap + uses for a pay recipient |

Capability does **not** authorize money. Spend Grant does **not** authorize tools. Two human Allows.

## Agent path

```
aioZ agent seat → AiozPayAdapter.propose → POST /v1/propose (agent token)
human           → grant + Allow
kernel          → Link recording create → Uncertain
human           → inspect (after Link status) → Sent | NotSent
aioZ ledger     ← LedgerPointer JSON {attempt_id, outcome, source:"payZ", ...}
```

## Ledger pointer

```json
{
  "attempt_id": 1,
  "outcome": "Sent",
  "source": "payZ",
  "being_id": "andy",
  "machine_id": "studio-1",
  "to": "starlink.com",
  "cents": 8000,
  "note": "remote landed"
}
```

Pointer only. Money disposition stays in payZ tape. aioZ cites; it does not re-dispose.

HTTP export (human token; agent 403):

```
GET  /v1/pointer?id=1
POST /v1/pointer  {"id": 1}
→ {"ok": true, "pointer": <LedgerPointer>}

Field order (locked, matches aioZ `POINTER_FIELDS`): `attempt_id`, `outcome`, `source`, `being_id`, `machine_id`, `to`, `cents`, `note`.
```

Golden fixtures: `fixtures/ledger_pointer.sent.json` (+ `not_sent`, `uncertain`).

## Local verify

```bash
python3 -m unittest tests.test_aioz_adapter -v
python3 scripts/t12b_recording_rail.py
```

Sibling cite recipe (no import): [AIOZ_CITE.md](AIOZ_CITE.md).
