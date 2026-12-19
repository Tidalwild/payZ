# Contributing to payZ

`payZ` stays deliberately small and zero-dependency (Python 3.10+ standard library).

## Local Verification

```sh
python3 -m unittest discover -s tests -v
python3 scripts/t12b_recording_rail.py --out-dir /tmp/payz-rail
python3 scripts/check_aioz_contract.py
```

## Rules

- Do not grow `payZ` into a general OS, browser, or mail client — its security moat is being one independent spend gate.
- Never give the agent/model seat access to `allow`, `grant`, `thaw`, raw PAN/CVC, or payment provider keys.
- Never commit API keys, cards, tokens, or personal absolute paths.
