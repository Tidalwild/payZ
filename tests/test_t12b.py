"""M1 — T12b recording-rail acceptance."""

import tempfile
import unittest
from pathlib import Path

from payz.aioz_adapter import (
    LINK_NOT_SENT,
    LINK_SENT,
    LINK_STILL_UNKNOWN,
    outcome_from_link_status,
)
from payz.console import Console
from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world_link import LinkWorld


def box():
    d = Path(tempfile.mkdtemp())
    w = LinkWorld(live=False, map_path=d / "map.json")
    k = Kernel(d / "tape.jsonl", w)
    c = Console(k, "H", "A")
    return k, w, c


class T12bRecordingTests(unittest.TestCase):
    def test_status_map_succeeded_denied_pending_approved(self):
        self.assertEqual(outcome_from_link_status("succeeded"), "Sent")
        for s in LINK_NOT_SENT:
            self.assertEqual(outcome_from_link_status(s), "NotSent")
        for s in LINK_STILL_UNKNOWN:
            self.assertEqual(outcome_from_link_status(s), "Uncertain")

    def test_full_path_each_terminal_and_unknown_status(self):
        k, w, c = box()
        c.handle(
            "POST", "/v1/grant", "human", {"to": "starlink.com", "cents": 8000, "uses": 20}
        )
        cases = [
            ("succeeded", Outcome.SENT.value, True),
            ("denied", Outcome.NOT_SENT.value, True),
            ("expired", Outcome.NOT_SENT.value, True),
            ("canceled", Outcome.NOT_SENT.value, True),
            ("failed", Outcome.NOT_SENT.value, True),
            ("pending_approval", Outcome.UNCERTAIN.value, False),
            ("approved", Outcome.UNCERTAIN.value, False),
        ]
        for status, expected, closes in cases:
            c.handle(
                "POST",
                "/v1/propose",
                "agent",
                {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"},
            )
            code, allow = c.handle("POST", "/v1/allow", "human", {})
            self.assertEqual(code, 200)
            self.assertEqual(allow["send"]["attempt"]["outcome"], Outcome.UNCERTAIN.value)
            aid = allow["send"]["attempt"]["id"]
            w.set_status(aid, status)
            out = k.inspect(aid)
            if closes:
                self.assertTrue(out["ok"], msg=status)
                self.assertEqual(out["attempt"]["outcome"], expected)
            else:
                self.assertFalse(out["ok"], msg=status)
                self.assertEqual(out["error"], "still unknown")
                # close so next Allow is not blocked by open Uncertain
                w.set_status(aid, "denied")
                self.assertTrue(k.inspect(aid)["ok"])

    def test_agent_cannot_create_link_request(self):
        _, w, c = box()
        c.handle(
            "POST", "/v1/grant", "human", {"to": "starlink.com", "cents": 8000, "uses": 1}
        )
        c.handle(
            "POST",
            "/v1/propose",
            "agent",
            {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"},
        )
        code, out = c.handle("POST", "/v1/allow", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")
        self.assertEqual(w.by_attempt, {})

    def test_uncertain_blocks_retry(self):
        k, _, c = box()
        c.handle(
            "POST", "/v1/grant", "human", {"to": "starlink.com", "cents": 8000, "uses": 2}
        )
        c.handle(
            "POST",
            "/v1/propose",
            "agent",
            {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"},
        )
        c.handle("POST", "/v1/allow", "human", {})
        again = k.send("kernel")
        self.assertEqual(again["refuse"], Refuse.OPEN_UNCERTAIN.value)


if __name__ == "__main__":
    unittest.main()
