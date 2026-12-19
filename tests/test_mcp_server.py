"""Tests for payZ agent-only stdio MCP server."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from payz.kernel import Grant, Kernel
from payz.mcp_server import handle_mcp_request
from payz.pocket import Pocket
from payz.world import StubWorld


class TestMcpServer(unittest.TestCase):
    def _kernel(self, td: str) -> Kernel:
        return Kernel(Path(td) / "tape.jsonl", StubWorld("ack"))

    def test_cross_process_reload_and_real_status_fields(self):
        with tempfile.TemporaryDirectory() as td:
            tape = Path(td) / "tape.jsonl"
            state = Path(td) / "state.json"

            def load_k() -> Kernel:
                k = Kernel(tape, StubWorld("ack"))
                if state.exists():
                    k.load_state(json.loads(state.read_text()))
                return k

            def save_k(k: Kernel) -> None:
                state.write_text(json.dumps(k.dump_state()))

            init_k = load_k()
            init_k.bind_pocket(Pocket(being_id="agent-1", machine_id="box-1", cap_cents=5000))
            init_k.set_grant(Grant(to="starlink.com", max_cents=3000, max_uses=3))
            save_k(init_k)

            stale_k = load_k()

            # 1. MCP proposes spend
            prop = handle_mcp_request(
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {
                        "name": "payz_propose",
                        "arguments": {"to": "starlink.com", "cents": 1500, "currency": "USD"},
                    },
                },
                stale_k,
                save=save_k,
                reload_kernel=load_k,
            )
            self.assertTrue(json.loads(prop["result"]["content"][0]["text"])["ok"])

            # 2. Separate CLI process approves & sends
            cli_k = load_k()
            self.assertTrue(cli_k.ask("human")["ok"])
            self.assertTrue(cli_k.send("kernel")["ok"])
            save_k(cli_k)

            # 3. Same MCP loop sees Sent outcome with real fields (no None by/state)
            st = handle_mcp_request(
                {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "payz_status", "arguments": {"id": 1}}},
                stale_k,
                save=save_k,
                reload_kernel=load_k,
            )
            att = json.loads(st["result"]["content"][0]["text"])["attempt"]
            self.assertEqual(att["outcome"], "Sent")
            self.assertEqual(att["note"], "ack")
            self.assertTrue(att["at"])
            self.assertNotIn("by", att)
            self.assertNotIn("state", att)

            # 4. Pocket limits reflect spent_cents and subsequent propose does not clobber it
            lim = handle_mcp_request(
                {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "payz_pocket_limits", "arguments": {}}},
                stale_k,
                save=save_k,
                reload_kernel=load_k,
            )
            self.assertEqual(json.loads(lim["result"]["content"][0]["text"])["pocket"]["spent_cents"], 1500)

            handle_mcp_request(
                {
                    "jsonrpc": "2.0",
                    "id": 13,
                    "method": "tools/call",
                    "params": {
                        "name": "payz_propose",
                        "arguments": {"to": "starlink.com", "cents": 500, "currency": "USD"},
                    },
                },
                stale_k,
                save=save_k,
                reload_kernel=load_k,
            )
            after = load_k()
            self.assertEqual(after.pocket.spent_cents, 1500)
            self.assertEqual(after.uses, 1)

    def test_initialize_list_propose_status_and_limits(self):
        with tempfile.TemporaryDirectory() as td:
            k = self._kernel(td)
            k.bind_pocket(Pocket(being_id="agent-1", machine_id="box-1", cap_cents=5000))

            init = handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, k)
            self.assertEqual(init["result"]["serverInfo"]["name"], "payz")

            listed = handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, k)
            names = [t["name"] for t in listed["result"]["tools"]]
            self.assertEqual(names, ["payz_propose", "payz_status", "payz_pocket_limits"])

            self.assertIsNone(handle_mcp_request({"jsonrpc": "2.0", "method": "notifications/initialized"}, k))

            prop = handle_mcp_request(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "payz_propose",
                        "arguments": {"to": "starlink.com", "cents": 1500, "currency": "USD"},
                    },
                },
                k,
            )
            payload = json.loads(prop["result"]["content"][0]["text"])
            self.assertTrue(payload["ok"])
            self.assertEqual(len(k.attempts), 0)  # propose NEVER disposes funds!

            st = handle_mcp_request(
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "payz_status", "arguments": {}}},
                k,
            )
            st_payload = json.loads(st["result"]["content"][0]["text"])
            self.assertTrue(st_payload["ok"])
            self.assertEqual(st_payload["attempts"], [])

            lim = handle_mcp_request(
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "payz_pocket_limits", "arguments": {}}},
                k,
            )
            lim_payload = json.loads(lim["result"]["content"][0]["text"])
            self.assertEqual(lim_payload["pocket"]["cap_cents"], 5000)

    def test_refuses_human_only_and_vault_operations(self):
        with tempfile.TemporaryDirectory() as td:
            k = self._kernel(td)
            for forbidden in ("allow", "grant", "thaw", "vault-list", "vault_secret"):
                resp = handle_mcp_request(
                    {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": forbidden, "arguments": {}}},
                    k,
                )
                self.assertIn("error", resp)
                self.assertEqual(resp["error"]["code"], -32003)


if __name__ == "__main__":
    unittest.main()
