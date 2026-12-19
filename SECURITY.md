# Security Policy

## Core Security Invariants

- **Human-only Allow:** Agents can only **propose** spends and **inspect** sanitized status. Only the human seat may grant budgets, click Allow, thaw frozen pockets, or manage cards.
- **Uncertain ≠ Retry:** Once a spend enters `Uncertain`, duplicate execution is blocked until `inspect_remote` confirms `NotSent` or a human explicitly authorizes a new attempt.
- **Host-only Vault:** Card PAN/CVC values stay in `~/.payz/cards/` on the host machine and are never exposed via MCP tools, HTTP `/v1/pointer`, or public listings.
- **Agent-only MCP boundary:** `python3 -m payz mcp` refuses privileged operations (`allow`, `grant`, `thaw`, `vault`) with a structured JSON-RPC error.
- **Recording rails by default:** `--world link` and `--world card` never move real money. Live modes require explicit `PAYZ_LINK_LIVE=1` / `PAYZ_CARD_LIVE=1`.

## Reporting a Vulnerability

Please report security issues privately using GitHub Security Advisories on this repository.
