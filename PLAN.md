# payZ — plan

## Door

```
agent|human --propose--> console --Allow(human)--> kernel --apply--> Link, Card, or stub
```

Spend judgment layer: propose under cap; human Allow only; Uncertain ≠ retry until inspect; append-only tape. Recording Link + Card vault. No live X Money. No Bot Link plugin. Live Link held (US/CA).

## Schedule

| ID | Task | Status |
|---|---|---|
| T0–T11 | Kernel + inspect_remote | done |
| T13 | Console door | done |
| T12a | Link World (recording + optional link-cli) | done 2026-09-11 |
| M0 | Honest tip (green suite, Uncertain ≠ NotSent) | done 2026-10-23 |
| M1 / T12b | Operator dry-run + recording status map | done 2026-10-23 — [docs/T12b-OPERATOR.md](docs/T12b-OPERATOR.md) |
| M2 | aioZ adapter (propose + ledger pointer; this repo only) | done 2026-10-23 — [docs/AIOZ_ADAPTER.md](docs/AIOZ_ADAPTER.md) |
| M4 | Pocket binding (being/machine cap + freeze) | done 2026-10-23 |
| M5 | HTTP serve recording smoke (propose→Allow→inspect) | done 2026-10-23 — [scripts/t12b_http_smoke.py](scripts/t12b_http_smoke.py) |
| M3 | Live Link host prep only | **held** — prep only [docs/LIVE_LINK_HOST.md](docs/LIVE_LINK_HOST.md); no live unlock |
| M6 | aioZ-side cite — landing on Tidalwild/aioZ (separate repo; no payZ import) | payZ-side done — HTTP `/v1/pointer` + goldens + e2e export script + contract vs aioZ #819 `d2beee35` ([docs/AIOZ_CITE.md](docs/AIOZ_CITE.md)); aioZ cite remains separate founder slice |
| M7 | Card World (host vault Visa/MC/Amex; recording + gated live arm) | **this branch** — [docs/CARD_WORLD.md](docs/CARD_WORLD.md); no merge |
| T12-x | X Money | held |

## Tip / merge

Branch `zephyr/m0-honest-tip` on [PR #1](https://github.com/Tidalwild/payZ/pull/1). **Do not merge to `main` until founder freezes tip** — even when suite is green. M6 aioZ cite lands in Tidalwild/aioZ separately (no payZ import).

Card World branch tip: suite **149** green (131 + 18 vault/card) + `scripts/pointer_e2e_export.py` + `scripts/t12b_recording_rail.py --out-dir` + `scripts/validate_pointer_envelope.py` (--both kit). No merge.

## Rush tip (pointer e2e export)

`scripts/pointer_e2e_export.py` — propose→grant→Allow→inspect→GET `/v1/pointer` → write `pointer.json` envelope for aioZ `cite_from_response` (aioZ #819). `--both` writes Sent+NotSent+Uncertain kit. `t12b_recording_rail.py --out-dir` writes the same kit from the status map. Agent 403 / ResourceWarning / freeze-thaw / pending_approval edges covered. Prior main tip suite 131; this branch **149**. No merge.

## Hour tip (payZ-side M6)

Branch tip tracks PR #1. Goldens exact vs aioZ #819 `d2beee35`. No merge until founder freeze.
