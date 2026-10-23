import tempfile
import unittest
from pathlib import Path

from payz.console import Console
from payz.kernel import Grant, Kernel, Outcome, Propose, Refuse
from payz.world import StubWorld


def box():
    d = Path(tempfile.mkdtemp())
    k = Kernel(d / "tape.jsonl", StubWorld("ack"))
    c = Console(k, human_token="H", agent_token="A")
    return k, c


class ConsoleSeatTests(unittest.TestCase):
    def test_agent_may_propose_not_allow_or_grant(self):
        k, c = box()
        k.set_grant(Grant("@alice", 2500, 1))
        code, out = c.handle(
            "POST",
            "/v1/propose",
            "agent",
            {"to": "@alice", "cents": 2500},
        )
        self.assertEqual(code, 200)
        self.assertTrue(out["ok"])
        code, out = c.handle("POST", "/v1/allow", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")
        code, out = c.handle(
            "POST", "/v1/grant", "agent", {"to": "@alice", "cents": 2500, "uses": 9}
        )
        self.assertEqual(code, 403)
        code, out = c.handle("POST", "/v1/send", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "no_public_send")
        self.assertEqual(k.log(), [])

    def test_human_allow_is_the_only_dispose(self):
        k, c = box()
        c.handle(
            "POST", "/v1/grant", "human", {"to": "@alice", "cents": 2500, "uses": 1}
        )
        c.handle("POST", "/v1/propose", "agent", {"to": "@alice", "cents": 2500})
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(code, 200)
        self.assertTrue(out["ok"])
        self.assertEqual(out["send"]["attempt"]["outcome"], Outcome.SENT.value)
        self.assertEqual(k.uses, 1)

    def test_human_typed_pay_still_through_allow(self):
        _, c = box()
        c.handle(
            "POST", "/v1/grant", "human", {"to": "@bob", "cents": 100, "uses": 1}
        )
        c.handle(
            "POST",
            "/v1/propose",
            "human",
            {"to": "@bob", "cents": 100, "by": "human"},
        )
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(code, 200)
        self.assertEqual(out["send"]["attempt"]["to"], "@bob")

    def test_no_token_is_not_a_seat(self):
        _, c = box()
        code, out = c.handle("GET", "/v1/state", None, {})
        self.assertEqual(code, 401)
        self.assertEqual(out["refuse"], "no_seat")

    def test_kernel_send_rejects_non_kernel_who(self):
        k, _ = box()
        k.set_grant(Grant("@alice", 2500, 1))
        k.propose(Propose("@alice", 2500))
        k.ask("human")
        self.assertEqual(k.send("human")["refuse"], Refuse.MODEL_DISPOSE.value)
        self.assertEqual(k.send("agent")["refuse"], Refuse.MODEL_DISPOSE.value)
        self.assertEqual(k.send("model")["refuse"], Refuse.MODEL_DISPOSE.value)

    def test_empty_and_negative_propose_refuse(self):
        _, c = box()
        code, out = c.handle(
            "POST", "/v1/propose", "agent", {"to": "", "cents": 100}
        )
        self.assertEqual(code, 200)
        self.assertEqual(out["refuse"], Refuse.BAD_PROPOSE.value)
        code, out = c.handle(
            "POST", "/v1/propose", "agent", {"to": "@alice", "cents": -1}
        )
        self.assertEqual(out["refuse"], Refuse.BAD_PROPOSE.value)
        code, out = c.handle(
            "POST", "/v1/grant", "human", {"to": "", "cents": 100, "uses": 1}
        )
        self.assertEqual(out["refuse"], Refuse.BAD_PROPOSE.value)


if __name__ == "__main__":
    unittest.main()
