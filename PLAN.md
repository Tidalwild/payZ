# payZ — plan, architecture, schedule

Independent spend gate. Not aioZ. Not live money.
Predicted rail: Grok Bot + Stripe Link (per-tx Ask, one-use instrument).
Later rail: X Money connect-agent (unknown API) or Visa TAP. Same kernel.

## Architecture

```
agent  --propose-->  kernel  --apply-->  world (stub | link | xmoney)
 human --ask----^         |
                          +-- tape.jsonl  (every try)
                          +-- inspect     (closes Uncertain)
```

| Layer | Owns | Must not |
|---|---|---|
| **Kernel** | grant, Ask, cap, Uncertain ≠ retry, tape | Talk to Stripe/X |
| **World** | `apply` / later `inspect_remote` | Ask or mark Sent |
| **Face** | CLI / one Allow card | Mint grants |
| **Bindings** | `world/link.py`, `world/xmoney.py` signatures | Live keys |

Map: `grant → propose → ask → send → Sent | NotSent | Uncertain | Refused`.
Retry only after `inspect(landed=false)` or a new human Ask for maybe-double.

### World protocol (Link-shaped)

```
propose(merchant, cents, currency) -> spend_id
ask(human) -> allowed | denied
apply(spend_id) -> ack | refuse | drop
inspect(spend_id) -> landed | not_landed | unknown
```

Stub implements this. Link/XMoney files raise NotImplemented until authorized.

## Risks (fix in-loop, do not ignore)

R1. Equivalent retry keyed only on `(to, cents)` — missing currency/merchant.
R2. `uses` reset if CLI `set_grant` called carelessly (state.json exists; tests must cover persist).
R3. Uncertain + inspect(landed=true) increments uses; double-count if send later also counts.
R4. No maybe-double Ask verb — human cannot explicitly allow a second try while unknown.
R5. Live binding temptation — refuse OAuth/keys in this loop.
R6. Growing into aioZ — one verb only.

## Schedule (ledger)

Status: `todo` | `doing` | `done` | `blocked`.
Loop walks the first `todo`, one task per turn.

| ID | Task | Status |
|---|---|---|
| T0 | This PLAN + OPTIMAL independence (no “mini aioZ” as product) | doing |
| T1 | README: independent app; Link as predicted rail; no live money | todo |
| T2 | World protocol type + StubWorld implements apply/inspect_remote | todo |
| T3 | Propose carries merchant + currency; retry identity includes them | todo |
| T4 | Tests: model cannot ask/apply; over-cap refuse whole; Uncertain blocks equivalent; inspect not_landed allows new send | todo |
| T5 | Tests: persist grant/uses across Kernel reload from state+tape | todo |
| T6 | maybe-double: human Ask while Uncertain opens a *new* attempt id | todo |
| T7 | `world/link.py` + `world/xmoney.py` signatures only | todo |
| T8 | CLI talks protocol fields; `--world drop` still Uncertain | todo |
| T9 | Risk pass: R1–R4 tests red if old kernel restored | todo |
| T10 | Review + stop condition: all T0–T9 done, no live keys | todo |

## Stop

When T0–T10 are `done`, the 5-minute loop deletes/pauses itself.
Never mark T10 done if a live API call exists.
