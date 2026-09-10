# payZ

**Independent spend-gate. One verb: `pay.send`.**

The model may propose. The kernel disposes. Lost ACK is **Uncertain**, not a second send.
Failed tries stay on the tape. No live X Money, no provider, no external merge.

This is a **seat** — same law, ~200 lines, stub ledger.

```
propose → Ask → dispose → ACK | Uncertain
retry only if inspect says not applied, or a new Ask for maybe-double
```

```bash
python3 -m payz grant --to @alice --cents 2500 --uses 1
python3 -m payz propose --to @alice --cents 2500
python3 -m payz ask          # you, not the model
python3 -m payz send         # may return Uncertain
python3 -m payz inspect
python3 -m payz log
```

`python3 -m unittest discover -s tests -v`

**Not in this repo:** X Money API, Stripe, decision engines, canvas, soul, Blender.
When a real pay API exists, it is a **binding** under this kernel — it does not replace it.
World bindings (`link`, `xmoney`) are signatures only; live keys are refused.
