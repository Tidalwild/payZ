"""M2 — aioZ adapter (payZ side only)."""

import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from payz.aioz_adapter import (
    AiozPayAdapter,
    LedgerPointer,
    ledger_pointer_from_attempt,
    outcome_from_link_status,
)
from payz.console import Console, make_handler
from payz.kernel import Kernel, Outcome
from payz.world_link import LinkWorld


def start_server(kernel, human="H", agent="A"):
    console = Console(kernel, human, agent)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, f"http://127.0.0.1:{port}", console


class AiozAdapterTests(unittest.TestCase):
    def tearDown(self):
        httpd = getattr(self, "_httpd", None)
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
            self._httpd = None

    def _link_box(self):
        d = Path(tempfile.mkdtemp())
        w = LinkWorld(live=False, map_path=d / "map.json")
        k = Kernel(d / "tape.jsonl", w)
        httpd, base, console = start_server(k)
        self._httpd = httpd
        self._world = w
        return k, w, AiozPayAdapter(base, agent_token="A", human_token="H")

    def test_two_ask_docs_contract_pointer_shape(self):
        ptr = LedgerPointer(
            attempt_id=1,
            outcome="Sent",
            being_id="andy",
            machine_id="studio-1",
            to="starlink.com",
            cents=8000,
        )
        raw = json.loads(ptr.to_json())
        self.assertEqual(raw["source"], "payZ")
        self.assertEqual(raw["attempt_id"], 1)
        self.assertEqual(raw["outcome"], "Sent")
        doc = (Path(__file__).resolve().parents[1] / "docs" / "AIOZ_ADAPTER.md").read_text()
        self.assertIn("capability grant", doc.lower())

    def test_agent_propose_human_allow_uncertain_inspect_pointer(self):
        k, w, ad = self._link_box()
        g = ad.grant("starlink.com", 8000, uses=1)
        self.assertTrue(g["ok"])
        p = ad.propose("starlink.com", 8000, merchant="starlink.com")
        self.assertTrue(p["ok"])
        # agent cannot allow via adapter using agent token
        # Agent token + declared human seat → no seat match → human_only 403
        code_body = ad._request("POST", "/v1/allow", "human", "A", {})
        self.assertIn(code_body[0], (401, 403))
        self.assertFalse(code_body[1].get("ok", True))

        allow = ad.allow()
        self.assertTrue(allow.get("ok"))
        attempt = allow["send"]["attempt"]
        self.assertEqual(attempt["outcome"], Outcome.UNCERTAIN.value)
        aid = attempt["id"]
        self.assertIn(aid, w.by_attempt)

        # still unknown
        pending = ad.inspect(aid)
        self.assertFalse(pending.get("ok"))
        self.assertEqual(pending.get("error"), "still unknown")

        w.set_status(aid, "succeeded")
        closed, pointer = ad.pointer_after_inspect(aid)
        self.assertTrue(closed["ok"])
        self.assertEqual(closed["attempt"]["outcome"], Outcome.SENT.value)
        self.assertIsNotNone(pointer)
        self.assertEqual(pointer.attempt_id, aid)
        self.assertEqual(pointer.outcome, "Sent")
        self.assertEqual(pointer.source, "payZ")

    def test_denied_yields_not_sent_pointer(self):
        _, w, ad = self._link_box()
        ad.grant("starlink.com", 500, uses=1)
        ad.propose("starlink.com", 500, merchant="starlink.com")
        allow = ad.allow()
        aid = allow["send"]["attempt"]["id"]
        w.set_status(aid, "denied")
        closed, pointer = ad.pointer_after_inspect(aid)
        self.assertEqual(closed["attempt"]["outcome"], Outcome.NOT_SENT.value)
        self.assertEqual(pointer.outcome, "NotSent")

    def test_outcome_helper_matches_law(self):
        self.assertEqual(outcome_from_link_status("succeeded"), "Sent")
        self.assertEqual(outcome_from_link_status("canceled"), "NotSent")
        self.assertEqual(outcome_from_link_status("approved"), "Uncertain")

    def test_ledger_pointer_from_attempt_row(self):
        row = {
            "id": 9,
            "outcome": "Sent",
            "being_id": "b",
            "machine_id": "m",
            "to": "@x",
            "cents": 1,
            "note": "remote landed",
        }
        ptr = ledger_pointer_from_attempt(row)
        self.assertEqual(ptr.to_dict()["attempt_id"], 9)


if __name__ == "__main__":
    unittest.main()
