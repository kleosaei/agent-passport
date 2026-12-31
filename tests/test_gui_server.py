"""HTTP transport tests for the desktop GUI server (stdlib urllib, port 0)."""
import datetime
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent_passport import __version__
from agent_passport.gui_i18n import clear_cache
from agent_passport.gui_service import GuiService
from agent_passport.server import GET_ACTIONS, POST_ACTIONS, create_server


class GuiServerTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self._env = mock.patch.dict(os.environ, {
            "AGENT_PASSPORT_HOME": str(self.home),
            "AGENT_PASSPORT_LANG": "en",
        })
        self._env.start()
        clear_cache()
        self.service = GuiService(today=datetime.date(2026, 12, 31))
        self.server, _ = create_server(self.service, host="127.0.0.1", port=0, quiet=True)
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d" % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        clear_cache()
        self._env.stop()
        self.tmp.cleanup()

    def request(self, method, path, payload=None, raw=None, headers=None):
        if raw is not None:
            data = raw
        elif payload is not None:
            data = json.dumps(payload).encode("utf-8")
        else:
            data = None
        hdrs = {"Content-Type": "application/json"} if data is not None else {}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=8) as res:
                body = res.read().decode("utf-8")
                ctype = res.headers.get("Content-Type", "")
                return res.status, (json.loads(body) if "json" in ctype else body), ctype
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            try:
                return exc.code, json.loads(body), exc.headers.get("Content-Type", "")
            except json.JSONDecodeError:
                return exc.code, body, exc.headers.get("Content-Type", "")

    def get(self, path):
        return self.request("GET", path)

    def post(self, action, payload=None):
        return self.request("POST", "/api/" + action, payload if payload is not None else {})


class TestStaticAndMeta(GuiServerTestBase):
    def test_health_and_unknown_endpoints(self):
        status, body, _ = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"ok": True, "service": "agent-passport-gui"})
        status, body, _ = self.get("/api/definitely-not-real")
        self.assertEqual((status, body["ok"], body["code"]), (404, False, "not_found"))
        status, body, _ = self.post("definitely-not-real")
        self.assertEqual((status, body["ok"], body["code"]), (404, False, "not_found"))
        status, body, ctype = self.get("/not-a-page")
        self.assertEqual(status, 404)
        self.assertIn("text/plain", ctype)

    def test_static_assets_served(self):
        status, body, ctype = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn('id="onboarding"', body)
        self.assertIn('id="lang-grid"', body)
        self.assertIn('data-action="ob-continue"', body)
        for path, snippet in (("/app.js", "handleAction"), ("/style.css", "--primary"),
                              ("/favicon.svg", "<svg")):
            status, body, _ = self.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn(snippet, body, path)
        self.assertGreater(len(body), 100)

    def test_action_maps_resolve_to_service_methods(self):
        for name, method in list(POST_ACTIONS.items()) + list(GET_ACTIONS.items()):
            fn = getattr(self.service, method, None)
            self.assertTrue(callable(fn), "missing GuiService.%s for %s" % (method, name))
        for expected in ("edit", "snapshot_preview", "profile_rename", "restore", "passport", "profiles", "snapshots"):
            self.assertIn(expected, POST_ACTIONS)

    def test_get_bootstrap_and_i18n(self):
        status, body, _ = self.get("/api/bootstrap")
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["version"], __version__)
        self.assertTrue(body["needs_language"])
        status, body, _ = self.get("/api/i18n")
        self.assertEqual(status, 200)
        self.assertEqual(len(body["languages"]), 15)
        self.assertEqual(len(body["strings"]), 15)
        self.assertEqual(set(body["strings"]["en"]), set(body["strings"]["ar"]))

    def test_e2e_report_roundtrip(self):
        status, body, _ = self.get("/api/e2e_report")
        self.assertEqual(status, 200)
        self.assertEqual(body.get("pending"), True)
        status, body, _ = self.post("e2e_report", {"passed": 3, "total": 3})
        self.assertEqual((status, body["ok"]), (200, True))
        status, body, _ = self.get("/api/e2e_report")
        self.assertEqual(body["passed"], 3)


