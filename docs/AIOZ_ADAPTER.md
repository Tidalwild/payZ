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

## Pointer → aioZ cite handoff (aioZ #819)

payZ exports; aioZ cites. **No payZ import on the aioZ side.**

1. Human seat fetches the envelope:
   `GET /v1/pointer?id=<attempt_id>` → `{"ok": true, "pointer": {…}}`.
2. aioZ `userspace/payz_cite.cite_from_response(ledger_path, envelope)` strips
   `pointer` (same shape as `pointer_from_response`) and appends one ledger row
   (`act: payz_cite`). See aioZ PR [#819](https://github.com/Tidalwild/aioZ/pull/819)
   tip `d2beee35`+.
3. Agent seat on `/v1/pointer` is **403** `human_only` — sabotage covered in suite.
4. Live dry-run that writes the envelope file for step 2:

```bash
python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr
python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr --both  # Sent+NotSent+Uncertain kit
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail  # same envelopes from status map
python3 scripts/validate_pointer_envelope.py /tmp/payz-ptr/pointer.json
# → /tmp/payz-ptr/pointer.json  ==  {"ok": true, "pointer": <LedgerPointer>}
# aioZ: cite_from_response(ledger, json.load(open("pointer.json")))
```

Field order locked to `POINTER_FIELDS` (shared with aioZ). Goldens:
`fixtures/response.ok_sent.json`, `fixtures/response.not_ok.json`.
Sibling recipe: [AIOZ_CITE.md](AIOZ_CITE.md).

## Local verify

```bash
python3 -m unittest tests.test_aioz_adapter -v
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail
python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr --both
python3 scripts/validate_pointer_envelope.py /tmp/payz-ptr/pointer.json
```

Sibling cite recipe (no import): [AIOZ_CITE.md](AIOZ_CITE.md).
