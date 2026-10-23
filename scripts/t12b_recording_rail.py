#!/usr/bin/env python3
"""Automated T12b recording-rail path (no live money, no network Stripe).

propose → human Allow → Uncertain → set Link status → inspect → Sent|NotSent|unknown
Agent cannot create the Link request.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from payz.aioz_adapter import (
    LINK_NOT_SENT,
    LINK_SENT,
    LINK_STILL_UNKNOWN,
    ledger_pointer_from_attempt,
    outcome_from_link_status,
)
from payz.console import Console
from payz.kernel import Grant, Kernel, Outcome, Propose
from payz.world_link import LinkWorld


def run(out_dir: Path | None = None) -> dict:
    d = Path(tempfile.mkdtemp())
    world = LinkWorld(live=False, map_path=d / "map.json")
    kernel = Kernel(d / "tape.jsonl", world)
    console = Console(kernel, human_token="H", agent_token="A")

    # Agent cannot create Link request
    console.handle(
        "POST", "/v1/grant", "human", {"to": "starlink.com", "cents": 8000, "uses": 3}
    )
    code, _ = console.handle(
        "POST",
        "/v1/propose",
        "agent",
        {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"},
    )
    assert code == 200
    code, denied = console.handle("POST", "/v1/allow", "agent", {})
    assert code == 403 and denied.get("refuse") == "human_only"
    assert world.by_attempt == {}
    code, ap = console.handle("GET", "/v1/pointer", "agent", {"id": 1})
    assert code == 403 and ap.get("refuse") == "human_only"

    results = []
    for status in sorted(LINK_SENT | LINK_NOT_SENT | LINK_STILL_UNKNOWN):
        # fresh propose + human allow per status
        console.handle(
            "POST",
            "/v1/propose",
            "agent",
            {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"},
        )
        code, allow = console.handle("POST", "/v1/allow", "human", {})
        assert code == 200
        attempt = allow["send"]["attempt"]
        assert attempt["outcome"] == Outcome.UNCERTAIN.value
        aid = attempt["id"]
        world.set_status(aid, status)
        inspected = kernel.inspect(aid)
        expected = outcome_from_link_status(status)
        if expected == "Uncertain":
            assert inspected.get("ok") is False
            assert inspected.get("error") == "still unknown"
            outcome = Outcome.UNCERTAIN.value
            code, pout = console.handle("GET", "/v1/pointer", "human", {"id": aid})
            assert code == 200 and pout["ok"]
            pointer = pout["pointer"]
            assert pointer["outcome"] == "Uncertain"
        else:
            assert inspected.get("ok") is True
            outcome = inspected["attempt"]["outcome"]
            assert outcome == expected
            code, pout = console.handle("POST", "/v1/pointer", "human", {"id": aid})
            assert code == 200 and pout["ok"]
            pointer = pout["pointer"]
            assert pointer == ledger_pointer_from_attempt(inspected["attempt"]).to_dict()
        results.append(
            {
                "link_status": status,
                "attempt_id": aid,
                "outcome": outcome,
                "pointer": pointer,
            }
        )

    report = {
        "ok": True,
        "rail": "recording",
        "agent_cannot_create_link": True,
        "agent_cannot_pointer": True,
        "results": results,
        "map": {
            "succeeded": "Sent",
            "denied|expired|canceled|failed": "NotSent",
            "pending_approval|approved": "Uncertain (still unknown)",
        },
    }
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        files = []
        for row in results:
            stem = {
                "Sent": "sent",
                "NotSent": "not_sent",
                "Uncertain": "uncertain",
            }[row["outcome"]]
            # first of each outcome wins the canonical name
            env = {"ok": True, "pointer": row["pointer"]}
            name = f"response.{stem}.json"
            path = out_dir / name
            if not path.exists():
                path.write_text(json.dumps(env, indent=2, ensure_ascii=False) + "\n")
                files.append(name)
            ok_name = {
                "sent": "response.ok_sent.json",
                "not_sent": "response.ok_not_sent.json",
                "uncertain": "response.ok_uncertain.json",
            }[stem]
            ok_path = out_dir / ok_name
            if not ok_path.exists():
                ok_path.write_text(json.dumps(env, indent=2, ensure_ascii=False) + "\n")
                files.append(ok_name)
            # also per-attempt
            per = out_dir / f"attempt_{row['attempt_id']}.{stem}.json"
            per.write_text(json.dumps(env, indent=2, ensure_ascii=False) + "\n")
            files.append(per.name)
        # canonical Sent envelope if present
        sent = out_dir / "response.sent.json"
        if sent.is_file():
            (out_dir / "pointer.json").write_text(sent.read_text())
            files.append("pointer.json")
        report["out_dir"] = str(out_dir.resolve())
        report["files"] = sorted(set(files))
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=None, help="write {ok,pointer} envelopes per outcome")
    args = ap.parse_args()
    run(Path(args.out_dir) if args.out_dir else None)
