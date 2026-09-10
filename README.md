# payZ

Independent spend gate. One verb: `pay.send`.

The model proposes. The kernel disposes. Lost ACK is **Uncertain**, not a second charge.
Predicted first rail: Grok Bot + Stripe Link (per-tx Ask, one-use card). X Money agent API is not published.
No live Link, no live X Money, no aioZ merge.

```
propose → Ask → dispose → ACK | Uncertain | NotSent | Refused
retry only if inspect says not landed, or a new human Ask for maybe-double
```

```bash
python3 -m payz grant --to @alice --cents 2500 --uses 1
python3 -m payz propose --to @alice --cents 2500
python3 -m payz ask
python3 -m payz send
python3 -m payz inspect --id 1 --landed no
python3 -m payz log
python3 -m unittest discover -s tests -v
```

Plan and schedule: [PLAN.md](PLAN.md). Law: [OPTIMAL.md](OPTIMAL.md).
Bindings `payz/world_link.py` and `payz/world_xmoney.py` are signatures only.
