import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from payz.card_vault import CardVault
from payz.console import Console
from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world_card import CardWorld, status_to_landed

VISA = "4111111111111111"


def box(live: bool = False):
    d = Path(tempfile.mkdtemp())
    v = CardVault(d / "cards")
    v.add(VISA, exp_month=12, exp_year=2030, cvc="123", holder="Test", card_id="card_test")
    w = CardWorld(live=live, map_path=d / "map.json", vault=v)
    k = Kernel(d / "tape.jsonl", w)
    return k, w, v


class CardPathTests(unittest.TestCase):
    def test_allow_is_uncertain_until_retrieve(self):
        k, w, _ = box()
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000, merchant="Shop Example"))
        k.ask("human")
        out = k.send("kernel")
        self.assertEqual(out["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertIn(1, w.by_attempt)
        cite = w.cite_for(1)
        self.assertEqual(cite["brand"], "visa")
        self.assertEqual(cite["last4"], "1111")
        self.assertNotIn("pan", cite)

    def test_agent_retry_blocked_while_uncertain(self):
        k, _, _ = box()
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000, merchant="Shop Example"))
        k.ask("human")
        k.send("kernel")
        again = k.send("kernel")
        self.assertEqual(again["refuse"], Refuse.OPEN_UNCERTAIN.value)

    def test_inspect_succeeded_closes_sent(self):
        k, w, _ = box()
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000, merchant="Shop Example"))
        k.ask("human")
        k.send("kernel")
        w.set_status(1, "succeeded")
        out = k.inspect(1)
        self.assertTrue(out["ok"])
        self.assertEqual(out["attempt"]["outcome"], Outcome.SENT.value)

    def test_inspect_denied_closes_not_sent(self):
        k, w, _ = box()
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000, merchant="Shop Example"))
        k.ask("human")
        k.send("kernel")
        w.set_status(1, "denied")
        out = k.inspect(1)
        self.assertEqual(out["attempt"]["outcome"], Outcome.NOT_SENT.value)

    def test_inspect_pending_stays_unknown(self):
        k, _, _ = box()
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000, merchant="Shop Example"))
        k.ask("human")
        k.send("kernel")
        out = k.inspect(1)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "still unknown")

    def test_status_map(self):
        self.assertTrue(status_to_landed("succeeded"))
        self.assertTrue(status_to_landed("charged"))
        self.assertFalse(status_to_landed("declined"))
        self.assertIsNone(status_to_landed("pending_checkout"))

    def test_console_agent_cannot_allow(self):
        k, w, _ = box()
        c = Console(k, "H", "A")
        c.handle("POST", "/v1/grant", "human", {"to": "shop.example", "cents": 5000, "uses": 1})
        c.handle("POST", "/v1/propose", "agent", {"to": "shop.example", "cents": 5000, "merchant": "Shop"})
        code, out = c.handle("POST", "/v1/allow", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(w.by_attempt, {})
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(code, 200)
        self.assertEqual(out["send"]["attempt"]["outcome"], Outcome.UNCERTAIN.value)

    def test_no_active_card_refuses_not_sent(self):
        d = Path(tempfile.mkdtemp())
        v = CardVault(d / "cards")
        w = CardWorld(live=False, map_path=d / "map.json", vault=v)
        k = Kernel(d / "tape.jsonl", w)
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000))
        k.ask("human")
        out = k.send("kernel")
        self.assertEqual(out["attempt"]["outcome"], Outcome.NOT_SENT.value)
        self.assertIn("no active vault card", w.last_error)

    def test_card_live_without_flag_refuses(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PAYZ_CARD_LIVE", None)
            k, w, _ = box(live=True)
            k.set_grant(Grant("shop.example", 5000, 1))
            k.propose(Propose("shop.example", 5000))
            k.ask("human")
            out = k.send("kernel")
            self.assertEqual(out["attempt"]["outcome"], Outcome.NOT_SENT.value)
            self.assertIn("PAYZ_CARD_LIVE", w.last_error)

    def test_card_live_with_flag_arms_uncertain(self):
        with mock.patch.dict(os.environ, {"PAYZ_CARD_LIVE": "1"}):
            k, w, _ = box(live=True)
            k.set_grant(Grant("shop.example", 5000, 1))
            k.propose(Propose("shop.example", 5000, merchant="Shop"))
            k.ask("human")
            out = k.send("kernel")
            self.assertEqual(out["attempt"]["outcome"], Outcome.UNCERTAIN.value)
            rid = w.by_attempt[1]
            req = w.rec.retrieve(rid)
            self.assertTrue(req["live_armed"])
            self.assertEqual(req["brand"], "visa")
            self.assertEqual(req["last4"], "1111")
            # still pending — not fake Sent
            self.assertIsNone(w.inspect_remote(1))

    def test_recording_status_persists_across_reload(self):
        d = Path(tempfile.mkdtemp())
        v = CardVault(d / "cards")
        v.add(VISA, exp_month=12, exp_year=2030, cvc="123", card_id="card_test")
        map_path = d / "map.json"
        w = CardWorld(live=False, map_path=map_path, vault=v)
        k = Kernel(d / "tape.jsonl", w)
        k.set_grant(Grant("shop.example", 100, 1))
        k.propose(Propose("shop.example", 100))
        k.ask("human")
        k.send("kernel")
        w.set_status(1, "succeeded")
        w2 = CardWorld(live=False, map_path=map_path, vault=v)
        self.assertTrue(w2.inspect_remote(1) is True)

    def test_apply_carries_merchant_currency_and_cite(self):
        k, w, _ = box()
        k.set_grant(Grant("shop.example", 5000, 1))
        k.propose(Propose("shop.example", 5000, merchant="Shop Example", currency="EUR"))
        k.ask("human")
        k.send("kernel")
        rid = w.by_attempt[1]
        req = w.rec.retrieve(rid)
        self.assertEqual(req["merchant_name"], "Shop Example")
        self.assertEqual(req["currency"], "eur")
        self.assertEqual(req["last4"], "1111")


if __name__ == "__main__":
    unittest.main()
