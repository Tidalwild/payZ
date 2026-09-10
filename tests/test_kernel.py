import tempfile
import unittest
from pathlib import Path

from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world import StubWorld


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

    def test_uncertain_blocks_retry_until_inspect_not_landed(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 3))
        x.propose(Propose("@alice", 2500, merchant="link:shop", currency="USD"))
        x.ask("human")
        u = x.send("kernel")
        self.assertEqual(u["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        x.propose(Propose("@alice", 2500, merchant="link:shop", currency="USD"))
        x.ask("human")
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OPEN_UNCERTAIN.value)
        self.assertTrue(x.inspect(u["attempt"]["id"], False)["ok"])
        x.propose(Propose("@alice", 2500, merchant="link:shop", currency="USD"))
        x.ask("human")
        x.world.mode = "ack"
        sent = x.send("kernel")
        self.assertEqual(sent["attempt"]["outcome"], Outcome.SENT.value)
        self.assertEqual(len(x.log()), 2)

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
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OPEN_UNCERTAIN.value)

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
        self.assertTrue(x.inspect(u["attempt"]["id"], True)["ok"])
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
