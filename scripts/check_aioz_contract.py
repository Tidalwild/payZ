#!/usr/bin/env python3
"""Cross-check payZ goldens against aioZ fixtures/payz_cite (read-only).

Exits 0 when all pointer goldens + response envelopes match aioZ and key order aligns.
Skips (exit 0) if sibling aioZ tree is absent.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAY = ROOT / "fixtures"
CANDIDATES = [
    Path.home() / "aioZ-wt" / "payz-ledger-cite-v0" / "fixtures" / "payz_cite",
    Path("/Users/ay/aioZ-wt/payz-ledger-cite-v0/fixtures/payz_cite"),
]


def main() -> int:
    aioz = next((p for p in CANDIDATES if p.is_dir()), None)
    if aioz is None:
        print(json.dumps({"ok": True, "skipped": True, "reason": "no aioZ payz_cite"}))
        return 0
    sent_eq = json.loads((PAY / "ledger_pointer.sent.json").read_text()) == json.loads(
        (aioz / "pointer.sent.json").read_text()
    )
    not_sent_eq = json.loads((PAY / "ledger_pointer.not_sent.json").read_text()) == json.loads(
        (aioz / "pointer.notsent.json").read_text()
    )
    uncertain_eq = json.loads((PAY / "ledger_pointer.uncertain.json").read_text()) == json.loads(
        (aioz / "pointer.uncertain.json").read_text()
    )
    ok_eq = json.loads((PAY / "response.ok_sent.json").read_text()) == json.loads(
        (aioz / "response.ok_sent.json").read_text()
    )
    bad_eq = json.loads((PAY / "response.not_ok.json").read_text()) == json.loads(
        (aioz / "response.not_ok.json").read_text()
    )
    pairs = [
        ("ledger_pointer.sent.json", "pointer.sent.json"),
        ("ledger_pointer.not_sent.json", "pointer.notsent.json"),
        ("ledger_pointer.uncertain.json", "pointer.uncertain.json"),
    ]
    drifts = []
    for a, b in pairs:
        A = json.loads((PAY / a).read_text())
        B = json.loads((aioz / b).read_text())
        if set(A) != set(B):
            drifts.append({"pair": [a, b], "keys": sorted(set(A) ^ set(B))})
        ta = {k: type(A[k]).__name__ for k in A}
        tb = {k: type(B[k]).__name__ for k in B}
        if ta != tb:
            drifts.append({"pair": [a, b], "types": {"payZ": ta, "aioZ": tb}})
        if A.get("outcome") != B.get("outcome"):
            drifts.append({"pair": [a, b], "outcome": [A.get("outcome"), B.get("outcome")]})
    # Field order must match aioZ POINTER_FIELDS (cite_from_response strip).
    sys.path.insert(0, str(ROOT))
    from payz.aioz_adapter import POINTER_FIELDS
    ORDER = list(POINTER_FIELDS)
    for a, b in pairs:
        A = json.loads((PAY / a).read_text())
        B = json.loads((aioz / b).read_text())
        if list(A.keys()) != ORDER:
            drifts.append({"pair": [a, "payZ"], "key_order": list(A.keys())})
        if list(B.keys()) != ORDER:
            drifts.append({"pair": [b, "aioZ"], "key_order": list(B.keys())})
    env = json.loads((PAY / "response.ok_sent.json").read_text())
    if list(env.keys()) != ["ok", "pointer"]:
        drifts.append({"response.ok_sent": "bad envelope keys", "got": list(env.keys())})
    if list(env["pointer"].keys()) != ORDER:
        drifts.append({"response.ok_sent.pointer": "bad key_order", "got": list(env["pointer"].keys())})
    out = {
        "ok": bool(sent_eq and not_sent_eq and uncertain_eq and ok_eq and bad_eq and not drifts),
        "aioz": str(aioz),
        "sent_exact": sent_eq,
        "not_sent_exact": not_sent_eq,
        "uncertain_exact": uncertain_eq,
        "response_ok_sent_exact": ok_eq,
        "response_not_ok_exact": bad_eq,
        "drifts": drifts,
    }
    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
