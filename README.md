# payZ

Independent spend gate. One verb: `pay.send`. One console door.

Human and agent both enter the console. Only **Allow** (human Ask + kernel send in-process) disposes. There is no public `/v1/send`.
Stub rail only. No live Link, no live X Money, no aioZ merge. This does not freeze an X Card.

```
human or agent → propose
human          → grant / Allow
kernel         → apply (stub) → Sent | Uncertain | NotSent | Refused
```

```bash
python3 -m payz serve          # http://127.0.0.1:8787
python3 -m payz grant --to @alice --cents 2500 --uses 1
python3 -m payz propose --to @alice --cents 2500 --by model
python3 -m payz allow
python3 -m unittest discover -s tests -v
```

Agent HTTP: `X-PayZ-Seat: agent` + token from `~/.payz/agent.token` → `/v1/propose` only.
Human HTTP: `X-PayZ-Seat: human` + `~/.payz/human.token` → grant / propose / allow / inspect.

Plan: [PLAN.md](PLAN.md). Law: [OPTIMAL.md](OPTIMAL.md).
