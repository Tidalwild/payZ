# Grok Bot + Link through payZ

Official Grok Bot + Link plugin **bypasses** this kernel. To use the path:

1. Do **not** add the Link plugin on the Bot.
2. Run payZ as the only process that may call Link.

```bash
python3 -m payz --world link serve
```

## Agent (Bot) may only propose

```
POST http://127.0.0.1:8787/v1/propose
X-PayZ-Seat: agent
X-PayZ-Token: <~/.payz/agent.token>
{"to":"starlink.com","cents":8000,"merchant":"starlink.com","currency":"USD"}
```

No `/v1/allow`. No `link-cli`. No Stripe key in the Bot computer.

Helper: `payz.aioz_adapter.AiozPayAdapter` (agent propose + ledger pointer). Capability grant in aioZ ≠ spend Grant here — two human asks.

## Human Allow

```bash
python3 -m payz --world link grant --to starlink.com --cents 8000 --uses 1
python3 -m payz --world link allow
```

`--world link` creates a recording spend request and returns **Uncertain**.
That matches live Link: the user still taps the Link app.

`--world link-live` plus `PAYZ_LINK_LIVE=1` runs `link-cli spend-request create --request-approval`.
Card data must not enter the model. See [docs/LIVE_LINK_HOST.md](docs/LIVE_LINK_HOST.md).

## After Allow

```bash
python3 -m payz --world link inspect --id 1
python3 -m payz --world link inspect --id 1 --link-status succeeded
```

`pending_approval` / `approved` stay Uncertain. `succeeded` → Sent. `denied` / `expired` / `canceled` / `failed` → NotSent.

## Pocket (optional)

```bash
python3 -m payz --world link pocket-bind --being andy --machine studio-1 --cap-cents 8000
python3 -m payz --world link pocket-freeze   # blocks Allow
python3 -m payz --world link pocket-thaw     # human only
```

## Ledger pointer (aioZ cites, does not import)

After inspect (or while still Uncertain), human token only:

```
GET  /v1/pointer?id=<attempt_id>
POST /v1/pointer  {"id": <attempt_id>}

Envelope `{ok, pointer}` is what aioZ `cite_from_response` strips (aioZ #819 tip `d2beee35`+). Agent seat → 403. Goldens under `fixtures/` match `aioZ fixtures/payz_cite` exactly.

POST /v1/pointer   {"id": <attempt_id>}
→ {"ok": true, "pointer": {attempt_id, outcome, source:"payZ", being_id, machine_id, to, cents, note}}
```

Agent seat gets 403. aioZ appends this JSON as a ledger cite; it does not import payZ or re-dispose money. Golden shapes: `fixtures/ledger_pointer.*.json`.

```bash
python3 -m payz --world link pointer --id 1
```

## Pointer → aioZ (recording only)

`python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr --both` and `python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail` write `{ok,pointer}` for aioZ `cite_from_response`. No live Link. No Bot Link plugin.


## Card World (Link alternative)

Host vault under `~/.payz/cards/` (Visa / Mastercard / Amex). Agent still only proposes.

```bash
python3 -m payz vault-add --pan-file /secure/pan.txt --exp-month 12 --exp-year 2030 --cvc '***'
python3 -m payz --world card grant --to shop.example --cents 5000 --uses 1
python3 -m payz --world card allow
python3 -m payz --world card inspect --id 1 --card-status succeeded
```

`--world card-live` + `PAYZ_CARD_LIVE=1` arms pending human checkout (Uncertain; brand+last4 cite only). No PAN/CVC in propose, pointer, or Bot chat. See [docs/CARD_WORLD.md](docs/CARD_WORLD.md).
