"""M4 — pocket binding: cap + freeze kill-switch."""

import tempfile
import unittest
from pathlib import Path

from payz.console import Console
from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.pocket import Pocket
from payz.world import StubWorld
from payz.world_link import LinkWorld


def stub_box():
    d = Path(tempfile.mkdtemp())
    k = Kernel(d / "tape.jsonl", StubWorld("ack"))
    c = Console(k, "H", "A")
    return k, c


def link_box():
    d = Path(tempfile.mkdtemp())
    w = LinkWorld(live=False, map_path=d / "map.json")
    k = Kernel(d / "tape.jsonl", w)
    c = Console(k, "H", "A")
    return k, w, c


class PocketTests(unittest.TestCase):
    def test_freeze_blocks_allow_thaw_human_only(self):
        k, c = stub_box()
        c.handle(
            "POST",
            "/v1/pocket/bind",
            "human",
            {"being_id": "andy", "machine_id": "studio-1", "cap_cents": 5000},
        )
        c.handle("POST", "/v1/grant", "human", {"to": "@alice", "cents": 100, "uses": 2})
        c.handle("POST", "/v1/propose", "agent", {"to": "@alice", "cents": 100})
        c.handle("POST", "/v1/pocket/freeze", "human", {})
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(code, 200)
        self.assertEqual(out["send"]["refuse"], Refuse.POCKET_FROZEN.value)

        code, out = c.handle("POST", "/v1/pocket/thaw", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(k.thaw_pocket("model")["refuse"], Refuse.MODEL_DISPOSE.value)

        c.handle("POST", "/v1/pocket/thaw", "human", {})
        c.handle("POST", "/v1/propose", "agent", {"to": "@alice", "cents": 100})
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(out["send"]["attempt"]["outcome"], Outcome.SENT.value)
        att = out["send"]["attempt"]
        self.assertEqual(att["being_id"], "andy")
        self.assertEqual(att["machine_id"], "studio-1")

    def test_pocket_cap_refuse_whole(self):
        k, c = stub_box()
        c.handle(
            "POST",
            "/v1/pocket/bind",
            "human",
            {"being_id": "andy", "machine_id": "studio-1", "cap_cents": 100},
        )
        c.handle("POST", "/v1/grant", "human", {"to": "@alice", "cents": 500, "uses": 1})
        c.handle("POST", "/v1/propose", "agent", {"to": "@alice", "cents": 200})
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(out["send"]["refuse"], Refuse.POCKET_OVER_CAP.value)
        self.assertEqual(k.log(), [])

    def test_ids_on_link_uncertain_tape_row(self):
        k, w, c = link_box()
        c.handle(
            "POST",
            "/v1/pocket/bind",
            "human",
            {"being_id": "being-x", "machine_id": "mac-studio", "cap_cents": 9000},
        )
        c.handle(
            "POST", "/v1/grant", "human", {"to": "starlink.com", "cents": 8000, "uses": 1}
        )
        c.handle(
            "POST",
            "/v1/propose",
            "agent",
            {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"},
        )
        code, out = c.handle("POST", "/v1/allow", "human", {})
        att = out["send"]["attempt"]
        self.assertEqual(att["outcome"], Outcome.UNCERTAIN.value)
        self.assertEqual(att["being_id"], "being-x")
        self.assertEqual(att["machine_id"], "mac-studio")
        row = k.log()[0]
        self.assertEqual(row["being_id"], "being-x")
        self.assertEqual(row["machine_id"], "mac-studio")

    def test_agent_cannot_bind_or_freeze(self):
        _, c = stub_box()
        code, out = c.handle(
            "POST",
            "/v1/pocket/bind",
            "agent",
            {"being_id": "a", "machine_id": "m", "cap_cents": 100},
        )
        self.assertEqual(code, 403)
        code, out = c.handle("POST", "/v1/pocket/freeze", "agent", {})
        self.assertEqual(code, 403)

    def test_bad_pocket_refused(self):
        k, _ = stub_box()
        out = k.bind_pocket(Pocket(being_id="", machine_id="m", cap_cents=100))
        self.assertEqual(out["refuse"], Refuse.BAD_POCKET.value)

    def test_no_x_money_endpoints(self):
        # pocket module and console have no xmoney routes
        from payz import console as console_mod
        src = Path(console_mod.__file__).read_text()
        self.assertNotIn("xmoney", src.lower())
        self.assertNotIn("/v1/x", src)


if __name__ == "__main__":
    unittest.main()
