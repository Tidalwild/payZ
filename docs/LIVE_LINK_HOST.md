# M3 prep — Live Link on the kernel host only

**Status.** Prep / runbook only. Default path stays recording. No live Link API calls in tests. No default-on live path.

## Unlock conditions (founder)

1. Kernel host has `link-cli` (or `npx @stripe/link-cli`) on PATH.
2. Host env: `PAYZ_LINK_LIVE=1`.
3. Bot machine: **zero** official Link plugin, **zero** Stripe secret key, card never enters the model.
4. Human still taps the Link app; Allow only creates the spend-request.

## Host commands (when unlocked)

```bash
export PAYZ_LINK_LIVE=1
# optional: treat Link "approved" as landed (default off — approved stays Uncertain)
# export PAYZ_LINK_APPROVED_IS_LANDING=1

python3 -m payz --world link-live serve
```

`LinkWorld(live=True)` still no-ops live unless `PAYZ_LINK_LIVE=1`. Without the flag, even `--world link-live` refuses create and returns NotSent with an error note — it does **not** invent a silent live path.

## Bot / Grok Bot

- Do **not** install the native Link plugin (it bypasses this kernel).
- Agent token: `POST /v1/propose` only.
- No `link-cli` on the Bot computer.
- No card / PAN / CVC in chat, forms to the model, or Bot stores.

## Tests

Unit tests use `LinkWorld(live=False)` only. Do not call live Stripe from CI.

## Hold

X Money remains unauthorized (`world_xmoney.py` signature only). FREE-6 money move stays founder-blocked.
