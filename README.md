# payZ

**Independent spend gate for AI agents. One door. `Model proposes; human Allows; Uncertain ≠ retry.`**

```text
agent / MCP  ──propose──▶  console / kernel  ──Allow (human only)──▶  Link / Card World  ──▶  Uncertain
                                                                                                  │
                                                            Sent | NotSent | still unknown  ◀──inspect_remote
```

`payZ` is a zero-dependency Python 3.10+ spend-judgment layer that sits **outside** the AI agent so no model or plugin can ever charge a card or retry an uncertain payment on its own.

## Key Properties

- **One disposer:** Only human `Allow` invokes `World.apply`. Agents never receive card PANs, CVCs, or Stripe/Link keys.
- **Uncertain ≠ retry:** Lost replies stay `Uncertain` and block duplicate charges until `inspect_remote` confirms `NotSent`.
- **Pocket caps & freeze:** Hard per-agent/per-machine caps with instant freeze and human-only thaw.
- **Zero-dependency MCP Server:** `python3 -m payz mcp` lets Claude, Cursor, Grok, Antigravity, or any MCP client propose spends and check status safely.
- **Recording rails by default:** `--world link` and `--world card` simulate real approval flows with zero real money. Live rails require explicit `PAYZ_LINK_LIVE=1` / `PAYZ_CARD_LIVE=1`.
- **Decoupled ledger pointers:** Exports canonical `{ok, pointer}` envelopes (`GET|POST /v1/pointer` or CLI `pointer`) so host OS ledgers (such as `aioZ`) cite outcomes without importing `payZ`.

## Quickstart

```sh
# Run the full test suite (150+ unit, HTTP, pointer, and MCP tests)
python3 -m unittest discover -s tests -v

# Start the loopback human console (recording Link rail, no real money)
python3 -m payz --world link serve

# Run the recording-rail smoke demo
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail

# Verify pointer envelope ordering contract
python3 scripts/check_aioz_contract.py
```

## MCP Client Configuration (Agent-Safe Seat)

Exposes ONLY `payz_propose`, `payz_status`, and `payz_pocket_limits` — privileged operations (`allow`, `grant`, `thaw`, `vault`) are refused:

```json
{
  "mcpServers": {
    "payz": {
      "command": "python3",
      "args": ["-m", "payz", "--world", "link", "mcp"],
      "cwd": "/path/to/payZ"
    }
  }
}
```

## Docs

- [GROK_BOT.md](GROK_BOT.md) — Agent proposal & human Allow flow
- [docs/CARD_WORLD.md](docs/CARD_WORLD.md) — Host card vault & recording rail
- [docs/AIOZ_ADAPTER.md](docs/AIOZ_ADAPTER.md) & [docs/AIOZ_CITE.md](docs/AIOZ_CITE.md) — Decoupled pointer contract
- [docs/T12b-OPERATOR.md](docs/T12b-OPERATOR.md) — Operator dry-run guide
- [OPTIMAL.md](OPTIMAL.md) — One-page law

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
