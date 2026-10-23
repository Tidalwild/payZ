import tempfile
import unittest
from pathlib import Path

from payz.console import Console
from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world_link import LinkWorld, status_to_landed


def box():
    d = Path(tempfile.mkdtemp())
    w = LinkWorld(live=False, map_path=d / "map.json")
    k = Kernel(d / "tape.jsonl", w)
    return k, w


class LinkPathTests(unittest.TestCase):
    def test_allow_is_uncertain_until_retrieve(self):
        k, w = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(Propose("starlink.com", 8000, merchant="starlink.com"))
        k.ask("human")
        out = k.send("kernel")
        self.assertEqual(out["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertIn(1, w.by_attempt)

    def test_agent_retry_blocked_while_uncertain(self):
        k, _ = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(Propose("starlink.com", 8000, merchant="starlink.com"))
        k.ask("human")
        k.send("kernel")
        again = k.send("kernel")
        self.assertEqual(again["refuse"], Refuse.OPEN_UNCERTAIN.value)

    def test_inspect_succeeded_closes_sent(self):
        k, w = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(Propose("starlink.com", 8000, merchant="starlink.com"))
        k.ask("human")
        k.send("kernel")
        w.set_status(1, "succeeded")
        out = k.inspect(1)
        self.assertTrue(out["ok"])
        self.assertEqual(out["attempt"]["outcome"], Outcome.SENT.value)

    def test_inspect_denied_closes_not_sent(self):
        k, w = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(Propose("starlink.com", 8000, merchant="starlink.com"))
        k.ask("human")
        k.send("kernel")
        w.set_status(1, "denied")
        out = k.inspect(1)
        self.assertEqual(out["attempt"]["outcome"], Outcome.NOT_SENT.value)

    def test_inspect_pending_stays_unknown(self):
        k, _ = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(Propose("starlink.com", 8000, merchant="starlink.com"))
        k.ask("human")
        k.send("kernel")
        out = k.inspect(1)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "still unknown")

    def test_approved_is_still_unknown_by_default(self):
        self.assertIsNone(status_to_landed("approved", False))
        self.assertTrue(status_to_landed("approved", True))
        self.assertTrue(status_to_landed("succeeded", False))

    def test_console_agent_cannot_create_link_request(self):
        k, w = box()
        c = Console(k, "H", "A")
        c.handle("POST", "/v1/grant", "human", {"to": "starlink.com", "cents": 8000, "uses": 1})
        c.handle("POST", "/v1/propose", "agent", {"to": "starlink.com", "cents": 8000, "merchant": "starlink.com"})
        code, out = c.handle("POST", "/v1/allow", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(w.by_attempt, {})
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(code, 200)
        self.assertEqual(out["send"]["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertEqual(len(w.by_attempt), 1)

    def test_rail_exception_stays_uncertain_not_not_sent(self):
        k, w = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(Propose("starlink.com", 8000, merchant="starlink.com"))
        k.ask("human")

        def boom(*_a, **_k):
            raise TimeoutError("link create timed out")

        w.rec.create = boom  # type: ignore[method-assign]
        out = k.send("kernel")
        self.assertEqual(out["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertNotEqual(out["attempt"]["outcome"], Outcome.NOT_SENT.value)
        self.assertIn("timed out", w.last_error)

    def test_apply_carries_merchant_and_currency(self):
        k, w = box()
        k.set_grant(Grant("starlink.com", 8000, 1))
        k.propose(
            Propose(
                "starlink.com",
                8000,
                merchant="Starlink Shop",
                currency="EUR",
            )
        )
        k.ask("human")
        k.send("kernel")
        rid = w.by_attempt[1]
        req = w.rec.retrieve(rid)
        self.assertEqual(req["merchant_name"], "Starlink Shop")
        self.assertEqual(req["currency"], "eur")


if __name__ == "__main__":
    unittest.main()


def test_recording_status_persists_across_reload(tmp_path):
    """CLI loads a fresh LinkWorld per process; map must carry req status."""
    map_path = tmp_path / "map.json"
    w = LinkWorld(live=False, map_path=map_path)
    rid = w.rec.create("starlink.com", 500, "USD", "t")
    w.by_attempt[1] = rid
    w._save()
    w.set_status(1, "succeeded")
    w2 = LinkWorld(live=False, map_path=map_path)
    assert w2.by_attempt[1] == rid
    assert w2.inspect_remote(1) is True
