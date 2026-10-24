# payZ

Independent spend gate. One door. Link and Card are Worlds, not Bot plugins.

Human and agent enter the console. Only **Allow** disposes. Agent never calls Link.

```
agent → propose
human → grant / Allow
kernel → World.apply (Link spend-request | Card arm) → Uncertain
human → tap Link app / complete card checkout
kernel → inspect_remote → Sent | NotSent | still unknown
```

```bash
python3 -m payz --world link serve
python3 -m unittest discover -s tests -v
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail
```

Grok Bot path: [GROK_BOT.md](GROK_BOT.md). Do not install the native Link plugin on the Bot.
`--world link` is a recording rail (no money). `--world link-live` + `PAYZ_LINK_LIVE=1` runs link-cli on the kernel machine only — see [docs/LIVE_LINK_HOST.md](docs/LIVE_LINK_HOST.md).
`--world card` is a recording rail over the **host card vault** (Visa/Mastercard/Amex under `~/.payz/cards/`). `--world card-live` + `PAYZ_CARD_LIVE=1` arms pending human checkout (still Uncertain; no auto-charge) — see [docs/CARD_WORLD.md](docs/CARD_WORLD.md).

Operator dry-run: [docs/T12b-OPERATOR.md](docs/T12b-OPERATOR.md).
aioZ adapter (pointer only): [docs/AIOZ_ADAPTER.md](docs/AIOZ_ADAPTER.md). Cite recipe: [docs/AIOZ_CITE.md](docs/AIOZ_CITE.md).
HTTP pointer export (human only; agent 403): `GET|POST /v1/pointer` → `{ok, pointer}` for aioZ `cite_from_response` (aioZ #819 tip `d2beee35`+). Fixtures: `fixtures/ledger_pointer.*.json` + `fixtures/response.*.json` (exact match vs aioZ `fixtures/payz_cite`).
Plan: [PLAN.md](PLAN.md). Law: [OPTIMAL.md](OPTIMAL.md).
CI: `.github/workflows/test.yml` runs unittest + both recording smokes + `scripts/check_aioz_contract.py` on push/PR.
Pointer CLI: `python3 -m payz --world link pointer --id 1` (human host; aioZ cites JSON).

## Pointer export (aioZ cite handoff)

```bash
python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr --both
```

Writes `{ok, pointer}` envelopes for aioZ `cite_from_response` (no payZ import). See [docs/AIOZ_ADAPTER.md](docs/AIOZ_ADAPTER.md).
