# payZ — plan

Independent spend gate. Not aioZ. Not live money.

## Door

```
agent|human --propose--> console --Allow(human)--> kernel --apply--> stub world
```

`/v1/send` is 403. CLI `send` is gone. CLI/HTTP `allow` is Ask + send.

## Schedule

| ID | Task | Status |
|---|---|---|
| T0–T10 | Independent kernel + stub | done 2026-09-10 |
| T11 | inspect_remote is the only closer | done 2026-09-11 |
| T13 | Console door: human+agent propose, only Allow disposes | done 2026-09-11 |
| T12 | Live Link or X Money binding | held |

T13 does not gate Visa or X Money. It gates this console.
