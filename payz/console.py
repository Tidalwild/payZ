"""One loopback console. Human and agent enter here. Only the process may send."""

from __future__ import annotations

import json
import secrets
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

from .aioz_adapter import ledger_pointer_from_attempt
from .kernel import Grant, Kernel, Propose
from .pocket import Pocket


DIR = Path.home() / ".payz"
HUMAN = DIR / "human.token"
AGENT = DIR / "agent.token"

PAGE = Path(__file__).with_name("console.html").read_text()


def ensure_tokens() -> tuple[str, str]:
    DIR.mkdir(parents=True, exist_ok=True)
    if not HUMAN.exists():
        HUMAN.write_text(secrets.token_urlsafe(24))
        HUMAN.chmod(0o600)
    if not AGENT.exists():
        AGENT.write_text(secrets.token_urlsafe(24))
        AGENT.chmod(0o600)
    return HUMAN.read_text().strip(), AGENT.read_text().strip()


class Console:
    """HTTP face. send() is not a public verb — only allow()."""

    def __init__(self, kernel: Kernel, human_token: str, agent_token: str, save=None):
        self.kernel = kernel
        self.human_token = human_token
        self.agent_token = agent_token
        self.save = save

    def seat(self, token: str, declared: str) -> Optional[str]:
        if token == self.human_token and declared == "human":
            return "human"
        if token == self.agent_token and declared in ("agent", "model"):
            return "agent"
        return None


    def _pointer(self, seat: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Export LedgerPointer JSON for aioZ cite. Human only; no aioZ import."""
        if seat is None:
            return 401, {"ok": False, "refuse": "no_seat"}
        if seat != "human":
            return 403, {"ok": False, "refuse": "human_only"}
        try:
            aid = int(body.get("id") or 0)
        except (TypeError, ValueError):
            return 400, {"ok": False, "refuse": "bad_id"}
        if aid < 1:
            return 400, {"ok": False, "refuse": "bad_id"}
        row = None
        for a in self.kernel.attempts:
            if a.id == aid:
                row = asdict(a)
                break
        if row is None:
            return 404, {"ok": False, "refuse": "missing_attempt"}
        return 200, {"ok": True, "pointer": ledger_pointer_from_attempt(row).to_dict()}

    def handle(self, method: str, path: str, seat: Optional[str], body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if path == "/v1/state" and method == "GET":
            if seat is None:
                return 401, {"ok": False, "refuse": "no_seat"}
            return 200, {"ok": True, "state": self.kernel.dump_state(), "log": self.kernel.log()}
        if path == "/v1/log" and method == "GET":
            if seat is None:
                return 401, {"ok": False, "refuse": "no_seat"}
            return 200, {"ok": True, "attempts": self.kernel.log()}
        if path == "/v1/pocket" and method == "GET":
            if seat is None:
                return 401, {"ok": False, "refuse": "no_seat"}
            pk = self.kernel.pocket.as_dict() if self.kernel.pocket else None
            return 200, {"ok": True, "pocket": pk}
        if path == "/v1/pointer" and method == "GET":
            return self._pointer(seat, body)
        if method != "POST":
            return 404, {"ok": False, "refuse": "no_route"}
        if path == "/v1/propose":
            if seat not in ("human", "agent"):
                return 401, {"ok": False, "refuse": "no_seat"}
            by = "human" if seat == "human" else "model"
            out = self.kernel.propose(
                Propose(
                    to=str(body.get("to") or ""),
                    cents=int(body.get("cents") or 0),
                    merchant=str(body.get("merchant") or ""),
                    currency=str(body.get("currency") or "USD"),
                    by=by,
                )
            )
            if out.get("ok") and self.save:
                self.save()
            return 200, out
        if path == "/v1/grant":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            out = self.kernel.set_grant(
                Grant(str(body.get("to") or ""), int(body.get("cents") or 0), int(body.get("uses") or 1))
            )
            if not out.get("ok"):
                return 200, out
            if self.save:
                self.save()
            return 200, out
        if path == "/v1/ask":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            out = self.kernel.ask("human")
            if self.save:
                self.save()
            return 200, out
        if path == "/v1/allow":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            asked = self.kernel.ask("human")
            if not asked.get("ok"):
                return 200, asked
            sent = self.kernel.send("kernel")
            if self.save:
                self.save()
            return 200, {"ok": sent.get("ok"), "ask": asked, "send": sent}
        if path == "/v1/send":
            return 403, {"ok": False, "refuse": "no_public_send", "note": "use /v1/allow"}
        if path == "/v1/inspect":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            aid = int(body.get("id") or 0)
            # Recording rail only: optional link_status mirrors CLI --link-status.
            # Never accepted on live LinkWorld (no silent remote mutation).
            status = body.get("link_status")
            world = self.kernel.world
            if status is not None:
                live = bool(getattr(world, "live", False))
                if live or not hasattr(world, "set_status"):
                    return 400, {
                        "ok": False,
                        "refuse": "link_status_recording_only",
                        "note": "link_status is for --world link recording; live uses retrieve",
                    }
                world.set_status(aid, str(status))
                if self.save:
                    self.save()
            out = self.kernel.inspect(aid)
            if out.get("ok") and self.save:
                self.save()
            return 200, out
        if path == "/v1/pocket/bind":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            out = self.kernel.bind_pocket(
                Pocket(
                    being_id=str(body.get("being_id") or ""),
                    machine_id=str(body.get("machine_id") or ""),
                    cap_cents=int(body.get("cap_cents") or 0),
                    spent_cents=int(body.get("spent_cents") or 0),
                    frozen=bool(body.get("frozen")),
                )
            )
            if out.get("ok") and self.save:
                self.save()
            return 200, out
        if path == "/v1/pocket/freeze":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            out = self.kernel.freeze_pocket()
            if out.get("ok") and self.save:
                self.save()
            return 200, out
        if path == "/v1/pocket/thaw":
            if seat != "human":
                return 403, {"ok": False, "refuse": "human_only"}
            out = self.kernel.thaw_pocket("human")
            if out.get("ok") and self.save:
                self.save()
            return 200, out
        if path == "/v1/pointer":
            return self._pointer(seat, body)
        return 404, {"ok": False, "refuse": "no_route"}


def make_handler(console: Console):
    class Handler(BaseHTTPRequestHandler):
        def _read_json(self) -> dict[str, Any]:
            n = int(self.headers.get("content-length") or 0)
            if n <= 0:
                return {}
            raw = self.rfile.read(n)
            if not raw:
                return {}
            return json.loads(raw.decode())

        def _write(self, code: int, payload: dict[str, Any] | str, html: bool = False) -> None:
            data = payload if isinstance(payload, str) else json.dumps(payload)
            body = data.encode()
            self.send_response(code)
            self.send_header("content-type", "text/html; charset=utf-8" if html else "application/json")
            self.send_header("content-length", str(len(body)))
            self.send_header("cache-control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path in ("/", "/index.html"):
                self._write(200, PAGE, html=True)
                return
            body: dict[str, Any] = {}
            qs = parse_qs(parsed.query)
            if "id" in qs and qs["id"]:
                try:
                    body["id"] = int(qs["id"][0])
                except ValueError:
                    body["id"] = qs["id"][0]
            seat = console.seat(self.headers.get("x-payz-token") or "", self.headers.get("x-payz-seat") or "")
            code, payload = console.handle("GET", path, seat, body)
            self._write(code, payload)

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            seat = console.seat(self.headers.get("x-payz-token") or "", self.headers.get("x-payz-seat") or "")
            try:
                body = self._read_json()
            except json.JSONDecodeError:
                self._write(400, {"ok": False, "refuse": "bad_json"})
                return
            code, payload = console.handle("POST", path, seat, body)
            self._write(code, payload)

        def log_message(self, fmt: str, *args: Any) -> None:
            return

    return Handler


def serve(kernel: Kernel, host: str = "127.0.0.1", port: int = 8787, save=None) -> None:
    human, agent = ensure_tokens()
    httpd = ThreadingHTTPServer(
        (host, port), make_handler(Console(kernel, human, agent, save=save))
    )
    print(json.dumps({
        "ok": True,
        "listen": f"http://{host}:{port}",
        "human_token_file": str(HUMAN),
        "agent_token_file": str(AGENT),
        "note": "loopback only; agent token can propose, not Allow",
    }))
    httpd.serve_forever()
