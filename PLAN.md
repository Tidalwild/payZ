# payZ — plan, architecture, schedule

Independent spend gate. Not aioZ. Not live money.
Predicted rail: Grok Bot + Stripe Link (per-tx Ask, one-use instrument).
Later rail: X Money connect-agent (unpublished) or Visa TAP. Same kernel.

## Architecture

```
agent  --propose-->  kernel  --apply-->  world (stub | link | xmoney)
 human --ask----^         |
                          +-- tape.jsonl  (every try)
                          +-- inspect     (world.inspect_remote only)
```

Same **law** as aioZ money binding. Not the same **factory**.

| Layer | Owns | Must not |
|---|---|---|
| **Kernel** | grant, Ask, cap, Uncertain ≠ retry, tape | Talk to Stripe/X; take a human landed flag |
| **World** | `apply` / `inspect_remote` | Ask or mark Sent |
| **Face** | CLI / one Allow card | Mint grants; close Uncertain by testimony |
| **Bindings** | signatures only until authorized | Live keys |

## Risks

R1–R4 closed in tests. R5 held — no OAuth/keys in tree. R6 held — one verb.
R7 closed 2026-09-11 — Uncertain closes only from inspect_remote.

## Schedule

| ID | Task | Status |
|---|---|---|
| T0–T10 | Independent kernel + stub | done 2026-09-10 |
| T11 | inspect_remote is the only closer | done 2026-09-11 |
| T12 | Live Link or X Money binding | held — needs founder auth + published API |

## Stop

T11 done 2026-09-11. No live API in repo. X Money agent endpoints are not known.
Next: separately authorized binding, not more kernel verbs.
