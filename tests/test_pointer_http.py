"""M6 hardening — HTTP LedgerPointer export (human only; aioZ cites, no import)."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import warnings
from http.server import ThreadingHTTPServer
from pathlib import Path

from payz.aioz_adapter import AiozPayAdapter, POINTER_FIELDS, ledger_pointer_from_attempt
from payz.console import Console, make_handler
from payz.kernel import Kernel, Outcome
from payz.world_link import LinkWorld


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
REQUIRED_KEYS = {
    "attempt_id",
    "outcome",
    "source",
    "being_id",
    "machine_id",
    "to",
    "cents",
    "note",
}
# Must match aioZ userspace/payz_cite.POINTER_FIELDS order exactly.
# Single-sourced from payz.aioz_adapter.POINTER_FIELDS (imported above).
assert POINTER_FIELDS == (
    "attempt_id",
    "outcome",
    "source",
    "being_id",
    "machine_id",
    "to",
    "cents",
    "note",
)


def start_server(kernel, human="H", agent="A"):
    console = Console(kernel, human, agent)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, f"http://127.0.0.1:{port}", console


class PointerHttpTests(unittest.TestCase):
    def tearDown(self):
        httpd = getattr(self, "_httpd", None)
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
            self._httpd = None

    def _box(self):
        d = Path(tempfile.mkdtemp())
        w = LinkWorld(live=False, map_path=d / "map.json")
        k = Kernel(d / "tape.jsonl", w)
        httpd, base, console = start_server(k)
        self._httpd = httpd
        self._world = w
        self._console = console
        ad = AiozPayAdapter(base, agent_token="A", human_token="H")
        return k, w, console, ad

    def _closed_sent(self):
        k, w, c, ad = self._box()
        ad.grant("starlink.com", 8000, uses=1)
        ad.bind_pocket("andy", "studio-1", 8000)
        ad.propose("starlink.com", 8000, merchant="starlink.com")
        allow = ad.allow()
        aid = allow["send"]["attempt"]["id"]
        w.set_status(aid, "succeeded")
        closed = ad.inspect(aid)
        self.assertTrue(closed["ok"])
        return k, w, c, ad, aid

    def test_get_pointer_human_after_inspect(self):
        _, _, c, ad, aid = self._closed_sent()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertTrue(out["ok"])
        ptr = out["pointer"]
        self.assertEqual(set(ptr), REQUIRED_KEYS)
        self.assertEqual(ptr["attempt_id"], aid)
        self.assertEqual(ptr["outcome"], "Sent")
        self.assertEqual(ptr["source"], "payZ")
        self.assertEqual(ptr["being_id"], "andy")
        self.assertEqual(ptr["machine_id"], "studio-1")
        self.assertEqual(ptr["to"], "starlink.com")
        self.assertEqual(ptr["cents"], 8000)

        via = ad.pointer(aid)
        self.assertEqual(via["_http"], 200)
        self.assertEqual(via["pointer"]["outcome"], "Sent")

    def test_post_pointer_human(self):
        _, _, c, _, aid = self._closed_sent()
        code, out = c.handle("POST", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Sent")

    def test_agent_pointer_403(self):
        _, _, c, ad, aid = self._closed_sent()
        code, out = c.handle("GET", "/v1/pointer", "agent", {"id": aid})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")
        code, out = c.handle("POST", "/v1/pointer", "agent", {"id": aid})
        self.assertEqual(code, 403)
        # HTTP path with agent token + agent seat
        via = ad._request("GET", f"/v1/pointer?id={aid}", "agent", "A", None)
        self.assertEqual(via[0], 403)

    def test_uncertain_pointer_export(self):
        _, _, c, ad = self._box()
        ad.grant("starlink.com", 500, uses=1)
        ad.propose("starlink.com", 500, merchant="starlink.com")
        allow = ad.allow()
        aid = allow["send"]["attempt"]["id"]
        self.assertEqual(allow["send"]["attempt"]["outcome"], Outcome.UNCERTAIN.value)
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Uncertain")
        self.assertEqual(out["pointer"]["source"], "payZ")

    def test_not_sent_pointer(self):
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 500, uses=1)
        ad.propose("starlink.com", 500, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "denied")
        ad.inspect(aid)
        code, out = c.handle("POST", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "NotSent")

    def test_missing_and_bad_id(self):
        _, _, c, _ = self._box()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": 99})
        self.assertEqual(code, 404)
        self.assertEqual(out["refuse"], "missing_attempt")
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": 0})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")
        code, out = c.handle("GET", "/v1/pointer", None, {"id": 1})
        self.assertEqual(code, 401)

    def test_golden_fixtures_match_schema(self):
        for name, outcome in (
            ("ledger_pointer.sent.json", "Sent"),
            ("ledger_pointer.not_sent.json", "NotSent"),
            ("ledger_pointer.uncertain.json", "Uncertain"),
        ):
            raw = json.loads((FIXTURES / name).read_text())
            self.assertEqual(set(raw), REQUIRED_KEYS)
            self.assertEqual(raw["outcome"], outcome)
            self.assertEqual(raw["source"], "payZ")
            # round-trip through constructor
            ptr = ledger_pointer_from_attempt(
                {
                    "id": raw["attempt_id"],
                    "outcome": raw["outcome"],
                    "being_id": raw["being_id"],
                    "machine_id": raw["machine_id"],
                    "to": raw["to"],
                    "cents": raw["cents"],
                    "note": raw["note"],
                }
            )
            self.assertEqual(ptr.to_dict(), raw)

    def test_agent_allow_403_no_resource_warning(self):
        _, _, _, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            code, out = ad._request("POST", "/v1/allow", "agent", "A", {})
            self.assertEqual(code, 403)
            self.assertEqual(out.get("refuse"), "human_only")
            res = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(res, [], msg=[str(w.message) for w in res])

    def test_freeze_then_propose_blocks_allow(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 8000)
        ad.grant("starlink.com", 8000, uses=1)
        ad.propose("starlink.com", 8000, merchant="starlink.com")
        freeze = ad.freeze_pocket()
        self.assertTrue(freeze["ok"])
        code, out = c.handle("POST", "/v1/allow", "human", {})
        self.assertEqual(code, 200)
        self.assertFalse(out.get("ok"))
        # Uncertain not created; pointer missing
        code, pout = c.handle("GET", "/v1/pointer", "human", {"id": 1})
        self.assertEqual(code, 404)


    def test_docs_example_matches_sent_fixture(self):
        doc = (Path(__file__).resolve().parents[1] / "docs" / "AIOZ_ADAPTER.md").read_text()
        # extract first fenced json block under Ledger pointer
        start = doc.index("```json")
        end = doc.index("```", start + 7)
        example = json.loads(doc[start + 7 : end].strip())
        fixture = json.loads((FIXTURES / "ledger_pointer.sent.json").read_text())
        self.assertEqual(example, fixture)

    def test_cli_pointer_exports(self):
        import os
        import subprocess
        import sys

        home = Path(tempfile.mkdtemp())
        env = {**os.environ, "HOME": str(home)}
        # grant+propose+allow on stub ack world via module CLI
        def run(*extra):
            return subprocess.run(
                [sys.executable, "-m", "payz", "--world", "ack", *extra],
                cwd=str(Path(__file__).resolve().parents[1]),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(run("grant", "--to", "@alice", "--cents", "100", "--uses", "1").returncode, 0)
        self.assertEqual(run("propose", "--to", "@alice", "--cents", "100").returncode, 0)
        allow = run("allow")
        self.assertEqual(allow.returncode, 0)
        allow_out = json.loads(allow.stdout)
        aid = allow_out["send"]["attempt"]["id"]
        ptr = run("pointer", "--id", str(aid))
        self.assertEqual(ptr.returncode, 0, ptr.stderr)
        body = json.loads(ptr.stdout)
        self.assertTrue(body["ok"])
        self.assertEqual(body["pointer"]["outcome"], "Sent")
        self.assertEqual(body["pointer"]["source"], "payZ")
        self.assertEqual(body["pointer"]["attempt_id"], aid)
        self.assertEqual(list(body.keys()), ["ok", "pointer"])
        self.assertEqual(list(body["pointer"].keys()), list(POINTER_FIELDS))
        missing = run("pointer", "--id", "99")
        self.assertEqual(json.loads(missing.stdout)["refuse"], "missing_attempt")


    def test_get_query_string_via_http(self):
        """Raw urllib GET /v1/pointer?id= parses query (not only Console.handle body)."""
        _, w, _, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        # Uncertain still exportable
        out = ad.pointer(aid)
        self.assertEqual(out["_http"], 200)
        self.assertEqual(out["pointer"]["outcome"], "Uncertain")
        w.set_status(aid, "succeeded")
        ad.inspect(aid)
        out2 = ad.pointer(aid)
        self.assertEqual(out2["pointer"]["outcome"], "Sent")

    def test_bad_id_string_via_handle(self):
        _, _, c, _ = self._box()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": "nope"})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")

    def test_inspect_closed_then_pointer_stable(self):
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "canceled")
        closed = ad.inspect(aid)
        self.assertEqual(closed["attempt"]["outcome"], Outcome.NOT_SENT.value)
        # second inspect refuses (not Uncertain); pointer still exports NotSent
        again = ad.inspect(aid)
        self.assertFalse(again.get("ok"))
        code, out = c.handle("POST", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "NotSent")


    def test_seat_token_mismatch_no_pointer(self):
        _, _, c, ad, aid = self._closed_sent()
        code, out = c.handle("GET", "/v1/pointer", None, {"id": aid})
        self.assertEqual(code, 401)
        self.assertEqual(c.seat("A", "model"), "agent")
        code, out = c.handle("POST", "/v1/pointer", "agent", {"id": aid})
        self.assertEqual(code, 403)

    def test_fixture_key_order_matches_adapter_doc(self):
        order = [
            "attempt_id",
            "outcome",
            "source",
            "being_id",
            "machine_id",
            "to",
            "cents",
            "note",
        ]
        for name in (
            "ledger_pointer.sent.json",
            "ledger_pointer.not_sent.json",
            "ledger_pointer.uncertain.json",
        ):
            text = (FIXTURES / name).read_text()
            self.assertTrue(text.endswith("\n"))
            # preserve insertion order from file
            raw = json.loads(text)
            self.assertEqual(list(raw.keys()), order)


    def test_aioz_payz_cite_schema_contract(self):
        """Field/type contract vs aioZ fixtures/payz_cite when sibling tree is present."""
        import os

        _env_aioz = os.environ.get("AIOZ_REPO_DIR", "").strip()
        candidates = [
            *([Path(_env_aioz) / "fixtures" / "payz_cite"] if _env_aioz else []),
            Path(__file__).resolve().parents[2] / "aioZ-wt" / "payz-ledger-cite-v0" / "fixtures" / "payz_cite",
            Path.home() / "aioZ-wt" / "payz-ledger-cite-v0" / "fixtures" / "payz_cite",
        ]
        aioz = next((p for p in candidates if p.is_dir()), None)
        if aioz is None:
            self.skipTest("aioZ payz_cite fixtures not on this machine")

        def keys_types(doc: dict) -> dict:
            return {k: type(v).__name__ for k, v in doc.items()}

        # All three pointer goldens match aioZ payz_cite exactly (tip d2beee35+)
        pairs = [
            ("ledger_pointer.sent.json", "pointer.sent.json"),
            ("ledger_pointer.not_sent.json", "pointer.notsent.json"),
            ("ledger_pointer.uncertain.json", "pointer.uncertain.json"),
        ]
        for ours, theirs in pairs:
            a = json.loads((FIXTURES / ours).read_text())
            b = json.loads((aioz / theirs).read_text())
            self.assertEqual(a, b, msg=f"value drift {ours} vs {theirs}")
            self.assertEqual(list(a.keys()), list(POINTER_FIELDS))
            self.assertEqual(keys_types(a), keys_types(b), msg=f"type drift {ours} vs {theirs}")
            self.assertEqual(a["source"], "payZ")
            self.assertIsInstance(a["attempt_id"], int)
            self.assertIsInstance(a["cents"], int)
            self.assertIsInstance(a["outcome"], str)
            self.assertIsInstance(a["note"], str)

        # HTTP wrapper shapes aioZ expects from /v1/pointer
        ok = json.loads((FIXTURES / "response.ok_sent.json").read_text())
        aio_ok = json.loads((aioz / "response.ok_sent.json").read_text())
        self.assertEqual(ok, aio_ok)
        bad = json.loads((FIXTURES / "response.not_ok.json").read_text())
        aio_bad = json.loads((aioz / "response.not_ok.json").read_text())
        self.assertEqual(bad, aio_bad)


    def test_pointer_fields_match_aioz_tuple(self):
        self.assertEqual(set(POINTER_FIELDS), REQUIRED_KEYS)
        # Live export uses these keys (asdict order may differ; set equality is law)
        _, _, c, ad, aid = self._closed_sent()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(set(out["pointer"]), set(POINTER_FIELDS))
        # Envelope shape for aioZ cite_from_response / pointer_from_response
        self.assertIs(out["ok"], True)
        self.assertIn("pointer", out)
        self.assertNotIn("refuse", out)

    def test_aioz_validate_pointer_accepts_our_goldens(self):
        """If sibling aioZ payz_cite is importable, validate our fixtures there."""
        import importlib.util
        import sys

        import os

        _env_aioz = os.environ.get("AIOZ_REPO_DIR", "").strip()
        _base = Path(_env_aioz) if _env_aioz else (Path.home() / "aioZ-wt" / "payz-ledger-cite-v0")
        init = _base / "userspace" / "payz_cite" / "__init__.py"
        if not init.is_file():
            self.skipTest("aioZ payz_cite not present")
        userspace = init.parent.parent
        if str(userspace) not in sys.path:
            sys.path.insert(0, str(userspace))
        mod = importlib.import_module("payz_cite")
        self.assertEqual(tuple(mod.POINTER_FIELDS), POINTER_FIELDS)
        for name in (
            "ledger_pointer.sent.json",
            "ledger_pointer.not_sent.json",
            "ledger_pointer.uncertain.json",
        ):
            raw = json.loads((FIXTURES / name).read_text())
            cleaned = mod.validate_pointer(raw)
            self.assertEqual(cleaned["outcome"], raw["outcome"])
            self.assertEqual(cleaned["source"], "payZ")
        # envelope path
        env = json.loads((FIXTURES / "response.ok_sent.json").read_text())
        ptr = mod.pointer_from_response(env)
        self.assertEqual(ptr["attempt_id"], 1)
        with self.assertRaises(mod.BadPointer):
            mod.pointer_from_response(
                json.loads((FIXTURES / "response.not_ok.json").read_text())
            )


    def test_to_dict_key_order(self):
        from payz.aioz_adapter import LedgerPointer

        ptr = LedgerPointer(
            attempt_id=1,
            outcome="Sent",
            being_id="andy",
            machine_id="studio-1",
            to="starlink.com",
            cents=8000,
            note="remote landed",
        )
        self.assertEqual(list(ptr.to_dict().keys()), list(POINTER_FIELDS))


    def test_to_json_preserves_field_order(self):
        from payz.aioz_adapter import LedgerPointer

        ptr = LedgerPointer(attempt_id=1, outcome="Sent", to="x", cents=1)
        raw = json.loads(ptr.to_json())
        self.assertEqual(list(raw.keys()), list(POINTER_FIELDS))

    def test_bad_fixtures_refused_by_aioz_validate(self):
        import importlib
        import sys

        import os

        _env_aioz = os.environ.get("AIOZ_REPO_DIR", "").strip()
        _base = Path(_env_aioz) if _env_aioz else (Path.home() / "aioZ-wt" / "payz-ledger-cite-v0")
        init = _base / "userspace" / "payz_cite" / "__init__.py"
        if not init.is_file():
            self.skipTest("aioZ payz_cite not present")
        userspace = str(init.parent.parent)
        if userspace not in sys.path:
            sys.path.insert(0, userspace)
        mod = importlib.import_module("payz_cite")
        for name in ("pointer.bad_cents.json", "pointer.bad_empty_outcome.json"):
            raw = json.loads((FIXTURES / "bad" / name).read_text())
            with self.assertRaises(mod.BadPointer):
                mod.validate_pointer(raw)


    def test_response_ok_sent_key_order(self):
        env = json.loads((FIXTURES / "response.ok_sent.json").read_text())
        self.assertEqual(list(env["pointer"].keys()), list(POINTER_FIELDS))
        self.assertEqual(list(env.keys()), ["ok", "pointer"])


    def test_cite_from_response_roundtrip(self):
        """aioZ cite_from_response accepts payZ response.ok_sent envelope."""
        import importlib
        import sys
        import tempfile

        import os

        _env_aioz = os.environ.get("AIOZ_REPO_DIR", "").strip()
        _base = Path(_env_aioz) if _env_aioz else (Path.home() / "aioZ-wt" / "payz-ledger-cite-v0")
        init = _base / "userspace" / "payz_cite" / "__init__.py"
        if not init.is_file():
            self.skipTest("aioZ payz_cite not present")
        userspace = str(init.parent.parent)
        if userspace not in sys.path:
            sys.path.insert(0, userspace)
        mod = importlib.import_module("payz_cite")
        env = json.loads((FIXTURES / "response.ok_sent.json").read_text())
        with tempfile.TemporaryDirectory() as td:
            ledger = Path(td) / "ledger.jsonl"
            row = mod.cite_from_response(str(ledger), env)
            self.assertEqual(row["act"], "payz_cite")
            self.assertEqual(row["attempt_id"], 1)
            self.assertEqual(row["outcome"], "Sent")
            self.assertEqual(row["source"], "payZ")
            self.assertTrue(ledger.is_file())
            # refuse envelope must not append
            with self.assertRaises(mod.BadPointer):
                mod.cite_from_response(
                    str(ledger),
                    json.loads((FIXTURES / "response.not_ok.json").read_text()),
                )
            lines = ledger.read_text().strip().splitlines()
            self.assertEqual(len(lines), 1)

    def test_pointer_no_seat_401(self):
        _, _, c, _, aid = self._closed_sent()
        code, out = c.handle("GET", "/v1/pointer", None, {"id": aid})
        self.assertEqual(code, 401)
        self.assertEqual(out["refuse"], "no_seat")
        self.assertIs(out["ok"], False)


    def test_pointer_post_body_id(self):
        _, _, c, _, aid = self._closed_sent()
        code, out = c.handle("POST", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertIs(out["ok"], True)
        self.assertEqual(list(out["pointer"].keys()), list(POINTER_FIELDS))
        self.assertEqual(out["pointer"]["outcome"], "Sent")

    def test_pointer_human_token_agent_seat_403(self):
        """Declared agent seat with human token → no_seat (seat() mismatch)."""
        _, _, c, ad, aid = self._closed_sent()
        # seat() requires token+declared pair; human token + agent declared → None
        self.assertIsNone(c.seat(c.human_token, "agent"))
        self.assertIsNone(c.seat(c.agent_token, "human"))
        code, out = c.handle("GET", "/v1/pointer", None, {"id": aid})
        self.assertEqual(code, 401)
        self.assertEqual(out["refuse"], "no_seat")
        # Explicit agent seat still 403 even with closed attempt
        code, out = c.handle("GET", "/v1/pointer", "agent", {"id": aid})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")


    def test_check_aioz_contract_script(self):
        import subprocess, sys
        script = Path(__file__).resolve().parents[1] / "scripts" / "check_aioz_contract.py"
        r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, msg=r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data.get("ok") or data.get("skipped"))


    def test_response_not_ok_shape(self):
        env = json.loads((FIXTURES / "response.not_ok.json").read_text())
        self.assertEqual(list(env.keys()), ["ok", "refuse"])
        self.assertIs(env["ok"], False)
        self.assertIsInstance(env["refuse"], str)
        self.assertTrue(env["refuse"])

    def test_live_pointer_matches_sent_golden_keys(self):
        _, _, c, _, aid = self._closed_sent()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        golden = json.loads((FIXTURES / "ledger_pointer.sent.json").read_text())
        self.assertEqual(set(out["pointer"].keys()), set(golden.keys()))
        self.assertEqual(list(out["pointer"].keys()), list(POINTER_FIELDS))
        self.assertEqual(out["pointer"]["source"], "payZ")
        self.assertEqual(out["pointer"]["outcome"], "Sent")


    def test_pointer_float_id_bad(self):
        _, _, c, _, _ = self._closed_sent()
        # int("1.5") raises → bad_id
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": "1.5"})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")


    def test_pointer_empty_string_id(self):
        _, _, c, _, _ = self._closed_sent()
        code, out = c.handle("POST", "/v1/pointer", "human", {"id": ""})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")


    def test_cli_pointer_out_file(self):
        import os
        import subprocess
        import sys

        home = Path(tempfile.mkdtemp())
        env = {**os.environ, "HOME": str(home)}
        out_path = home / "envelope.json"

        def run(*extra):
            return subprocess.run(
                [sys.executable, "-m", "payz", "--world", "ack", *extra],
                cwd=str(Path(__file__).resolve().parents[1]),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(run("grant", "--to", "@alice", "--cents", "100", "--uses", "1").returncode, 0)
        self.assertEqual(run("propose", "--to", "@alice", "--cents", "100").returncode, 0)
        allow = run("allow")
        aid = json.loads(allow.stdout)["send"]["attempt"]["id"]
        ptr = run("pointer", "--id", str(aid), "--out", str(out_path))
        self.assertEqual(ptr.returncode, 0, ptr.stderr)
        self.assertTrue(out_path.is_file())
        body = json.loads(out_path.read_text())
        self.assertEqual(list(body.keys()), ["ok", "pointer"])
        self.assertEqual(body["pointer"]["outcome"], "Sent")
        self.assertEqual(list(body["pointer"].keys()), list(POINTER_FIELDS))


if __name__ == "__main__":
    unittest.main()
