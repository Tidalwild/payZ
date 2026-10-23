#!/usr/bin/env python3
"""M5 — HTTP serve smoke on the recording Link rail (no live money).

Boots ThreadingHTTPServer on an ephemeral port, then:
  human pocket-bind + grant → agent propose → human allow → Uncertain
  → human inspect with link_status succeeded → Sent
  → second path denied → NotSent
  → human GET/POST /v1/pointer → LedgerPointer JSON
  → agent cannot Allow or pointer
"""

from __future__ import annotations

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
            out = {"ok": False, "http": code, "raw": raw}
        out.setdefault("http", code)
        return out


def run() -> dict:
    d = Path(tempfile.mkdtemp())
    world = LinkWorld(live=False, map_path=d / "map.json")
    kernel = Kernel(d / "tape.jsonl", world)
    console = Console(kernel, HUMAN, AGENT)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        # agent cannot Allow
        denied = _req(base, "POST", "/v1/allow", "agent", AGENT, {})
        assert denied.get("ok") is False
        assert denied.get("refuse") in ("human_only", "no_seat")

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
            {"to": "starlink.com", "cents": 8000, "uses": 2},
        ).get("ok")

        # Sent path
        assert _req(
            base,
            "POST",
            "/v1/propose",
            "agent",
            AGENT,
            {"to": "starlink.com", "cents": 500, "merchant": "starlink.com", "currency": "USD"},
        ).get("ok")
        allow = _req(base, "POST", "/v1/allow", "human", HUMAN, {})
        assert allow.get("ok")
        attempt = allow["send"]["attempt"]
        assert attempt["outcome"] == "Uncertain"
        aid = attempt["id"]
        sent = _req(
            base,
            "POST",
            "/v1/inspect",
            "human",
            HUMAN,
            {"id": aid, "link_status": "succeeded"},
        )
        assert sent.get("ok") and sent["attempt"]["outcome"] == "Sent"
        ptr = _req(base, "GET", f"/v1/pointer?id={aid}", "human", HUMAN, None)
        assert ptr.get("ok") and ptr["pointer"]["outcome"] == "Sent"
        assert ptr["pointer"]["source"] == "payZ"
        assert ptr["pointer"]["being_id"] == "andy"
        agent_ptr = _req(base, "GET", f"/v1/pointer?id={aid}", "agent", AGENT, None)
        assert agent_ptr.get("ok") is False
        assert agent_ptr.get("http") == 403
        assert agent_ptr.get("refuse") == "human_only"

        # NotSent path
        assert _req(
            base,
            "POST",
            "/v1/propose",
            "agent",
            AGENT,
            {"to": "starlink.com", "cents": 500, "merchant": "starlink.com"},
        ).get("ok")
        allow2 = _req(base, "POST", "/v1/allow", "human", HUMAN, {})
        assert allow2.get("ok")
        aid2 = allow2["send"]["attempt"]["id"]
        assert allow2["send"]["attempt"]["outcome"] == "Uncertain"
        not_sent = _req(
            base,
            "POST",
            "/v1/inspect",
            "human",
            HUMAN,
            {"id": aid2, "link_status": "denied"},
        )
        assert not_sent.get("ok") and not_sent["attempt"]["outcome"] == "NotSent"
        ptr2 = _req(base, "POST", "/v1/pointer", "human", HUMAN, {"id": aid2})
        assert ptr2.get("ok") and ptr2["pointer"]["outcome"] == "NotSent"

        return {
            "ok": True,
            "rail": "recording",
            "listen": base,
            "sent": {"attempt_id": aid, "outcome": "Sent", "pointer": ptr["pointer"]},
            "not_sent": {"attempt_id": aid2, "outcome": "NotSent", "pointer": ptr2["pointer"]},
            "agent_cannot_allow": True,
            "agent_cannot_pointer": True,
        }
    finally:
        httpd.shutdown()
        httpd.server_close()


def main() -> int:
    try:
        out = run()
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