class TestApiFlows(GuiServerTestBase):
    def _init(self, name="p.passport.json", template="blank"):
        path = str(self.home / name)
        status, body, _ = self.post("init", {"file": path, "template": template, "language": "en",
                                             "owner": "HTTP Tester", "lang": "en"})
        self.assertEqual(status, 200, body)
        self.assertTrue(body["created"])
        return body["file"]

    def test_init_add_edit_delete_roundtrip(self):
        file = self._init()
        status, body, _ = self.post("add", {"file": file, "kind": "memory", "lang": "en",
                                            "data": {"fact": "first"}})
        self.assertEqual((status, body["added"], body["id"]), (200, "memory", "m1"))
        status, body, _ = self.post("edit", {"file": file, "section": "memory", "key": "m1",
                                             "data": {"fact": "second", "confidence": "verified"},
                                             "lang": "en"})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["edited"]["new_key"], "m1")
        self.assertEqual(body["data"]["memory"][0]["fact"], "second")
        self.assertEqual(body["data"]["memory"][0]["confidence"], "verified")
        # GET /api/passport reflects the persisted edit
        status, got, _ = self.request("GET", "/api/passport?file=" + urllib.request.quote(file))
        self.assertEqual(status, 200)
        self.assertEqual(got["data"]["memory"][0]["fact"], "second")
        self.assertEqual(got["settings"]["last_file"], file)
        # snapshots + preview endpoint
        status, snaps, _ = self.post("snapshots", {"file": file, "lang": "en"})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(snaps["snapshots"]), 2)
        name = snaps["snapshots"][0]["name"]
        status, pv, _ = self.post("snapshot_preview", {"file": file, "which": name, "lang": "en"})
        self.assertEqual(status, 200, pv)
        self.assertEqual(pv["name"], name)
        self.assertEqual(pv["data"]["memory"][0]["fact"], "first")
        # delete
        status, body, _ = self.post("delete", {"file": file, "section": "memory", "key": "m1", "lang": "en"})
        self.assertEqual((status, body["data"]["memory"]), (200, []))

    def test_error_envelopes_and_status_codes(self):
        file = self._init()
        # conflict: init without force on existing file -> 409 (sent with lang)
        status, body, _ = self.post("init", {"file": file, "template": "blank", "lang": "en"})
        self.assertEqual((status, body["ok"], body["code"]), (409, False, "exists"))
        # edit unknown item -> 400 no_item
        status, body, _ = self.post("edit", {"file": file, "section": "memory", "key": "m404",
                                             "data": {"fact": "x"}, "lang": "en"})
        self.assertEqual((status, body["code"]), (400, "no_item"))
        # restore missing snapshot -> 400 no_snapshot
        status, body, _ = self.post("restore", {"file": file, "which": "nope.json", "lang": "en"})
        self.assertEqual((status, body["code"]), (400, "no_snapshot"))
        # fs_list missing dir -> 404 not_found
        status, body, _ = self.post("fs_list", {"dir": str(self.home / "missing"), "lang": "en"})
        self.assertEqual((status, body["code"]), (404, "not_found"))
        # profile errors -> 400/404/409
        status, body, _ = self.post("profile_create", {"name": "bad name", "lang": "en"})
        self.assertEqual((status, body["code"]), (400, "profile_name"))
        self.post("profile_create", {"name": "work", "language": "en", "use": True, "lang": "en"})
        status, body, _ = self.post("profile_create", {"name": "work", "lang": "en"})
        self.assertEqual((status, body["code"]), (409, "profile_exists"))
        status, body, _ = self.post("profile_rename", {"name": "ghost", "new_name": "x", "lang": "en"})
        self.assertEqual((status, body["code"]), (404, "profile_not_found"))

    def test_profile_rename_endpoint(self):
        self._init()
        status, body, _ = self.post("profile_create", {"name": "work", "language": "en", "use": True, "lang": "en"})
        self.assertEqual((status, body["current"]), (200, "work"))
        status, body, _ = self.post("profile_rename", {"name": "work", "new_name": "study", "lang": "en"})
        self.assertEqual(status, 200, body)
        self.assertEqual((body["renamed"], body["to"], body["was_current"]), ("work", "study", True))
        self.assertEqual(body["current"], "study")
        self.assertIn("settings", body)
        self.assertTrue(body["path"].endswith("study.passport.json"))
        status, profs, _ = self.post("profiles", {"lang": "en"})
        self.assertEqual([p["name"] for p in profs["profiles"]], ["study"])
        self.assertTrue(profs["profiles"][0]["active"])

    def test_bad_json_body_and_default_lang_injection(self):
        status, body, _ = self.request("POST", "/api/settings", raw=b"{not json", headers={"Content-Type": "application/json"})
        self.assertEqual((status, body["code"]), (400, "bad_request"))
        status, body, _ = self.request("POST", "/api/settings", raw=b"[1,2]", headers={"Content-Type": "application/json"})
        self.assertEqual((status, body["code"]), (400, "bad_request"))
        # a POST without lang still succeeds (server injects default lang)
        status, body, _ = self.post("settings", {"language": "zh-CN", "onboarded": True})
        self.assertEqual(status, 200)
        self.assertEqual(body["settings"]["language"], "zh-CN")
        status, body, _ = self.get("/api/bootstrap")
        self.assertFalse(body["needs_language"])

    def test_settings_validation_error_shape(self):
        status, body, _ = self.post("settings", {"theme": "neon", "lang": "en"})
        self.assertEqual((status, body["ok"], body["code"]), (400, False, "bad_theme"))
        self.assertIn("error", body)
        self.assertNotIn("ok: true", json.dumps(body))

    def test_quit_endpoint_calls_service(self):
        called = threading.Event()
        self.service._on_quit = called.set
        status, body, _ = self.post("quit", {})
        self.assertEqual((status, body["ok"]), (200, True))
        self.assertTrue(called.wait(3))


if __name__ == "__main__":
    unittest.main()
