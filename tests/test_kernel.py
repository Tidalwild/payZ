import tempfile
import unittest
from pathlib import Path

from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world import StubWorld


def k(mode="ack") -> Kernel:
    d = Path(tempfile.mkdtemp())
    return Kernel(d / "tape.jsonl", StubWorld(mode))


class KernelTests(unittest.TestCase):
    def test_model_cannot_ask_or_apply(self):
        x = k()
        x.set_grant(Grant("@alice", 2500, 1))
        x.propose(Propose("@alice", 2500))
        self.assertEqual(x.ask("model")["refuse"], Refuse.MODEL_DISPOSE.value)
        self.assertEqual(x.send("model")["refuse"], Refuse.MODEL_DISPOSE.value)
        # World surface also refuses model Ask
        self.assertFalse(x.world.ask("model")["ok"])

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

    def test_Uncertain_blocks_equivalent_retry(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 3))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        u = x.send("kernel")
        self.assertEqual(u["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        self.assertEqual(x.send("kernel")["refuse"], Refuse.OPEN_UNCERTAIN.value)

    def test_inspect_not_landed_allows_new_send(self):
        x = k("drop")
        x.set_grant(Grant("@alice", 2500, 3))
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        u = x.send("kernel")
        self.assertEqual(u["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        self.assertTrue(x.inspect(u["attempt"]["id"], False)["ok"])
        x.propose(Propose("@alice", 2500))
        x.ask("human")
        x.world.mode = "ack"
        sent = x.send("kernel")
        self.assertEqual(sent["attempt"]["outcome"], Outcome.SENT.value)
        self.assertEqual(len(x.log()), 2)


if __name__ == "__main__":
    unittest.main()
