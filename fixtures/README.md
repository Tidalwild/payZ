# payZ ledger pointer goldens

Contract samples for `/v1/pointer` and aioZ `cite_from_response` (no payZ import).

| payZ | aioZ `fixtures/payz_cite` | notes |
|---|---|---|
| `ledger_pointer.sent.json` | `pointer.sent.json` | exact match |
| `ledger_pointer.not_sent.json` | `pointer.notsent.json` | same keys/types/outcome; sample values may differ |
| `ledger_pointer.uncertain.json` | `pointer.uncertain.json` | same keys/types/outcome; sample values may differ |
| `response.ok_sent.json` | `response.ok_sent.json` | exact `{ok, pointer}` envelope |
| `response.not_ok.json` | `response.not_ok.json` | exact `{ok:false, refuse}` |
| `bad/pointer.bad_*.json` | `pointer.bad_*.json` | BadPointer demos |

Field order (locked): `attempt_id`, `outcome`, `source`, `being_id`, `machine_id`, `to`, `cents`, `note`.

Cross-check: `python3 scripts/check_aioz_contract.py` (Studio when aioZ tip includes cite_from_response, e.g. d2beee35).
