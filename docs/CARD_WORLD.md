# Card World — host vault Visa / Mastercard / Amex

**Status.** Recording rail `--world card` is the default. Live `--world card-live` is
gated by `PAYZ_CARD_LIVE=1` and still does **not** auto-charge: Allow arms a
pending human checkout cite (brand+last4) → Uncertain. Close with inspect after
you complete (or decline) checkout on the host.

Why: Stripe Link agent spend is US/CA-only. From Hong Kong, Link live stays held.
Card World is the alternative actuator behind the **same door** (propose → human
Allow → Uncertain ≠ retry → inspect).

## Host vault (`~/.payz/cards/`)

payZ's **own** vault on the kernel host. Not Grok Bot vault. Not Link.

```bash
# Prefer file / stdin so PAN is not in shell history
printf '%s\n' '4111111111111111' > /tmp/pan.txt && chmod 600 /tmp/pan.txt
python3 -m payz vault-add --pan-file /tmp/pan.txt --exp-month 12 --exp-year 2030 --cvc 123 --holder 'Andy'
shred -u /tmp/pan.txt 2>/dev/null || rm -f /tmp/pan.txt

python3 -m payz vault-list          # brand + last4 only
python3 -m payz vault-bind --id card_….
python3 -m payz vault-remove --id card_….
```

- Files are `0600`, directory `0700`.
- `vault-list` / Allow `card_cite` / pointer / tape **never** include PAN or CVC.
- `CardVault.host_secret()` is host-only for a future checkout fill — do not call
  from agent seat or put in API responses.

Supported brands: **Visa**, **Mastercard**, **Amex** (Luhn + length checks).

## Recording path

```bash
python3 -m payz --world card grant --to shop.example --cents 5000 --uses 1
python3 -m payz --world card propose --to shop.example --cents 5000 --merchant 'Shop'
python3 -m payz --world card allow
# → Uncertain + card_cite {brand, last4, card_id}

python3 -m payz --world card inspect --id 1 --card-status succeeded   # → Sent
python3 -m payz --world card inspect --id 1 --card-status declined    # → NotSent
python3 -m payz --world card pointer --id 1
```

Same OPTIMAL rules as Link: one disposer, model outside, Uncertain ≠ retry,
cap/freeze on pocket.

## Live (`card-live`) — v0 honest arm only

```bash
export PAYZ_CARD_LIVE=1
python3 -m payz --world card-live allow
```

- Without `PAYZ_CARD_LIVE=1`, `--world card-live` **refuses** create → NotSent + note
  (mirrors LinkWorld's live flag gate).
- With the flag: creates a `live_armed` pending_checkout record citing brand+last4,
  returns **Uncertain**. Does **not** mark Sent. Does **not** run browser automation
  in this slice. Human completes checkout (or declines); then
  `inspect --card-status succeeded|declined|…`.

## Bot / Grok Bot

- Agent: `POST /v1/propose` only. No Allow. No vault-add. No PAN in chat.
- Do not route spend through Bot Link plugin or Bot vault API for this World.
- Card secrets stay on the kernel host under `~/.payz/cards/`.

## Tests

Unit tests use temp vault dirs + Luhn-valid **test** PANs only. No live charges in CI.
