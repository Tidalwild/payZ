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

## Risks

R1. closed — identity is `(to, cents, merchant, currency)`.
R2. `uses` reset if CLI `set_grant` called carelessly.
R3. Uncertain + inspect(landed=true) increments uses; double-count if send later also counts.
R4. No maybe-double Ask verb.
R5. Live binding temptation — refuse OAuth/keys.
R6. Growing into aioZ — one verb only.

## Schedule

| ID | Task | Status |
|---|---|---|
| T0 | PLAN + OPTIMAL independence | done |
| T1 | README: independent app; Link predicted rail | done |
| T2 | World protocol + StubWorld | done |
| T3 | Propose merchant + currency; retry identity | done |
| T4 | Fence tests + merchant/currency identity | done |
| T5 | Persist grant/uses across Kernel reload | todo |
| T6 | maybe-double Ask opens a new attempt id | todo |
| T7 | world_link.py + world_xmoney.py signatures | done |
| T8 | CLI --merchant/--currency; --world drop | done |
| T9 | Risk pass R2–R4 | todo |
| T10 | Review + stop | todo |

## Stop

When T0–T10 are `done`, pause the loop.
Never mark T10 done if a live API call exists.
