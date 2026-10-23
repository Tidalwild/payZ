# T12b — Operator dry-run (recording Link)

**Goal.** Prove the judgment loop on a kernel host with the **recording** Link rail. No live money. No Bot Link plugin. No Stripe key on Bot.

**Law.** Propose under cap → human Grant + Allow only → Allow returns **Uncertain** → inspect_remote (retrieve) closes to Sent | NotSent | still unknown. Uncertain ≠ retry.

## Status map (retrieve → outcome)

| Link `status` | `inspect_remote` | Kernel outcome |
|---|---|---|
| `succeeded` | landed | **Sent** |
| `denied` / `expired` / `canceled` / `failed` | not landed | **NotSent** |
| `pending_approval` / `approved` | unknown | stays **Uncertain** |

`approved` is **not** Sent unless the host sets `PAYZ_LINK_APPROVED_IS_LANDING=1` (off by default).

## Start console (recording)

```bash
# On the kernel host only. Loopback.
python3 -m payz --world link serve
# → http://127.0.0.1:8787
# tokens: ~/.payz/human.token  ~/.payz/agent.token
```

Agent (Bot / aioZ seat) may **only** propose. Keys stay off the Bot. Do **not** install the official Grok Bot Link plugin.

## Human grant + Allow

```bash
python3 -m payz --world link grant --to starlink.com --cents 8000 --uses 1
# optional pocket (M4):
python3 -m payz --world link pocket-bind --being andy --machine studio-1 --cap-cents 8000
```

Agent propose (HTTP):

```bash
AGENT=$(cat ~/.payz/agent.token)
curl -sS -X POST http://127.0.0.1:8787/v1/propose \
  -H "content-type: application/json" \
  -H "x-payz-seat: agent" \
  -H "x-payz-token: $AGENT" \
  -d '{"to":"starlink.com","cents":8000,"merchant":"starlink.com","currency":"USD"}'
```

Human Allow (CLI or console):

```bash
python3 -m payz --world link allow
# → send.attempt.outcome == Uncertain ; Link create recorded; agent cannot create
```

## Uncertain → inspect → Sent | NotSent

Recording rail: set status then inspect.

```bash
python3 -m payz --world link inspect --id 1 --link-status succeeded   # → Sent
python3 -m payz --world link inspect --id 1 --link-status denied      # → NotSent
python3 -m payz --world link inspect --id 1 --link-status pending_approval  # still unknown
```

While Uncertain is open for the same pay, another send refuses `open_uncertain`. Do not retry.

## Ledger pointer (aioZ cite)

After Allow (even Uncertain) or after inspect closes Sent|NotSent, human token exports JSON for aioZ to cite — aioZ does **not** import payZ:

```bash
HUMAN=$(cat ~/.payz/human.token)
curl -sS "http://127.0.0.1:8787/v1/pointer?id=1" \
  -H "x-payz-seat: human" -H "x-payz-token: $HUMAN"
# or: curl -sS -X POST http://127.0.0.1:8787/v1/pointer ... -d '{"id":1}'
```

Agent seat → 403. Goldens: `fixtures/ledger_pointer.*.json` + `fixtures/response.*.json` (exact vs aioZ `fixtures/payz_cite`, tip `d2beee35`+).

## Automated path

```bash
# In-process status map (M1)
python3 scripts/t12b_recording_rail.py
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail  # {ok,pointer} kit
# HTTP serve smoke on ephemeral port (M5) — propose → Allow → inspect → Sent|NotSent
python3 scripts/t12b_http_smoke.py
python3 -m unittest discover -s tests -v
```

HTTP inspect on the recording rail accepts optional `link_status` (human seat only), same meaning as CLI `--link-status`. Live Link refuses that field.

## What this is not

- Not live Link (`PAYZ_LINK_LIVE` — see [LIVE_LINK_HOST.md](LIVE_LINK_HOST.md)).
- Not X Money.
- Not the official Bot Link plugin.
- Not an aioZ capability grant (that is a **different** human ask — see [AIOZ_ADAPTER.md](AIOZ_ADAPTER.md)).

## Pointer export for aioZ

After a recording settle, export the cite envelope (human seat):

```bash
python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr --both
# or: python3 -m payz --world link pointer --id 1 --out /tmp/pointer.json
```

Feed `pointer.json` to aioZ `cite_from_response`. Agent GET `/v1/pointer` → 403.
