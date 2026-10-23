# aioZ cite contract (payZ exports; aioZ does not import)

**Audience.** Founder / aioZ worker. payZ ships the pointer; aioZ appends a cite.

## Hard rules

1. aioZ **does not** `import payZ` / add payZ as a dependency.
2. aioZ capability grant ≠ payZ spend Grant — two human asks.
3. Money disposition stays on the payZ tape. aioZ only stores a **pointer**.
4. Fetch with **human** token only (`GET /v1/pointer?id=` or `POST /v1/pointer`). Agent → 403.
5. Recording Link first. No live Link unlock from this contract. No Bot Link plugin.

## Shape (exact)

See golden fixtures in-repo:

- `fixtures/ledger_pointer.sent.json`
- `fixtures/ledger_pointer.not_sent.json`
- `fixtures/ledger_pointer.uncertain.json`

Required keys: `attempt_id`, `outcome`, `source`, `being_id`, `machine_id`, `to`, `cents`, `note`.
`source` is always `"payZ"`. `outcome` ∈ `{Sent, NotSent, Uncertain}`.

## Fetch (loopback)

```bash
HUMAN=$(cat ~/.payz/human.token)
curl -sS "http://127.0.0.1:8787/v1/pointer?id=1" \
  -H "x-payz-seat: human" -H "x-payz-token: $HUMAN"
# → {"ok": true, "pointer": { ... }}
```

Or CLI on the kernel host: `python3 -m payz --world link pointer --id 1`.

## Suggested aioZ ledger row

Append-only userspace row that **embeds** the pointer JSON (or a hash + pointer),
with a human-visible note that spend judgment happened in payZ. Do not re-run
Allow / inspect from aioZ.

## Verify on payZ side

```bash
python3 -m unittest discover -s tests -q
python3 scripts/t12b_http_smoke.py
python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail
```

## Cross-check (Studio)

When aioZ branch `zephyr/payz-ledger-cite-v0` is checked out at
`~/aioZ-wt/payz-ledger-cite-v0`, compare:

| payZ | aioZ |
|---|---|
| `fixtures/ledger_pointer.sent.json` | `fixtures/payz_cite/pointer.sent.json` |
| `fixtures/ledger_pointer.not_sent.json` | `fixtures/payz_cite/pointer.notsent.json` |
| `fixtures/ledger_pointer.uncertain.json` | `fixtures/payz_cite/pointer.uncertain.json` |
| `fixtures/response.ok_sent.json` | `fixtures/payz_cite/response.ok_sent.json` |

All three pointer goldens + HTTP `response.ok_sent` / `response.not_ok` must match
aioZ `fixtures/payz_cite` exactly (aligned tip `d2beee35`+). Suite:
`test_aioz_payz_cite_schema_contract` + `scripts/check_aioz_contract.py`.

## Envelope (aioZ `cite_from_response`)

payZ HTTP returns:

```json
{"ok": true, "pointer": { ...LedgerPointer... }}
```

aioZ strips with `pointer_from_response` / `cite_from_response` (aioZ #819 tip `d2beee35`+).
On failure payZ returns `{"ok": false, "refuse": "..."}` — aioZ raises `BadPointer`.
Goldens: `fixtures/response.ok_sent.json`, `fixtures/response.not_ok.json`.
