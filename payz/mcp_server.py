"""Zero-dependency JSON-RPC 2.0 stdio MCP server exposing ONLY agent-safe payZ tools.

Agents can propose spends, inspect sanitized attempt statuses, and read pocket limits.
Privileged operations (allow, grant, thaw, vault secrets) are permanently refused.
"""
from __future__ import annotations

from dataclasses import asdict
import json
import sys
from typing import Callable

from .kernel import Kernel, Propose

ALLOWED_TOOLS = [
    {
        "name": "payz_propose",
        "description": "Propose a spend for human review. Never disposes funds or calls payment rails.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "cents": {"type": "integer", "minimum": 1},
                "merchant": {"type": "string"},
                "currency": {"type": "string"},
            },
            "required": ["to", "cents"],
        },
    },
    {
        "name": "payz_status",
        "description": "Return sanitized attempt status (no PAN/CVC/tokens). Pass optional attempt id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
            },
        },
    },
    {
        "name": "payz_pocket_limits",
        "description": "Return active pocket cap, spent/reserved amount, and frozen state.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

HUMAN_ONLY_REFUSED = {"allow", "grant", "ask", "thaw", "pocket-thaw", "vault-add", "vault-list", "vault-remove", "vault-bind"}


def _ok(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _err(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_result(payload: dict, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
        "isError": is_error,
    }


def _sanitize_attempt(row: dict) -> dict:
    return {
        "id": row.get("id"),
        "to": row.get("to"),
        "cents": row.get("cents"),
        "merchant": row.get("merchant"),
        "currency": row.get("currency"),
        "outcome": row.get("outcome"),
        "note": row.get("note"),
        "at": row.get("at"),
    }


def _invoke_save(save: Callable | None, active: Kernel) -> None:
    if save is None:
        return
    try:
        save(active)
    except TypeError:
        save()


def handle_mcp_request(
    req: dict,
    kernel: Kernel,
    save: Callable | None = None,
    reload_kernel: Callable[[], Kernel] | None = None,
) -> dict | None:
    method = str(req.get("method") or "")
    req_id = req.get("id")
    if req_id is None or method == "notifications/initialized":
        return None
    if method == "initialize":
        return _ok(
            req_id,
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "payz", "version": "0.1.0"},
            },
        )
    if method == "tools/list":
        return _ok(req_id, {"tools": ALLOWED_TOOLS})
    if method != "tools/call":
        return _err(req_id, -32601, f"method not found: {method}")

    params = req.get("params") or {}
    name = str(params.get("name") or "")
    args = params.get("arguments") or {}

    if name in HUMAN_ONLY_REFUSED or name.startswith("vault"):
        return _err(req_id, -32003, f"human_only_operation_refused: {name}")

    active = reload_kernel() if reload_kernel is not None else kernel

    if name == "payz_propose":
        to = str(args.get("to") or "").strip()
        cents = args.get("cents")
        if not to or not isinstance(cents, int) or isinstance(cents, bool) or cents <= 0:
            return _ok(req_id, _tool_result({"ok": False, "error": "invalid_proposal_args"}, is_error=True))
        merchant = str(args.get("merchant") or to).strip()
        currency = str(args.get("currency") or "USD").strip().upper()
        # Agent seat always submits with by="model" — never human!
        res = active.propose(Propose(to=to, cents=cents, merchant=merchant, currency=currency, by="model"))
        _invoke_save(save, active)
        return _ok(req_id, _tool_result(res, is_error=not res.get("ok", False)))

    if name == "payz_status":
        rows = [_sanitize_attempt(asdict(a)) for a in active.attempts]
        aid = args.get("id")
        if isinstance(aid, int) and not isinstance(aid, bool):
            match = next((r for r in rows if r["id"] == aid), None)
            if match is None:
                return _ok(req_id, _tool_result({"ok": False, "error": "missing_attempt"}, is_error=True))
            return _ok(req_id, _tool_result({"ok": True, "attempt": match}))
        return _ok(req_id, _tool_result({"ok": True, "attempts": rows[-20:]}))

    if name == "payz_pocket_limits":
        pocket = active.pocket.as_dict() if active.pocket else None
        return _ok(req_id, _tool_result({"ok": True, "pocket": pocket}))

    return _err(req_id, -32601, f"unknown tool: {name}")


def run_stdio_mcp(
    kernel: Kernel,
    save: Callable | None = None,
    reload_kernel: Callable[[], Kernel] | None = None,
) -> None:
    for line in sys.stdin:
        text = line.strip()
        if not text:
            continue
        try:
            req = json.loads(text)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps(_err(None, -32700, f"parse error: {exc}")) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_mcp_request(req, kernel, save=save, reload_kernel=reload_kernel)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
