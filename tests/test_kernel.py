import tempfile
import unittest
from pathlib import Path

from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world import StubWorld
from payz.world_link import LinkWorld
from payz.world_xmoney import XMoneyWorld


def k(mode="ack") -> Kernel:
    d = Path(tempfile.mkdtemp())
    return Kernel(d / "tape.jsonl", StubWorld(mode))


class KernelTests(unittest.TestCase):
    def test_model_cannot_ask_or_send(self):
        x = k()
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        self.assertEqual(x.ask("model")["refuse"], Refuse.MODEL_DISPOSE.value)
        self.assertEqual(x.send("model")["refuse"], Refuse.MODEL_DISPOSE.value)

    def test_happy_path_one_use(self):
        x = k("ack")
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        self.assertTrue(x.ask("human")["ok"])
        sent = x.send("kernel")
        self.assertEqual(sent["attempt"]["outcome"], Outcome.SENT.value)
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OVER_CAP.value)

    def test_over_cap_refuse_whole(self):
        x = k()
        x.set_grant(Grant("@alice", 100, 1))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OVER_CAP.value)
        self.assertEqual(x.log(), [])

    def test_uncertain_blocks_retry_until_remote_or_new_ask(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 3))
        x.propose(Propose("@alice", 2500, merchant="link:shop", currency="USD"))
        x.ask("human")
        u = x.send("kernel")
        self.assertEqual(u["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OPEN_UNCERTAIN.value)
        self.assertEqual(x.inspect(u["attempt"]["id"])["error"], "still unknown")
        x.ask("human")
        second = x.send("kernel")
        self.assertEqual(second["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertNotEqual(second["attempt"]["id"], u["attempt"]["id"])
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OPEN_UNCERTAIN.value)
        x.world.settle(u["attempt"]["id"], False)
        x.world.settle(second["attempt"]["id"], False)
        self.assertTrue(x.inspect(u["attempt"]["id"])["ok"])
        self.assertTrue(x.inspect(second["attempt"]["id"])["ok"])
        x.propose(Propose("@alice", 2500, merchant="link:shop", currency="USD"))
        x.ask("human")
        x.world.mode = "ack"
        sent = x.send("kernel")
        self.assertEqual(sent["attempt"]["outcome"], Outcome.SENT.value)
        self.assertEqual(len(x.log()), 3)

    def test_maybe_double_ask_keeps_prior_uncertain_row(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 5))
        x.propose(Propose("@alice", 100, merchant="m", currency="USD"))
        x.ask("human")
        first = x.send("kernel")
        first_id = first["attempt"]["id"]
        asked = x.ask("human")
        self.assertTrue(asked.get("maybe_double"))
        second = x.send("kernel")
        self.assertGreater(second["attempt"]["id"], first_id)
        rows = x.log()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["id"], first_id)
        self.assertEqual(rows[0]["outcome"], Outcome.UNCERTAIN.value)
        self.assertEqual(rows[1]["outcome"], Outcome.UNCERTAIN.value)

    def test_inspect_landed_comes_from_remote_not_argument(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        u = x.send("kernel")
        self.assertEqual(x.inspect(u["attempt"]["id"])["error"], "still unknown")
        x.world.settle(u["attempt"]["id"], True)
        self.assertTrue(x.inspect(u["attempt"]["id"])["ok"])
        self.assertEqual(x.uses, 1)
        x.load_state(x.dump_state())
        self.assertEqual(x.uses, 1)
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OVER_CAP.value)
        self.assertEqual(x.uses, 1)

    def test_inspect_rejects_human_landed_kwarg(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        u = x.send("kernel")
        with self.assertRaises(TypeError):
            x.inspect(u["attempt"]["id"], False)  # type: ignore[misc]

    def test_unauthorized_rail_leaves_uncertain(self):
        # LinkWorld recording is authorized: Allow → Uncertain until retrieve.
        d = Path(tempfile.mkdtemp())
        x = Kernel(d / "tape.jsonl", LinkWorld())
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        link_out = x.send("kernel")
        self.assertEqual(link_out["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        # X Money stays unauthorized: inspect must not close Uncertain as NotSent.
        y = Kernel(d / "tape2.jsonl", StubWorld("drop"))
        y.set_grant(Grant("@alice", 2500, 1))
        y.propose(Propose("@alice", 2500))
        y.ask("human")
        u = y.send("kernel")
        y.world = XMoneyWorld()
        out = y.inspect(u["attempt"]["id"])
        self.assertEqual(out["error"], "rail_unauthorized")
        self.assertEqual(y.log()[0]["outcome"], Outcome.UNCERTAIN.value)
        # Direct apply on X Money still raises (no invented API).
        with self.assertRaises(NotImplementedError):
            XMoneyWorld().apply("@alice", 2500, 1)

    def test_empty_recipient_and_nonpositive_cents_refuse(self):
        x = k()
        self.assertEqual(
            x.set_grant(Grant("", 2500, 1))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertEqual(
            x.set_grant(Grant("@alice", 0, 1))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertEqual(
            x.set_grant(Grant("@alice", -5, 1))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertIsNone(x.grant)
        self.assertTrue(x.set_grant(Grant("@alice", 2500, 1))["ok"])
        self.assertEqual(
            x.propose(Propose("", 2500))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertEqual(
            x.propose(Propose("  ", 2500))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertEqual(
            x.propose(Propose("@alice", 0))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertEqual(
            x.propose(Propose("@alice", -100))["refuse"], Refuse.BAD_PROPOSE.value
        )
        self.assertIsNone(x.proposal)

    def test_different_merchant_or_currency_is_not_the_same_pay(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 5))
        x.propose(Propose("@alice", 2500, merchant="shop-a", currency="USD"))
        x.ask("human")
        first = x.send("kernel")
        self.assertEqual(first["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        x.propose(Propose("@alice", 2500, merchant="shop-b", currency="USD"))
        x.ask("human")
        second = x.send("kernel")
        self.assertEqual(second["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        x.propose(Propose("@alice", 2500, merchant="shop-a", currency="EUR"))
        x.ask("human")
        third = x.send("kernel")
        self.assertEqual(third["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        x.propose(Propose("@alice", 2500, merchant="shop-a", currency="USD"))
        x.ask("human")
        fourth = x.send("kernel")
        self.assertEqual(fourth["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertEqual(len(x.log()), 4)

    def test_reload_keeps_uses_without_set_grant(self):
        d = Path(tempfile.mkdtemp())
        tape = d / "tape.jsonl"
        x = Kernel(tape, StubWorld("ack"))
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        self.assertEqual(x.send("kernel")["attempt"]["outcome"], Outcome.SENT.value)
        snap = x.dump_state()
        y = Kernel(tape, StubWorld("ack"))
        y.load_state(snap)
        self.assertEqual(y.uses, 1)
        self.assertEqual(y.grant.to, "@alice")
        y.propose(Propose("@alice", 2500))
        y.ask("human")
        self.assertEqual(y.send("kernel")["refuse"], Refuse.OVER_CAP.value)

    def test_reload_counts_inspected_landed_and_new_grant_resets(self):
        d = Path(tempfile.mkdtemp())
        tape = d / "tape.jsonl"
        x = Kernel(tape, StubWorld("drop"))
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        u = x.send("kernel")
        x.world.settle(u["attempt"]["id"], True)
        self.assertTrue(x.inspect(u["attempt"]["id"])["ok"])
        self.assertEqual(x.uses, 1)
        snap = x.dump_state()
        y = Kernel(tape, StubWorld("ack"))
        y.load_state(snap)
        self.assertEqual(y.uses, 1)
        y.propose(Propose("@alice", 2500))
        y.ask("human")
        self.assertEqual(y.send("kernel")["refuse"], Refuse.OVER_CAP.value)
        y.set_grant(Grant("@alice", 2500, 1))
        self.assertEqual(y.uses, 0)


if __name__ == "__main__":
    unittest.main()
