#!/usr/bin/env python3
"""Validate a payZ {ok,pointer} envelope file for aioZ cite_from_response.

No aioZ import. Exits 0 when envelope shape + POINTER_FIELDS order + types hold.
Usage:
  python3 scripts/validate_pointer_envelope.py /tmp/payz-ptr/pointer.json
  python3 scripts/validate_pointer_envelope.py /tmp/payz-ptr/response.sent.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from payz.aioz_adapter import POINTER_FIELDS

OUTCOMES = frozenset({"Sent", "NotSent", "Uncertain"})


def validate(env: dict) -> list[str]:
    errs: list[str] = []
    if not isinstance(env, dict):
        return ["not a dict"]
    if list(env.keys()) != ["ok", "pointer"]:
        # also accept refuse envelope
        if list(env.keys()) == ["ok", "refuse"] and env.get("ok") is False:
            return ["refuse envelope (not citeable)"]
        errs.append(f"envelope keys {list(env.keys())} != ['ok','pointer']")
        return errs
    if env.get("ok") is not True:
        errs.append("ok is not true")
        return errs
    ptr = env.get("pointer")
    if not isinstance(ptr, dict):
        errs.append("pointer not a dict")
        return errs
    if list(ptr.keys()) != list(POINTER_FIELDS):
        errs.append(f"pointer key order {list(ptr.keys())} != {list(POINTER_FIELDS)}")
    for k in POINTER_FIELDS:
        if k not in ptr:
            errs.append(f"missing {k}")
    if "attempt_id" in ptr and not isinstance(ptr["attempt_id"], int):
        errs.append("attempt_id not int")
    if "cents" in ptr and not isinstance(ptr["cents"], int):
        errs.append("cents not int")
    if ptr.get("source") != "payZ":
        errs.append(f"source {ptr.get('source')!r} != 'payZ'")
    if ptr.get("outcome") not in OUTCOMES:
        errs.append(f"outcome {ptr.get('outcome')!r} not in {sorted(OUTCOMES)}")
    for k in ("being_id", "machine_id", "to", "note", "outcome", "source"):
        if k in ptr and not isinstance(ptr[k], str):
            errs.append(f"{k} not str")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", type=Path, help="envelope JSON path")
    args = ap.parse_args()
    try:
        env = json.loads(args.path.read_text())
    except Exception as e:
        print(json.dumps({"ok": False, "error": type(e).__name__, "detail": str(e)}))
        return 1
    errs = validate(env)
    out = {"ok": not errs, "path": str(args.path), "errors": errs}
    if not errs and isinstance(env.get("pointer"), dict):
        out["outcome"] = env["pointer"]["outcome"]
        out["attempt_id"] = env["pointer"]["attempt_id"]
    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
