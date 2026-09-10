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
| **World** | `apply` / `inspect_remote` | Ask or mark Sent |
| **Face** | CLI / one Allow card | Mint grants |
| **Bindings** | `payz/world_link.py`, `payz/world_xmoney.py` signatures | Live keys |

Map: `grant → propose → ask → send → Sent | NotSent | Uncertain | Refused`.
Retry only after `inspect(landed=false)` or a new human Ask for maybe-double.

### World protocol (Link-shaped)

```
apply(to, cents, attempt_id) -> ack | refuse | drop
inspect_remote(attempt_id) -> landed | not_landed | unknown
```

Stub implements this. Link/XMoney raise NotImplemented until authorized.

## Risks (fix in-loop, do not ignore)

R1. Equivalent retry keyed only on `(to, cents)` — missing currency/merchant.
R2. `uses` reset if CLI `set_grant` called carelessly.
R3. Uncertain + inspect(landed=true) increments uses; double-count if send later also counts.
R4. No maybe-double Ask verb.
R5. Live binding temptation — refuse OAuth/keys in this loop.
R6. Growing into aioZ — one verb only.

## Schedule (ledger)

| ID | Task | Status |
|---|---|---|
| T0 | PLAN + OPTIMAL independence | done |
| T1 | README: independent app; Link predicted rail | done |
| T2 | World protocol + StubWorld apply/inspect_remote | done |
| T3 | Propose carries merchant + currency; retry identity includes them | todo |
| T4 | Core fence tests already exist; extend for merchant/currency | todo |
| T5 | Persist grant/uses across Kernel reload | todo |
| T6 | maybe-double: human Ask while Uncertain opens a new attempt id | todo |
| T7 | world_link.py + world_xmoney.py signatures only | done |
| T8 | CLI talks protocol fields; `--world drop` still Uncertain | todo |
| T9 | Risk pass R1–R4 | todo |
| T10 | Review + stop: T0–T9 done, no live keys | todo |

## Stop

When T0–T10 are `done`, pause the loop.
Never mark T10 done if a live API call exists.
