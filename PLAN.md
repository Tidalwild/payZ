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

Same **law** as aioZ money binding. Not the same **factory** (no Linux boot, no 156-step hook, no EXECUTION ledger).

| Layer | Owns | Must not |
|---|---|---|
| **Kernel** | grant, Ask, cap, Uncertain ≠ retry, tape | Talk to Stripe/X |
| **World** | `apply` / `inspect_remote` | Ask or mark Sent |
| **Face** | CLI / one Allow card | Mint grants |
| **Bindings** | signatures only until authorized | Live keys |

## Risks

R1–R4 closed in tests. R5 held — no OAuth/keys in tree. R6 held — one verb.

## Schedule

| ID | Task | Status |
|---|---|---|
| T0 | PLAN + OPTIMAL independence | done |
| T1 | README: independent app; Link predicted rail | done |
| T2 | World protocol + StubWorld | done |
| T3 | Propose merchant + currency; retry identity | done |
| T4 | Fence tests + merchant/currency identity | done |
| T5 | Persist grant/uses across Kernel reload | done |
| T6 | maybe-double Ask opens a new attempt id | done |
| T7 | world_link.py + world_xmoney.py signatures | done |
| T8 | CLI --merchant/--currency; --world drop | done |
| T9 | Risk pass R3–R4 | done |
| T10 | Review + stop | done |

## Stop

T0–T10 done 2026-09-10. PLAN walker paused. No live API in repo.
Next chapter (not this loop): unittest on Studio, then a separately authorized binding.
