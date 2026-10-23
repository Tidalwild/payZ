# payZ ledger pointer goldens

Contract samples for `/v1/pointer` and aioZ `cite_from_response` (no payZ import).

| payZ | aioZ `fixtures/payz_cite` | notes |
|---|---|---|
| `ledger_pointer.sent.json` | `pointer.sent.json` | exact match |
| `ledger_pointer.not_sent.json` | `pointer.notsent.json` | exact match (aligned aioZ #819) |
| `ledger_pointer.uncertain.json` | `pointer.uncertain.json` | exact match (aligned aioZ #819) |
| `response.ok_sent.json` | `response.ok_sent.json` | exact `{ok, pointer}` envelope |
| `response.ok_uncertain.json` | (payZ-only / e2e) | Uncertain envelope |
| `response.ok_not_sent.json` | (payZ-only / e2e) | NotSent envelope |
| `response.not_ok.json` | `response.not_ok.json` | exact `{ok:false, refuse}` |
| `bad/pointer.bad_*.json` | `pointer.bad_*.json` | BadPointer demos |
| `bad/envelope.bad_*.json` | — | validate_pointer_envelope reject demos |

Field order (locked): `attempt_id`, `outcome`, `source`, `being_id`, `machine_id`, `to`, `cents`, `note`.

Cross-check: `python3 scripts/check_aioz_contract.py` (Studio when aioZ tip includes cite_from_response, e.g. d2beee35).

E2E writer: `python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr [--both]`.

Live kit writers: `scripts/pointer_e2e_export.py --out-dir` and `scripts/t12b_recording_rail.py --out-dir`.
