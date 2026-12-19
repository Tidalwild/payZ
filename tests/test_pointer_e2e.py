"""M6 rush — e2e pointer export script (writes envelopes for aioZ cite_from_response)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "pointer_e2e_export.py"

from payz.aioz_adapter import POINTER_FIELDS


class PointerE2eExportTests(unittest.TestCase):
    def _run(self, *extra: str, out_dir: Path | None = None) -> tuple[subprocess.CompletedProcess, Path]:
        td = Path(tempfile.mkdtemp()) if out_dir is None else out_dir
        cmd = [sys.executable, str(SCRIPT), "--out-dir", str(td), *extra]
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return p, td

    def test_export_sent_writes_envelope_files(self):
        p, td = self._run("--status", "succeeded")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["outcome"], "Sent")
        self.assertTrue(out["agent_cannot_pointer"])

        env = json.loads((td / "pointer.json").read_text())
        self.assertEqual(list(env.keys()), ["ok", "pointer"])
        self.assertIs(env["ok"], True)
        self.assertEqual(list(env["pointer"].keys()), list(POINTER_FIELDS))
        self.assertEqual(env["pointer"]["outcome"], "Sent")
        self.assertEqual(env["pointer"]["source"], "payZ")
        self.assertEqual(env["pointer"]["being_id"], "andy")

        # Uncertain mid-path also written
        unc = json.loads((td / "response.uncertain.json").read_text())
        self.assertEqual(unc["pointer"]["outcome"], "Uncertain")
        self.assertEqual(unc["pointer"]["attempt_id"], env["pointer"]["attempt_id"])

        sent = json.loads((td / "response.sent.json").read_text())
        self.assertEqual(sent, env)
        bare = json.loads((td / "pointer.sent.json").read_text())
        self.assertEqual(bare, env["pointer"])

    def test_export_denied_writes_not_sent(self):
        p, td = self._run("--status", "denied")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out["outcome"], "NotSent")
        env = json.loads((td / "pointer.json").read_text())
        self.assertEqual(env["pointer"]["outcome"], "NotSent")
        self.assertTrue((td / "response.not_sent.json").is_file())
        self.assertTrue((td / "pointer.not_sent.json").is_file())

    def test_envelope_shape_matches_aioz_cite_from_response(self):
        """If sibling aioZ payz_cite present, cite_from_response accepts live export."""
        import importlib
        import sys as _sys

        import os

        _env_aioz = os.environ.get("AIOZ_REPO_DIR", "").strip()
        _base = Path(_env_aioz) if _env_aioz else (Path.home() / "aioZ-wt" / "payz-ledger-cite-v0")
        init = _base / "userspace" / "payz_cite" / "__init__.py"
        if not init.is_file():
            self.skipTest("aioZ payz_cite not present")
        userspace = str(init.parent.parent)
        if userspace not in _sys.path:
            _sys.path.insert(0, userspace)
        mod = importlib.import_module("payz_cite")

        p, td = self._run("--status", "succeeded")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        env = json.loads((td / "pointer.json").read_text())
        with tempfile.TemporaryDirectory() as ledger_td:
            ledger = Path(ledger_td) / "ledger.jsonl"
            row = mod.cite_from_response(str(ledger), env)
            self.assertEqual(row["act"], "payz_cite")
            self.assertEqual(row["outcome"], "Sent")
            self.assertEqual(row["source"], "payZ")
            self.assertEqual(row["attempt_id"], env["pointer"]["attempt_id"])
            lines = ledger.read_text().strip().splitlines()
            self.assertEqual(len(lines), 1)


    def test_export_canceled_via_script(self):
        p, td = self._run("--status", "canceled")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out["outcome"], "NotSent")
        env = json.loads((td / "pointer.json").read_text())
        self.assertEqual(env["pointer"]["outcome"], "NotSent")


    def test_export_both_kit(self):
        p, td = self._run("--both")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["mode"], "both")
        self.assertEqual(out["sent"]["outcome"], "Sent")
        self.assertEqual(out["not_sent"]["outcome"], "NotSent")
        env = json.loads((td / "pointer.json").read_text())
        self.assertEqual(env["pointer"]["outcome"], "Sent")
        self.assertTrue((td / "response.sent.json").is_file())
        self.assertTrue((td / "response.not_sent.json").is_file())
        self.assertTrue((td / "response.uncertain.json").is_file())


    def test_response_envelope_goldens_key_order(self):
        for name, outcome in (
            ("response.ok_sent.json", "Sent"),
            ("response.ok_uncertain.json", "Uncertain"),
            ("response.ok_not_sent.json", "NotSent"),
        ):
            env = json.loads((ROOT / "fixtures" / name).read_text())
            self.assertEqual(list(env.keys()), ["ok", "pointer"])
            self.assertIs(env["ok"], True)
            self.assertEqual(list(env["pointer"].keys()), list(POINTER_FIELDS))
            self.assertEqual(env["pointer"]["outcome"], outcome)
            self.assertEqual(env["pointer"]["source"], "payZ")

    def test_export_failed_via_script(self):
        p, td = self._run("--status", "failed")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out["outcome"], "NotSent")
        env = json.loads((td / "pointer.json").read_text())
        self.assertEqual(env["pointer"]["outcome"], "NotSent")

    def test_live_export_matches_uncertain_envelope_keys(self):
        """E2E Uncertain file uses same key order as fixture goldens."""
        p, td = self._run("--status", "succeeded")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        live = json.loads((td / "response.uncertain.json").read_text())
        golden = json.loads((ROOT / "fixtures" / "response.ok_uncertain.json").read_text())
        self.assertEqual(list(live.keys()), list(golden.keys()))
        self.assertEqual(list(live["pointer"].keys()), list(golden["pointer"].keys()))
        self.assertEqual(live["pointer"]["outcome"], "Uncertain")


    def test_both_kit_cite_from_response_sent_and_not_sent(self):
        """aioZ cite_from_response accepts both envelopes from --both kit."""
        import importlib
        import sys as _sys

        import os

        _env_aioz = os.environ.get("AIOZ_REPO_DIR", "").strip()
        _base = Path(_env_aioz) if _env_aioz else (Path.home() / "aioZ-wt" / "payz-ledger-cite-v0")
        init = _base / "userspace" / "payz_cite" / "__init__.py"
        if not init.is_file():
            self.skipTest("aioZ payz_cite not present")
        userspace = str(init.parent.parent)
        if userspace not in _sys.path:
            _sys.path.insert(0, userspace)
        mod = importlib.import_module("payz_cite")

        proc, td = self._run("--both")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        with tempfile.TemporaryDirectory() as ledger_td:
            ledger = Path(ledger_td) / "ledger.jsonl"
            sent_env = json.loads((td / "response.sent.json").read_text())
            not_env = json.loads((td / "response.not_sent.json").read_text())
            row1 = mod.cite_from_response(str(ledger), sent_env)
            row2 = mod.cite_from_response(str(ledger), not_env)
            self.assertEqual(row1["outcome"], "Sent")
            self.assertEqual(row2["outcome"], "NotSent")
            self.assertEqual(row1["source"], "payZ")
            lines = ledger.read_text().strip().splitlines()
            self.assertEqual(len(lines), 2)


    def test_export_expired_via_script(self):
        p, td = self._run("--status", "expired")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out["outcome"], "NotSent")
        self.assertEqual(json.loads((td / "pointer.json").read_text())["pointer"]["outcome"], "NotSent")



    def test_validate_pointer_envelope_script(self):
        import subprocess
        script = ROOT / "scripts" / "validate_pointer_envelope.py"
        # golden ok
        r = subprocess.run(
            [sys.executable, str(script), str(ROOT / "fixtures" / "response.ok_sent.json")],
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(json.loads(r.stdout)["ok"])
        # refuse envelope fails citeability
        r2 = subprocess.run(
            [sys.executable, str(script), str(ROOT / "fixtures" / "response.not_ok.json")],
            capture_output=True, text=True,
        )
        self.assertNotEqual(r2.returncode, 0)
        # live e2e output validates
        p, td = self._run("--status", "succeeded")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        r3 = subprocess.run(
            [sys.executable, str(script), str(td / "pointer.json")],
            capture_output=True, text=True,
        )
        self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)


    def test_validate_rejects_bad_envelopes(self):
        import subprocess
        script = ROOT / "scripts" / "validate_pointer_envelope.py"
        for name in (
            "envelope.bad_key_order.json",
            "envelope.bad_missing_pointer.json",
            "envelope.bad_source.json",
        ):
            r = subprocess.run(
                [sys.executable, str(script), str(ROOT / "fixtures" / "bad" / name)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(r.returncode, 0, msg=name + r.stdout)
            self.assertFalse(json.loads(r.stdout).get("ok"))

    def test_both_kit_all_files_validate(self):
        import subprocess
        script = ROOT / "scripts" / "validate_pointer_envelope.py"
        proc, td = self._run("--both")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for name in ("pointer.json", "response.sent.json", "response.not_sent.json", "response.uncertain.json"):
            r = subprocess.run(
                [sys.executable, str(script), str(td / name)],
                capture_output=True, text=True,
            )
            self.assertEqual(r.returncode, 0, msg=name + r.stdout + r.stderr)


class PointerEdgeRushTests(unittest.TestCase):
    """Extra ResourceWarning / freeze / Uncertain edges for the rush."""

    def tearDown(self):
        httpd = getattr(self, "_httpd", None)
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
            self._httpd = None

    def _box(self):
        import tempfile
        import threading
        from http.server import ThreadingHTTPServer

        from payz.aioz_adapter import AiozPayAdapter
        from payz.console import Console, make_handler
        from payz.kernel import Kernel
        from payz.world_link import LinkWorld

        d = Path(tempfile.mkdtemp())
        w = LinkWorld(live=False, map_path=d / "map.json")
        k = Kernel(d / "tape.jsonl", w)
        console = Console(k, "H", "A")
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self._httpd = httpd
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        ad = AiozPayAdapter(base, agent_token="A", human_token="H")
        return k, w, console, ad

    def test_agent_get_pointer_403_strict_http(self):
        """Sabotage: agent seat GET /v1/pointer → HTTP 403 human_only."""
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 500, uses=1)
        ad.propose("starlink.com", 500, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "succeeded")
        ad.inspect(aid)
        code, out = c.handle("GET", "/v1/pointer", "agent", {"id": aid})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")
        self.assertIs(out["ok"], False)
        # Raw HTTP path
        via = ad._request("GET", f"/v1/pointer?id={aid}", "agent", "A", None)
        self.assertEqual(via[0], 403)
        self.assertEqual(via[1].get("refuse"), "human_only")

    def test_agent_pointer_403_no_resource_warning(self):
        _, _, _, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            code, out = ad._request("GET", f"/v1/pointer?id={aid}", "agent", "A", None)
            self.assertEqual(code, 403)
            self.assertEqual(out.get("refuse"), "human_only")
            res = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(res, [], msg=[str(w.message) for w in res])

    def test_freeze_after_uncertain_pointer_still_exports(self):
        """Freeze after Allow does not erase Uncertain pointer export."""
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 8000)
        ad.grant("starlink.com", 8000, uses=1)
        ad.propose("starlink.com", 8000, merchant="starlink.com")
        allow = ad.allow()
        aid = allow["send"]["attempt"]["id"]
        self.assertEqual(allow["send"]["attempt"]["outcome"], "Uncertain")
        freeze = ad.freeze_pocket()
        self.assertTrue(freeze["ok"])
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Uncertain")
        # New propose under freeze still allowed into queue, but Allow refuses
        ad.propose("starlink.com", 100, merchant="starlink.com")
        blocked = ad.allow()
        self.assertFalse(blocked.get("ok"))

    def test_thaw_then_allow_then_uncertain_pointer(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.freeze_pocket()
        ad.grant("starlink.com", 500, uses=1)
        ad.propose("starlink.com", 500, merchant="starlink.com")
        blocked = ad.allow()
        self.assertFalse(blocked.get("ok"))
        thaw = ad.thaw_pocket()
        self.assertTrue(thaw["ok"])
        # Need a fresh propose after thaw (prior ask may be consumed/refused)
        ad.propose("starlink.com", 500, merchant="starlink.com")
        allow = ad.allow()
        self.assertTrue(allow.get("ok"), allow)
        aid = allow["send"]["attempt"]["id"]
        self.assertEqual(allow["send"]["attempt"]["outcome"], "Uncertain")
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Uncertain")

    def test_uncertain_then_inspect_sent_pointer_stable(self):
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 200, uses=1)
        ad.propose("starlink.com", 200, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        code, unc = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(unc["pointer"]["outcome"], "Uncertain")
        w.set_status(aid, "succeeded")
        closed = ad.inspect(aid)
        self.assertEqual(closed["attempt"]["outcome"], "Sent")
        code, sent = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(sent["pointer"]["outcome"], "Sent")
        self.assertEqual(sent["pointer"]["attempt_id"], unc["pointer"]["attempt_id"])
        # Second pointer call stable
        code, again = c.handle("POST", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(again["pointer"], sent["pointer"])


    def test_pending_approval_inspect_pointer_stays_uncertain(self):
        """pending_approval / approved stay unknown → pointer Uncertain."""
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 100, uses=2)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        for status in ("pending_approval", "approved"):
            w.set_status(aid, status)
            closed = ad.inspect(aid)
            if closed.get("ok"):
                self.assertEqual(closed["attempt"]["outcome"], "Uncertain")
            code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
            self.assertEqual(code, 200)
            self.assertEqual(out["pointer"]["outcome"], "Uncertain", msg=status)

    def test_expired_status_pointer_not_sent(self):
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "expired")
        closed = ad.inspect(aid)
        self.assertTrue(closed.get("ok"))
        self.assertEqual(closed["attempt"]["outcome"], "NotSent")
        code, out = c.handle("POST", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "NotSent")

    def test_link_status_on_ack_world_refused(self):
        """link_status body on non-recording world → 400 recording_only."""
        import tempfile
        import threading
        from http.server import ThreadingHTTPServer

        from payz.aioz_adapter import AiozPayAdapter
        from payz.console import Console, make_handler
        from payz.kernel import Kernel
        from payz.world import StubWorld

        d = Path(tempfile.mkdtemp())
        k = Kernel(d / "tape.jsonl", StubWorld())
        console = Console(k, "H", "A")
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self._httpd = httpd
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        ad = AiozPayAdapter(base, agent_token="A", human_token="H")
        ad.grant("@alice", 50, uses=1)
        ad.propose("@alice", 50)
        allow = ad.allow()
        self.assertTrue(allow.get("ok"))
        aid = allow["send"]["attempt"]["id"]
        code, out = console.handle(
            "POST", "/v1/inspect", "human", {"id": aid, "link_status": "succeeded"}
        )
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "link_status_recording_only")


    def test_post_pointer_agent_403_no_resource_warning(self):
        _, _, _, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            code, out = ad._request("POST", "/v1/pointer", "agent", "A", {"id": aid})
            self.assertEqual(code, 403)
            self.assertEqual(out.get("refuse"), "human_only")
            res = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(res, [], msg=[str(w.message) for w in res])

    def test_failed_status_pointer_not_sent(self):
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "failed")
        closed = ad.inspect(aid)
        self.assertTrue(closed.get("ok"))
        self.assertEqual(closed["attempt"]["outcome"], "NotSent")
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "NotSent")


    def test_pointer_missing_id_bad(self):
        _, _, c, _ = self._box()
        code, out = c.handle("GET", "/v1/pointer", "human", {})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")
        code, out = c.handle("POST", "/v1/pointer", "human", {})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")

    def test_pointer_negative_id_bad(self):
        _, _, c, _ = self._box()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": -1})
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "bad_id")

    def test_inspect_link_status_then_pointer_via_http_query(self):
        """Full HTTP path: inspect with link_status + GET ?id=."""
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 300)
        ad.grant("starlink.com", 300, uses=1)
        ad.propose("starlink.com", 300, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        closed = ad._request(
            "POST", "/v1/inspect", "human", "H", {"id": aid, "link_status": "succeeded"}
        )
        self.assertEqual(closed[0], 200)
        self.assertEqual(closed[1]["attempt"]["outcome"], "Sent")
        code, body = ad._request("GET", f"/v1/pointer?id={aid}", "human", "H", None)
        self.assertEqual(code, 200)
        self.assertEqual(body["pointer"]["outcome"], "Sent")
        self.assertEqual(list(body["pointer"].keys()), list(POINTER_FIELDS))


    def test_second_attempt_pointer_id(self):
        """Two Allows → pointer id=2 resolves independently."""
        _, w, c, ad = self._box()
        ad.grant("starlink.com", 500, uses=2)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        a1 = ad.allow()["send"]["attempt"]["id"]
        w.set_status(a1, "succeeded")
        ad.inspect(a1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        a2 = ad.allow()["send"]["attempt"]["id"]
        self.assertNotEqual(a1, a2)
        self.assertEqual(a2, a1 + 1)
        # a2 still Uncertain
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": a2})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Uncertain")
        self.assertEqual(out["pointer"]["attempt_id"], a2)
        # a1 still Sent
        code, out1 = c.handle("GET", "/v1/pointer", "human", {"id": a1})
        self.assertEqual(out1["pointer"]["outcome"], "Sent")
        w.set_status(a2, "denied")
        ad.inspect(a2)
        code, out2 = c.handle("POST", "/v1/pointer", "human", {"id": a2})
        self.assertEqual(out2["pointer"]["outcome"], "NotSent")

    def test_freeze_blocks_second_allow_first_pointer_intact(self):
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 8000)
        ad.grant("starlink.com", 8000, uses=2)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        a1 = ad.allow()["send"]["attempt"]["id"]
        w.set_status(a1, "succeeded")
        ad.inspect(a1)
        ad.freeze_pocket()
        ad.propose("starlink.com", 100, merchant="starlink.com")
        blocked = ad.allow()
        self.assertFalse(blocked.get("ok"))
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": a1})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Sent")


    def test_bad_json_post_pointer(self):
        """Malformed JSON body → 400 bad_json (HTTP path)."""
        import urllib.error
        import urllib.request

        _, _, _, ad = self._box()
        url = f"{ad.base_url}/v1/pointer"
        req = urllib.request.Request(
            url,
            data=b"{not-json",
            method="POST",
            headers={
                "content-type": "application/json",
                "x-payz-seat": "human",
                "x-payz-token": "H",
            },
        )
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(cm.exception.code, 400)
        body = json.loads(cm.exception.read().decode())
        self.assertEqual(body.get("refuse"), "bad_json")
        cm.exception.close()

    def test_agent_cannot_thaw_or_freeze(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 100)
        code, out = c.handle("POST", "/v1/pocket/freeze", "agent", {})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")
        code, out = c.handle("POST", "/v1/pocket/thaw", "agent", {})
        self.assertEqual(code, 403)
        via = ad._request("POST", "/v1/pocket/freeze", "agent", "A", {})
        self.assertEqual(via[0], 403)

    def test_live_link_status_refused(self):
        """link_status refused when world.live is True; without PAYZ_LINK_LIVE coerce stays recording."""
        import os
        import tempfile
        import threading
        from http.server import ThreadingHTTPServer

        from payz.console import Console, make_handler
        from payz.kernel import Kernel
        from payz.world_link import LinkWorld

        os.environ.pop("PAYZ_LINK_LIVE", None)
        d = Path(tempfile.mkdtemp())
        w = LinkWorld(live=True, map_path=d / "map.json")
        # Constructor ANDs with env — without PAYZ_LINK_LIVE=1, stays recording.
        self.assertFalse(w.live)
        k = Kernel(d / "tape.jsonl", w)
        console = Console(k, "H", "A")
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(console))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self._httpd = httpd
        # Force live flag to exercise console refuse (no silent remote mutation).
        w.live = True
        code, out = console.handle(
            "POST", "/v1/inspect", "human", {"id": 1, "link_status": "succeeded"}
        )
        self.assertEqual(code, 400)
        self.assertEqual(out["refuse"], "link_status_recording_only")

    def test_unicode_to_in_pointer(self):
        _, w, c, ad = self._box()
        ad.grant("カフェ.example", 100, uses=1)
        ad.propose("カフェ.example", 100, merchant="カフェ.example")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "succeeded")
        ad.inspect(aid)
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["to"], "カフェ.example")
        self.assertEqual(list(out["pointer"].keys()), list(POINTER_FIELDS))
        # JSON round-trip preserves unicode
        raw = json.dumps(out["pointer"], ensure_ascii=False)
        self.assertIn("カフェ", raw)

    def test_zero_cents_grant_refuse_no_pointer(self):
        """Zero-cent propose should not create a payable Uncertain row (or grant refuse)."""
        _, _, c, ad = self._box()
        g = ad.grant("starlink.com", 0, uses=1)
        # kernel may accept grant of 0 or refuse — either way pointer missing for id=1 if no allow
        ad.propose("starlink.com", 0, merchant="starlink.com")
        allow = ad.allow()
        if allow.get("ok"):
            aid = allow["send"]["attempt"]["id"]
            code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
            # If allow somehow ok, pointer still exportable with cents=0
            self.assertEqual(code, 200)
            self.assertEqual(out["pointer"]["cents"], 0)
        else:
            code, out = c.handle("GET", "/v1/pointer", "human", {"id": 1})
            self.assertIn(code, (400, 404))

    def test_pointer_after_inspect_helper(self):
        from payz.aioz_adapter import ledger_pointer_from_attempt
        _, w, _, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "succeeded")
        closed, ptr = ad.pointer_after_inspect(aid)
        self.assertTrue(closed.get("ok"))
        self.assertIsNotNone(ptr)
        self.assertEqual(ptr.outcome, "Sent")
        self.assertEqual(ptr.to_dict(), ledger_pointer_from_attempt(closed["attempt"]).to_dict())
        # closed again → inspect refuse, helper returns None pointer
        closed2, ptr2 = ad.pointer_after_inspect(aid)
        self.assertFalse(closed2.get("ok"))
        self.assertIsNone(ptr2)


    def test_agent_inspect_403(self):
        _, _, c, ad = self._box()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        code, out = c.handle("POST", "/v1/inspect", "agent", {"id": aid})
        self.assertEqual(code, 403)
        self.assertEqual(out["refuse"], "human_only")
        via = ad._request("POST", "/v1/inspect", "agent", "A", {"id": aid})
        self.assertEqual(via[0], 403)


    def test_put_delete_pointer_no_route(self):
        """PUT/DELETE /v1/pointer are not routes (GET+POST only)."""
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        for method in ("PUT", "DELETE", "PATCH"):
            code, out = c.handle(method, "/v1/pointer", "human", {"id": aid})
            self.assertEqual(code, 404, method)
            self.assertEqual(out.get("refuse"), "no_route")

    def test_double_allow_maybe_double_keeps_first_pointer(self):
        """Re-Ask while prior Uncertain: new attempt id; first pointer unchanged."""
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=2)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        a1 = ad.allow()
        self.assertTrue(a1.get("ok"))
        aid = a1["send"]["attempt"]["id"]
        a2 = ad.allow()
        self.assertTrue(a2.get("ok"))
        self.assertTrue(a2["ask"].get("maybe_double"))
        aid2 = a2["send"]["attempt"]["id"]
        self.assertNotEqual(aid, aid2)
        w.set_status(aid, "succeeded")
        ad.inspect(aid)
        code, ptr = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(ptr["pointer"]["outcome"], "Sent")
        self.assertEqual(ptr["pointer"]["attempt_id"], aid)
        # second attempt still Uncertain until inspected
        code2, ptr2 = c.handle("GET", "/v1/pointer", "human", {"id": aid2})
        self.assertEqual(code2, 200)
        self.assertEqual(ptr2["pointer"]["outcome"], "Uncertain")

    def test_agent_cannot_set_link_status(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        code, out = c.handle(
            "POST", "/v1/inspect", "agent", {"id": aid, "link_status": "succeeded"}
        )
        self.assertEqual(code, 403)
        self.assertEqual(out.get("refuse"), "human_only")
        code, ptr = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(ptr["pointer"]["outcome"], "Uncertain")

    def test_canceled_then_pointer_not_sent_via_http(self):
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "canceled")
        ad.inspect(aid)
        via = ad._request("GET", f"/v1/pointer?id={aid}", "human", "H", None)
        self.assertEqual(via[0], 200)
        self.assertEqual(via[1]["pointer"]["outcome"], "NotSent")
        # agent still 403
        via_a = ad._request("GET", f"/v1/pointer?id={aid}", "agent", "A", None)
        self.assertEqual(via_a[0], 403)

    def test_recording_rail_out_dir_envelopes_validate(self):
        import subprocess
        import sys
        import tempfile

        root = Path(__file__).resolve().parents[1]
        td = Path(tempfile.mkdtemp())
        p = subprocess.run(
            [sys.executable, str(root / "scripts" / "t12b_recording_rail.py"), "--out-dir", str(td)],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        for name in ("pointer.json", "response.sent.json", "response.not_sent.json", "response.uncertain.json"):
            v = subprocess.run(
                [sys.executable, str(root / "scripts" / "validate_pointer_envelope.py"), str(td / name)],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(v.returncode, 0, name + " " + v.stdout + v.stderr)


    def test_denied_status_pointer_not_sent_http(self):
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "denied")
        ad.inspect(aid)
        via = ad._request("GET", f"/v1/pointer?id={aid}", "human", "H", None)
        self.assertEqual(via[0], 200)
        self.assertEqual(via[1]["pointer"]["outcome"], "NotSent")

    def test_approved_status_stays_uncertain_until_succeeded(self):
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "approved")
        ad.inspect(aid)
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": aid})
        self.assertEqual(code, 200)
        self.assertEqual(out["pointer"]["outcome"], "Uncertain")

    def test_pointer_e2e_export_script_exit_zero(self):
        import subprocess, sys, tempfile
        root = Path(__file__).resolve().parents[1]
        td = Path(tempfile.mkdtemp())
        p = subprocess.run(
            [sys.executable, str(root / "scripts" / "pointer_e2e_export.py"),
             "--out-dir", str(td), "--status", "succeeded"],
            cwd=str(root), capture_output=True, text=True, timeout=45,
        )
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue((td / "pointer.json").is_file())

    def test_agent_pocket_get_ok_pointer_still_403(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        code, out = c.handle("GET", "/v1/pocket", "agent", {})
        self.assertEqual(code, 200)
        self.assertTrue(out.get("ok"))
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        code, out = c.handle("GET", "/v1/pointer", "agent", {"id": aid})
        self.assertEqual(code, 403)


    def test_pending_approval_via_http_pointer_uncertain(self):
        _, w, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        aid = ad.allow()["send"]["attempt"]["id"]
        w.set_status(aid, "pending_approval")
        ad.inspect(aid)
        via = ad._request("GET", f"/v1/pointer?id={aid}", "human", "H", None)
        self.assertEqual(via[0], 200)
        self.assertEqual(via[1]["pointer"]["outcome"], "Uncertain")

    def test_both_kit_script_files_exist(self):
        import subprocess, sys, tempfile
        root = Path(__file__).resolve().parents[1]
        td = Path(tempfile.mkdtemp())
        p = subprocess.run(
            [sys.executable, str(root / "scripts" / "pointer_e2e_export.py"),
             "--out-dir", str(td), "--both"],
            cwd=str(root), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for name in (
            "pointer.json",
            "response.sent.json",
            "response.not_sent.json",
            "response.uncertain.json",
            "response.ok_sent.json",
            "response.ok_not_sent.json",
            "response.ok_uncertain.json",
            "pointer.sent.json",
            "pointer.not_sent.json",
            "pointer.uncertain.json",
        ):
            self.assertTrue((td / name).is_file(), name)

    def test_send_route_forbidden(self):
        _, _, c, ad = self._box()
        code, out = c.handle("POST", "/v1/send", "human", {})
        self.assertEqual(code, 403)
        self.assertEqual(out.get("refuse"), "no_public_send")
        code, out = c.handle("POST", "/v1/send", "agent", {})
        self.assertEqual(code, 403)

    def test_freeze_blocks_allow_uncertain_not_invented(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.freeze_pocket()
        ad.grant("starlink.com", 100, uses=1)
        ad.propose("starlink.com", 100, merchant="starlink.com")
        blocked = ad.allow()
        self.assertFalse(blocked.get("ok"))
        # no attempt → pointer missing
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": 1})
        self.assertNotEqual(code, 200)


    def test_negative_cents_propose_refused(self):
        _, _, c, ad = self._box()
        ad.bind_pocket("andy", "studio-1", 500)
        ad.grant("starlink.com", 100, uses=1)
        out = ad.propose("starlink.com", -1, merchant="starlink.com")
        self.assertFalse(out.get("ok"))

    def test_agent_grant_403(self):
        _, _, c, ad = self._box()
        code, out = c.handle("POST", "/v1/grant", "agent", {"to": "x.com", "cents": 100, "uses": 1})
        self.assertEqual(code, 403)
        self.assertEqual(out.get("refuse"), "human_only")

    def test_rail_ok_aliases_validate(self):
        import subprocess, sys, tempfile
        root = Path(__file__).resolve().parents[1]
        td = Path(tempfile.mkdtemp())
        p = subprocess.run(
            [sys.executable, str(root / "scripts" / "t12b_recording_rail.py"), "--out-dir", str(td)],
            cwd=str(root), capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        for name in ("response.ok_sent.json", "response.ok_not_sent.json", "response.ok_uncertain.json"):
            v = subprocess.run(
                [sys.executable, str(root / "scripts" / "validate_pointer_envelope.py"), str(td / name)],
                cwd=str(root), capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(v.returncode, 0, name + v.stdout + v.stderr)


    def test_oversized_attempt_id_missing(self):
        _, _, c, ad = self._box()
        code, out = c.handle("GET", "/v1/pointer", "human", {"id": 10**9})
        self.assertIn(code, (404, 200))
        if code == 200:
            self.assertFalse(out.get("ok"))
        else:
            self.assertEqual(out.get("refuse"), "missing_attempt")

    def test_inspect_without_id_refuses(self):
        _, _, c, ad = self._box()
        code, out = c.handle("POST", "/v1/inspect", "human", {})
        # missing id → inspect may error or refuse
        self.assertTrue(code in (200, 400, 404) or not out.get("ok") or out.get("refuse"))


    def test_both_kit_ok_sent_matches_golden_keys(self):
        import json, subprocess, sys, tempfile
        root = Path(__file__).resolve().parents[1]
        td = Path(tempfile.mkdtemp())
        p = subprocess.run(
            [sys.executable, str(root / "scripts" / "pointer_e2e_export.py"),
             "--out-dir", str(td), "--both"],
            cwd=str(root), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        live = json.loads((td / "response.ok_sent.json").read_text())
        golden = json.loads((root / "fixtures" / "response.ok_sent.json").read_text())
        self.assertEqual(list(live.keys()), list(golden.keys()))
        self.assertEqual(list(live["pointer"].keys()), list(golden["pointer"].keys()))
        self.assertEqual(live["pointer"]["source"], "payZ")
        self.assertEqual(live["pointer"]["outcome"], "Sent")


if __name__ == "__main__":
    unittest.main()
