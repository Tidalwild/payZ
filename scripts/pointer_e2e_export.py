#!/usr/bin/env python3
"""M6 rush — end-to-end pointer export for aioZ cite_from_response.

Recording rail only (no live Link). Boots ephemeral ThreadingHTTPServer, then:

  human pocket-bind + grant
  → agent propose
  → human Allow → Uncertain
  → (optional) write Uncertain envelope
  → human inspect with link_status → Sent|NotSent
  → GET /v1/pointer
  → write {ok, pointer} JSON files aioZ cite_from_response can ingest
  → agent GET /v1/pointer → 403 sabotage

Usage:
  python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr
  python3 scripts/pointer_e2e_export.py --out-dir /tmp/payz-ptr --status denied
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from payz.aioz_adapter import POINTER_FIELDS
from payz.console import Console, make_handler
from payz.kernel import Kernel
from payz.world_link import LinkWorld

HUMAN = "H"
AGENT = "A"


def _req(base: str, method: str, path: str, seat: str, token: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={
            "content-type": "application/json",
            "x-payz-seat": seat,
            "x-payz-token": token,
        },
    )
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            raw = e.read().decode()
            code = e.code
        finally:
            e.close()
        try:
            out = json.loads(raw)
        except json.JSONDecodeError:
            out = {"ok": False, "raw": raw}
        out.setdefault("http", code)
        out.setdefault("ok", False)
        return out


def _write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Preserve key order; trailing newline for golden-style files.
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def _assert_pointer(ptr: dict, outcome: str) -> None:
    assert list(ptr.keys()) == list(POINTER_FIELDS), ptr.keys()
    assert ptr["outcome"] == outcome
    assert ptr["source"] == "payZ"
    assert isinstance(ptr["attempt_id"], int) and ptr["attempt_id"] >= 1
    assert isinstance(ptr["cents"], int)


def run(out_dir: Path, link_status: str = "succeeded") -> dict:
    """Full propose→grant→Allow→inspect→pointer path; write envelopes under out_dir."""
    d = Path(tempfile.mkdtemp())
    world = LinkWorld(live=False, map_path=d / "map.json")
    kernel = Kernel(d / "tape.jsonl", world)
    console = Console(kernel, HUMAN, AGENT)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    expected = "Sent" if link_status == "succeeded" else "NotSent"
    try:
        # agent cannot Allow
        denied = _req(base, "POST", "/v1/allow", "agent", AGENT, {})
        assert denied.get("ok") is False
        assert denied.get("refuse") in ("human_only", "no_seat") or denied.get("http") == 403

        assert _req(
            base,
            "POST",
            "/v1/pocket/bind",
            "human",
            HUMAN,
            {"being_id": "andy", "machine_id": "studio-1", "cap_cents": 8000},
        ).get("ok")

        assert _req(
            base,
            "POST",
            "/v1/grant",
            "human",
            HUMAN,
            {"to": "starlink.com", "cents": 8000, "uses": 1},
        ).get("ok")

        assert _req(
            base,
            "POST",
            "/v1/propose",
            "agent",
            AGENT,
            {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com", "currency": "USD"},
        ).get("ok")

        allow = _req(base, "POST", "/v1/allow", "human", HUMAN, {})
        assert allow.get("ok")
        attempt = allow["send"]["attempt"]
        assert attempt["outcome"] == "Uncertain"
        aid = attempt["id"]

        # Mid-path Uncertain envelope (aioZ may cite pending)
        unc = _req(base, "GET", f"/v1/pointer?id={aid}", "human", HUMAN, None)
        assert unc.get("ok")
        _assert_pointer(unc["pointer"], "Uncertain")
        unc_env = {"ok": True, "pointer": unc["pointer"]}
        _write_json(out_dir / "response.uncertain.json", unc_env)
        _write_json(out_dir / "response.ok_uncertain.json", unc_env)
        _write_json(out_dir / "pointer.uncertain.json", unc["pointer"])

        # Settle recording status via inspect (recording-only link_status)
        closed = _req(
            base,
            "POST",
            "/v1/inspect",
            "human",
            HUMAN,
            {"id": aid, "link_status": link_status},
        )
        assert closed.get("ok") and closed["attempt"]["outcome"] == expected

        ptr_env = _req(base, "GET", f"/v1/pointer?id={aid}", "human", HUMAN, None)
        assert ptr_env.get("ok")
        _assert_pointer(ptr_env["pointer"], expected)
        assert ptr_env["pointer"]["being_id"] == "andy"
        assert ptr_env["pointer"]["machine_id"] == "studio-1"

        # Envelope for aioZ cite_from_response / pointer_from_response
        envelope = {"ok": True, "pointer": ptr_env["pointer"]}
        stem = "sent" if expected == "Sent" else "not_sent"
        _write_json(out_dir / f"response.{stem}.json", envelope)
        ok_alias = {
            "sent": "response.ok_sent.json",
            "not_sent": "response.ok_not_sent.json",
            "uncertain": "response.ok_uncertain.json",
        }.get(stem)
        if ok_alias:
            _write_json(out_dir / ok_alias, envelope)
        _write_json(out_dir / f"pointer.{stem}.json", ptr_env["pointer"])
        # Canonical name for handoff: pointer.json = closed envelope
        _write_json(out_dir / "pointer.json", envelope)

        # Self-check envelope shape (no aioZ import)
        assert list(envelope.keys()) == ["ok", "pointer"]
        assert list(envelope["pointer"].keys()) == list(POINTER_FIELDS)

        # Sabotage: agent seat cannot GET /v1/pointer
        agent_ptr = _req(base, "GET", f"/v1/pointer?id={aid}", "agent", AGENT, None)
        assert agent_ptr.get("ok") is False
        assert agent_ptr.get("http") == 403
        assert agent_ptr.get("refuse") == "human_only"

        return {
            "ok": True,
            "rail": "recording",
            "listen": base,
            "out_dir": str(out_dir.resolve()),
            "attempt_id": aid,
            "link_status": link_status,
            "outcome": expected,
            "pointer": ptr_env["pointer"],
            "files": sorted(p.name for p in out_dir.iterdir() if p.is_file()),
            "agent_cannot_pointer": True,
            "note": "feed pointer.json (or response.*.json) to aioZ cite_from_response — no payZ import",
        }
    finally:
        httpd.shutdown()
        httpd.server_close()



def run_both(out_dir: Path) -> dict:
    """Sent + NotSent paths into the same out_dir (aioZ handoff kit)."""
    out_dir = Path(out_dir)
    sent = run(out_dir / "_sent_work", link_status="succeeded")
    # Move/copy key files to out_dir root
    import shutil
    work = Path(sent["out_dir"])
    for name in (
        "pointer.json",
        "pointer.sent.json",
        "response.sent.json",
        "response.ok_sent.json",
        "pointer.uncertain.json",
        "response.uncertain.json",
        "response.ok_uncertain.json",
    ):
        src_p = work / name
        if src_p.is_file():
            shutil.copy2(src_p, out_dir / name)
    # Prefer closed Sent as canonical pointer.json
    not_sent = run(out_dir / "_not_sent_work", link_status="denied")
    work2 = Path(not_sent["out_dir"])
    for name in (
        "pointer.not_sent.json",
        "response.not_sent.json",
        "response.ok_not_sent.json",
    ):
        src_p = work2 / name
        if src_p.is_file():
            shutil.copy2(src_p, out_dir / name)
    # Restore Sent envelope as pointer.json (canonical handoff)
    shutil.copy2(out_dir / "response.sent.json", out_dir / "pointer.json")
    files = sorted(p.name for p in out_dir.iterdir() if p.is_file())
    return {
        "ok": True,
        "rail": "recording",
        "mode": "both",
        "out_dir": str(out_dir.resolve()),
        "sent": {"attempt_id": sent["attempt_id"], "outcome": "Sent", "pointer": sent["pointer"]},
        "not_sent": {
            "attempt_id": not_sent["attempt_id"],
            "outcome": "NotSent",
            "pointer": not_sent["pointer"],
        },
        "files": files,
        "agent_cannot_pointer": True,
        "note": "pointer.json is Sent envelope; also response.not_sent.json for aioZ cite_from_response",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out-dir",
        required=True,
        help="directory to write pointer.json + response/pointer envelopes",
    )
    ap.add_argument(
        "--status",
        default="succeeded",
        choices=("succeeded", "denied", "expired", "canceled", "failed"),
        help="recording Link status fed to inspect (default succeeded→Sent)",
    )
    ap.add_argument(
        "--both",
        action="store_true",
        help="run Sent + NotSent paths; write full handoff kit under --out-dir",
    )
    args = ap.parse_args()
    try:
        if args.both:
            out = run_both(Path(args.out_dir))
        else:
            out = run(Path(args.out_dir), link_status=args.status)
    except AssertionError as e:
        print(json.dumps({"ok": False, "error": "assert", "detail": str(e)}))
        return 1
    except Exception as e:
        print(json.dumps({"ok": False, "error": type(e).__name__, "detail": str(e)}))
        return 1
    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
