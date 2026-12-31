"""Unit tests for the desktop GUI business layer (GuiService, gui_i18n)."""
import datetime
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent_passport import __version__
from agent_passport.gui_i18n import (clear_cache, gui_catalogs_all,
                                     gui_text, language_info)
from agent_passport.gui_service import GuiError, GuiService
from agent_passport.i18n import CATALOGS, SUPPORTED_LANGS

PH = re.compile(r"\{[a-z_]+\}")
SECRET = "sk-proj-abcdefghijklmnopqrstuvwx"


class GuiTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self._env = mock.patch.dict(os.environ, {
            "AGENT_PASSPORT_HOME": str(self.home),
            "AGENT_PASSPORT_LANG": "en",
        })
        self._env.start()
        clear_cache()
        self.svc = GuiService(today=datetime.date(2026, 12, 31))

    def tearDown(self):
        clear_cache()
        self._env.stop()
        self.tmp.cleanup()

    def new_passport(self, name="p.passport.json", template="blank", owner="Tester"):
        return self.svc.init_passport({"file": str(self.home / name), "template": template,
                                       "language": "en", "owner": owner, "lang": "en"})

    def assertGuiError(self, code, fn, *args, **kwargs):
        with self.assertRaises(GuiError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code, ctx.exception.message)
        return ctx.exception

    def add_memory(self, file, fact, **extra):
        data = {"fact": fact}
        data.update(extra)
        return self.svc.add_item({"file": file, "kind": "memory", "data": data, "lang": "en"})


class TestBootstrapSettings(GuiTestBase):
    def test_bootstrap_shape_and_version(self):
        res = self.svc.bootstrap()
        self.assertTrue(res["ok"])
        self.assertEqual(res["version"], __version__)
        self.assertTrue(res["needs_language"])
        self.assertIn("settings", res)
        self.assertEqual(res["home"], str(self.home))
        self.assertEqual(len(res["languages"]), 15)
        for key in ("theme", "stale_days", "recent", "privacy_rules", "onboarded"):
            self.assertIn(key, res["settings"])

    def test_i18n_payload_all_languages_key_and_placeholder_parity(self):
        payload = self.svc.i18n_payload()
        self.assertEqual(payload["ok"], True)
        catalogs = payload["strings"]
        self.assertEqual(set(catalogs), set(SUPPORTED_LANGS))
        en = catalogs["en"]
        self.assertGreaterEqual(len(en), 330)
        info = {x["code"]: x for x in payload["languages"]}
        self.assertEqual(set(info), set(SUPPORTED_LANGS))
        for code in ("ar", "he"):
            self.assertTrue(info[code]["rtl"])
        self.assertFalse(info["en"]["rtl"])
        for code in SUPPORTED_LANGS:
            cat = catalogs[code]
            self.assertEqual(set(cat), set(en), code)
            for key, value in en.items():
                self.assertIsInstance(cat[key], str, (code, key))
                self.assertTrue(cat[key].strip(), (code, key))
                self.assertEqual(sorted(PH.findall(value)), sorted(PH.findall(cat[key])), (code, key))

    def test_cli_locale_catalogs_key_and_placeholder_parity(self):
        en = CATALOGS["en"]
        for code in SUPPORTED_LANGS:
            cat = CATALOGS[code]
            self.assertEqual(set(cat), set(en), code)
            for key, value in en.items():
                self.assertEqual(sorted(PH.findall(value)), sorted(PH.findall(cat[key])), (code, key))

    def test_gui_text_fallback_and_formatting(self):
        self.assertEqual(gui_text("en", "toast_profile_created", name="work"),
                         "Profile work created")
        self.assertEqual(gui_text("zh-CN", "toast_profile_created", name="work"),
                         "档案 work 已创建")
        self.assertIn("work", gui_text("ar", "err_profile_not_found", name="work"))
        self.assertEqual(gui_text("xx-unknown", "app.title"), "Agent Passport")
        self.assertEqual(gui_text("en", "no.such.key"), "no.such.key")
        names = {x["code"]: x["name"] for x in language_info()}
        self.assertEqual(names["zh-CN"], "简体中文")
        self.assertEqual(names["ar"], "العربية")

    def test_settings_roundtrip_and_validation(self):
        res = self.svc.set_settings({"language": "ja", "onboarded": True, "theme": "dark",
                                     "stale_days": 45, "lang": "en"})
        self.assertEqual(res["settings"]["language"], "ja")
        self.assertFalse(res["needs_language"])
        saved = self.svc.load_settings()
        self.assertEqual((saved["theme"], saved["stale_days"]), ("dark", 45))
        self.assertGuiError("unknown_lang", self.svc.set_settings, {"language": "klingon"})
        self.assertGuiError("bad_theme", self.svc.set_settings, {"theme": "neon"})
        self.assertGuiError("bad_number", self.svc.set_settings, {"stale_days": 0})
        self.assertGuiError("bad_number", self.svc.set_settings, {"stale_days": "abc"})
        missing = str(self.home / "nope.rules.json")
        self.assertGuiError("privacy_rules", self.svc.set_settings, {"privacy_rules": missing})
        res = self.svc.set_settings({"privacy_rules": ""})
        self.assertEqual(res["settings"]["privacy_rules"], "")

    def test_onboarding_flag_resets(self):
        self.svc.set_settings({"language": "zh-CN", "onboarded": True})
        self.assertFalse(self.svc.bootstrap()["needs_language"])
        self.svc.set_settings({"onboarded": False})
        self.assertTrue(self.svc.bootstrap()["needs_language"])


class TestPassportItems(GuiTestBase):
    def test_init_and_open_missing_and_corrupt(self):
        missing = self.svc.open_passport({"file": str(self.home / "missing.json"), "lang": "en"})
        self.assertEqual((missing["ok"], missing["exists"]), (True, False))
        self.assertIsNone(missing["data"])
        res = self.new_passport()
        self.assertTrue(res["created"])
        opened = self.svc.open_passport({"file": res["file"], "lang": "en"})
        self.assertTrue(opened["exists"])
        self.assertEqual(opened["summary"]["owner"], "Tester")
        self.assertIn("settings", opened)
        bad = self.home / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        self.assertGuiError("bad_json", self.svc.open_passport, {"file": str(bad), "lang": "en"})

    def test_add_edit_delete_memory_roundtrip(self):
        file = self.new_passport()["file"]
        res = self.add_memory(file, "First fact", confidence="verified", source="docs",
                              date="2026-01-02", expires="2026-06-30")
        self.assertEqual(res["added"], "memory")
        self.assertEqual(res["id"], "m1")
        self.assertEqual(res["data"]["memory"][0]["expires"], "2026-06-30")
        self.assertEqual(res["data"]["memory"][0]["date"], "2026-01-02")

        res = self.svc.edit_item({"file": file, "section": "memory", "key": "m1", "lang": "en",
                                  "data": {"fact": "Edited fact", "confidence": "guess",
                                           "source": "chat", "date": "2026-02-03", "expires": ""}})
        self.assertEqual(res["edited"], {"section": "memory", "key": "m1", "new_key": "m1"})
        item = res["data"]["memory"][0]
        self.assertEqual(item["id"], "m1")
        self.assertEqual(item["fact"], "Edited fact")
        self.assertEqual(item["confidence"], "guess")
        self.assertEqual(item["source"], "chat")
        self.assertEqual(item["date"], "2026-02-03")
        self.assertNotIn("expires", item)
        self.assertEqual(len(res["data"]["memory"]), 1)

        res = self.svc.delete_item({"file": file, "section": "memory", "key": "m1", "lang": "en"})
        self.assertEqual(res["deleted"], {"section": "memory", "key": "m1"})
        self.assertEqual(res["data"]["memory"], [])

    def test_edit_memory_keeps_optional_fields_when_omitted(self):
        file = self.new_passport()["file"]
        self.add_memory(file, "Keep me", source="docs", date="2026-01-02")
        res = self.svc.edit_item({"file": file, "section": "memory", "key": "m1",
                                  "data": {"fact": "Changed"}, "lang": "en"})
        item = res["data"]["memory"][0]
        self.assertEqual(item["fact"], "Changed")
        self.assertEqual(item["source"], "docs")
        self.assertEqual(item["date"], "2026-01-02")
        self.assertEqual(item["confidence"], "unconfirmed")

    def test_edit_validation_errors(self):
        file = self.new_passport()["file"]
        self.add_memory(file, "A")
        self.assertGuiError("required", self.svc.edit_item,
                            {"file": file, "section": "memory", "key": "m1", "data": {"fact": "  "}, "lang": "en"})
        self.assertGuiError("invalid", self.svc.edit_item,
                            {"file": file, "section": "memory", "key": "m1",
                             "data": {"fact": "A", "confidence": "certain"}, "lang": "en"})
        self.assertGuiError("bad_date", self.svc.edit_item,
                            {"file": file, "section": "memory", "key": "m1",
                             "data": {"fact": "A", "date": "2026-13-40"}, "lang": "en"})
        self.assertGuiError("unknown_kind", self.svc.edit_item,
                            {"file": file, "section": "owner", "key": "x", "data": {}, "lang": "en"})
        self.assertGuiError("no_item", self.svc.edit_item,
                            {"file": file, "section": "memory", "key": "m99", "data": {"fact": "x"}, "lang": "en"})

    def test_edit_rules(self):
        file = self.new_passport()["file"]
        res = self.svc.add_item({"file": file, "kind": "rule", "lang": "en",
                                 "data": {"scene": "code review", "action": "Be blunt", "severity": "should"}})
        self.assertEqual(res["id"], "r1")
        res = self.svc.edit_item({"file": file, "section": "rules", "key": "r1", "lang": "en",
                                  "data": {"scene": "design", "action": "Ask first", "severity": "must",
                                           "evidence": "user said so"}})
        rule = res["data"]["rules"][0]
        self.assertEqual((rule["id"], rule["scene"], rule["action"], rule["severity"], rule["evidence"]),
                         ("r1", "design", "Ask first", "must", "user said so"))
        # blank evidence keeps the old evidence value
        res = self.svc.edit_item({"file": file, "section": "rules", "key": "r1", "lang": "en",
                                  "data": {"scene": "design", "action": "Ask first", "evidence": ""}})
        self.assertEqual(res["data"]["rules"][0]["evidence"], "user said so")
        self.assertGuiError("required", self.svc.edit_item,
                            {"file": file, "section": "rules", "key": "r1", "data": {"scene": "x"}, "lang": "en"})

    def test_edit_task_status_and_due(self):
        file = self.new_passport()["file"]
        res = self.svc.add_item({"file": file, "kind": "task", "lang": "en",
                                 "data": {"title": "Ship v3", "status": "todo", "due": "2026-12-01",
                                          "next_step": "write tests"}})
        task_id = res["id"]
        res = self.svc.edit_item({"file": file, "section": "tasks", "key": task_id, "lang": "en",
                                  "data": {"title": "Ship v3.0", "status": "done", "due": "",
                                           "next_step": "release"}})
        task = res["data"]["tasks"][0]
        self.assertEqual((task["id"], task["title"], task["status"], task["next_step"]),
                         (task_id, "Ship v3.0", "done", "release"))
        self.assertNotIn("due", task)
        self.assertGuiError("invalid", self.svc.edit_item,
                            {"file": file, "section": "tasks", "key": task_id,
                             "data": {"title": "x", "status": "bogus"}, "lang": "en"})
        # done_task still works and rejects unknown status / unknown task
        res = self.svc.done_task({"file": file, "task_id": task_id, "status": "doing", "lang": "en"})
        self.assertEqual(res["status"], "doing")
        self.assertGuiError("invalid", self.svc.done_task, {"file": file, "task_id": task_id, "status": "x", "lang": "en"})
        self.assertGuiError("no_task", self.svc.done_task, {"file": file, "task_id": "t99", "lang": "en"})

    def test_edit_text_sections_redline_rejected_skill(self):
        file = self.new_passport()["file"]
        self.svc.add_item({"file": file, "kind": "redline", "lang": "en", "data": {"text": "Never delete data"}})
        res = self.svc.edit_item({"file": file, "section": "red_lines", "key": "Never delete data",
                                  "data": {"text": "Never delete user data"}, "lang": "en"})
        self.assertEqual(res["data"]["red_lines"], ["Never delete user data"])

        self.svc.add_item({"file": file, "kind": "rejected", "lang": "en",
                           "data": {"idea": "Rewrite in Rust", "reason": "too slow"}})
        res = self.svc.edit_item({"file": file, "section": "rejected", "key": "Rewrite in Rust",
                                  "data": {"idea": "Rewrite in Go", "reason": "faster"}, "lang": "en"})
        rej = res["data"]["rejected"][0]
        self.assertEqual((rej["idea"], rej["reason"]), ("Rewrite in Go", "faster"))

        self.svc.add_item({"file": file, "kind": "skill", "lang": "en",
                           "data": {"name": "pdf", "purpose": "read pdf", "trigger": "*.pdf", "path": "tools/pdf"}})
        res = self.svc.edit_item({"file": file, "section": "skills", "key": "pdf", "lang": "en",
                                  "data": {"name": "pdf-tools", "purpose": "read and split pdf",
                                           "trigger": ".pdf", "path": "tools/pdf2"}})
        skill = res["data"]["skills"][0]
        self.assertEqual((skill["name"], skill["purpose"], skill["trigger"], skill["path"]),
                         ("pdf-tools", "read and split pdf", ".pdf", "tools/pdf2"))
        self.assertGuiError("required", self.svc.edit_item,
                            {"file": file, "section": "skills", "key": "pdf-tools",
                             "data": {"name": "x", "purpose": ""}, "lang": "en"})

    def test_edit_quota_and_duplicate_agent_guard(self):
        file = self.new_passport()["file"]
        self.svc.add_item({"file": file, "kind": "quota", "lang": "en",
                           "data": {"agent": "Claude", "percent": 80, "plan": "Pro", "tier": "paid",
                                    "reset_at": "2026-12-31", "strengths": "writing, code"}})
        self.svc.add_item({"file": file, "kind": "quota", "lang": "en",
                           "data": {"agent": "GPT", "percent": 60, "tier": "cheap", "strengths": ["chat"]}})
        res = self.svc.edit_item({"file": file, "section": "quota", "key": "Claude", "lang": "en",
                                  "data": {"agent": "Claude Code", "percent": 42.5, "plan": "Max",
                                           "tier": "paid", "reset_at": "", "strengths": "agentic"}})
        q = res["data"]["quota"][0]
        self.assertEqual((q["agent"], q["remaining_percent"], q["plan"], q["cost_tier"], q["strengths"]),
                         ("Claude Code", 42.5, "Max", "paid", ["agentic"]))
        self.assertEqual(q["reset_at"], "")
        self.assertGuiError("bad_percent", self.svc.edit_item,
                            {"file": file, "section": "quota", "key": "Claude Code",
                             "data": {"agent": "Claude Code", "percent": 150}, "lang": "en"})
        self.assertGuiError("invalid", self.svc.edit_item,
                            {"file": file, "section": "quota", "key": "Claude Code",
                             "data": {"agent": "GPT", "percent": 10}, "lang": "en"})
        res = self.svc.edit_item({"file": file, "section": "quota", "key": "GPT", "lang": "en",
                                  "data": {"agent": "GPT", "percent": 0, "tier": "free"}})
        self.assertEqual(res["data"]["quota"][1]["remaining_percent"], 0)

    def test_edit_handoff_checklist(self):
        file = self.new_passport(template="sample")["file"]
        opened = self.svc.open_passport({"file": file, "lang": "en"})
        checklist = opened["data"].get("handoff_checklist") or []
        self.assertTrue(checklist, "sample template should carry a checklist")
        old = checklist[0]
        res = self.svc.edit_item({"file": file, "section": "handoff_checklist", "key": old,
                                  "data": {"text": "Updated checklist line"}, "lang": "en"})
        self.assertEqual(res["data"]["handoff_checklist"][0], "Updated checklist line")

    def test_edit_privacy_block(self):
        file = self.new_passport()["file"]
        self.add_memory(file, "Safe fact")
        err = self.assertGuiError("privacy", self.svc.edit_item,
                                  {"file": file, "section": "memory", "key": "m1",
                                   "data": {"fact": "my key " + SECRET}, "lang": "en"})
        self.assertIn("validation", err.extra)
        opened = self.svc.open_passport({"file": file, "lang": "en"})
        self.assertEqual(opened["data"]["memory"][0]["fact"], "Safe fact")

    def test_save_raw_validation(self):
        file = self.new_passport()["file"]
        opened = self.svc.open_passport({"file": file, "lang": "en"})
        data = opened["data"]
        data["memory"].append({"id": "m1", "fact": "Raw added", "confidence": "verified",
                               "source": "user", "date": "2026-12-31"})
        res = self.svc.save_raw({"file": file, "text": json.dumps(data), "lang": "en"})
        self.assertTrue(res["saved"])
        self.assertEqual(res["data"]["memory"][0]["fact"], "Raw added")
        self.assertGuiError("bad_json", self.svc.save_raw, {"file": file, "text": "{oops", "lang": "en"})
        self.assertGuiError("empty", self.svc.save_raw, {"file": file, "text": "  ", "lang": "en"})
        self.assertGuiError("invalid", self.svc.save_raw, {"file": file, "text": "[]", "lang": "en"})

    def test_add_invalid_kind_and_percent(self):
        file = self.new_passport()["file"]
        self.assertGuiError("unknown_kind", self.svc.add_item,
                            {"file": file, "kind": "banana", "data": {}, "lang": "en"})
        self.assertGuiError("bad_percent", self.svc.add_item,
                            {"file": file, "kind": "quota", "data": {"agent": "x", "percent": "abc"}, "lang": "en"})
        self.assertGuiError("required", self.svc.add_item,
                            {"file": file, "kind": "memory", "data": {"fact": " "}, "lang": "en"})


class TestHistory(GuiTestBase):
    def test_snapshot_preview_restore_roundtrip(self):
        file = self.new_passport()["file"]
        self.add_memory(file, "Version A")
        self.svc.edit_item({"file": file, "section": "memory", "key": "m1",
                            "data": {"fact": "Version B"}, "lang": "en"})
        snaps = self.svc.snapshots({"file": file, "lang": "en"})
        self.assertGreaterEqual(len(snaps["snapshots"]), 2)
        self.assertTrue(snaps["snapshots"][0]["latest"])
        newest = snaps["snapshots"][0]
        preview = self.svc.snapshot_preview({"file": file, "which": newest["name"], "lang": "en"})
        self.assertEqual(preview["name"], newest["name"])
        self.assertEqual(preview["counts"]["memory"], 1)
        self.assertEqual(preview["data"]["memory"][0]["fact"], "Version A")
        self.assertTrue(preview["taken_at"])
        # preview must not modify the live file
        live = self.svc.open_passport({"file": file, "lang": "en"})
        self.assertEqual(live["data"]["memory"][0]["fact"], "Version B")

        count_before = len(self.svc.snapshots({"file": file, "lang": "en"})["snapshots"])
        restored = self.svc.restore({"file": file, "which": newest["name"], "lang": "en"})
        self.assertEqual(restored["restored"], newest["name"])
        self.assertEqual(restored["data"]["memory"][0]["fact"], "Version A")
        count_after = len(self.svc.snapshots({"file": file, "lang": "en"})["snapshots"])
        self.assertEqual(count_after, count_before + 1)

    def test_snapshot_preview_errors(self):
        file = self.new_passport()["file"]
        self.assertGuiError("no_snapshot", self.svc.snapshot_preview,
                            {"file": file, "which": "nope.json", "lang": "en"})
        self.assertGuiError("no_snapshot", self.svc.restore, {"file": file, "which": "nope.json", "lang": "en"})
        missing = str(self.home / "ghost.json")
        self.assertGuiError("not_found", self.svc.snapshot_preview, {"file": missing, "which": "x", "lang": "en"})
        self.assertGuiError("not_found", self.svc.snapshots, {"file": missing, "lang": "en"})
        self.assertGuiError("not_found", self.svc.restore, {"file": missing, "which": "x", "lang": "en"})
        # corrupted snapshot content -> bad_json, live file untouched
        snap_dir = Path(file).with_name(Path(file).name + ".snapshots")
        snap_dir.mkdir(exist_ok=True)
        (snap_dir / "20200101-000000-000000.json").write_text("{broken", encoding="utf-8")
        self.assertGuiError("bad_json", self.svc.snapshot_preview,
                            {"file": file, "which": "20200101-000000-000000.json", "lang": "en"})


class TestProfiles(GuiTestBase):
    def test_profile_create_use_rename_flow(self):
        res = self.svc.profile_create({"name": "work", "language": "en", "use": True, "lang": "en"})
        self.assertEqual(res["current"], "work")
        work_path = Path(res["path"])
        self.assertTrue(work_path.is_file())
        self.assertEqual(work_path.name, "work.passport.json")
        opened = self.svc.open_passport({"lang": "en"})
        self.assertEqual(opened["file"], str(work_path.resolve()))

        renamed = self.svc.profile_rename({"name": "work", "new_name": "study", "lang": "en"})
        self.assertEqual((renamed["renamed"], renamed["to"], renamed["was_current"]), ("work", "study", True))
        self.assertEqual(renamed["current"], "study")
        self.assertFalse(work_path.exists())
        study_path = Path(renamed["path"])
        self.assertTrue(study_path.is_file())
        self.assertEqual(renamed["settings"]["last_file"], str(study_path))
        self.assertNotIn(str(work_path), renamed["settings"]["recent"])
        self.assertIn(str(study_path), renamed["settings"]["recent"])
        self.assertEqual([p["name"] for p in renamed["profiles"]], ["study"])
        self.assertTrue(renamed["profiles"][0]["active"])
        # the renamed profile is still the resolved default file
        self.assertEqual(self.svc.open_passport({"lang": "en"})["file"], str(study_path.resolve()))

        same = self.svc.profile_rename({"name": "study", "new_name": "study", "lang": "en"})
        self.assertTrue(same["unchanged"])

    def test_profile_rename_not_current_keeps_current(self):
        self.svc.profile_create({"name": "work", "language": "en", "use": True, "lang": "en"})
        self.svc.profile_create({"name": "personal", "language": "en", "use": False, "lang": "en"})
        res = self.svc.profile_rename({"name": "personal", "new_name": "home", "lang": "en"})
        self.assertFalse(res["was_current"])
        self.assertEqual(res["current"], "work")
        self.assertEqual(sorted(p["name"] for p in res["profiles"]), ["home", "work"])
        self.assertEqual(self.svc.open_passport({"lang": "en"})["file"],
                         str(Path(res["path"]).with_name("work.passport.json").resolve()))

    def test_profile_errors(self):
        self.assertGuiError("profile_name", self.svc.profile_create, {"name": "../evil", "lang": "en"})
        self.assertGuiError("profile_name", self.svc.profile_create, {"name": "has space", "lang": "en"})
        self.svc.profile_create({"name": "work", "language": "en", "use": True, "lang": "en"})
        self.assertGuiError("profile_exists", self.svc.profile_create, {"name": "work", "lang": "en"})
        self.assertGuiError("profile_not_found", self.svc.profile_use, {"name": "ghost", "lang": "en"})
        self.assertGuiError("profile_not_found", self.svc.profile_rename, {"name": "ghost", "new_name": "x", "lang": "en"})
        self.assertGuiError("profile_name", self.svc.profile_rename, {"name": "work", "new_name": "bad/name", "lang": "en"})
        self.svc.profile_create({"name": "other", "language": "en", "use": False, "lang": "en"})
        self.assertGuiError("profile_exists", self.svc.profile_rename, {"name": "other", "new_name": "work", "lang": "en"})


class TestFsAndSystem(GuiTestBase):
    def test_fs_list_filters_hidden_snapshots_and_extensions(self):
        (self.home / ".hidden").write_text("x", encoding="utf-8")
        (self.home / ".cursorrules").write_text("rules", encoding="utf-8")
        (self.home / "notes.md").write_text("# hi", encoding="utf-8")
        (self.home / "data.json").write_text("{}", encoding="utf-8")
        (self.home / "image.png").write_bytes(b"png")
        (self.home / "sub").mkdir()
        (self.home / "passport.json.snapshots").mkdir()
        res = self.svc.fs_list({"dir": str(self.home), "lang": "en"})
        names = [f["name"] for f in res["files"]]
        dirs = [d["name"] for d in res["dirs"]]
        self.assertEqual(names, [".cursorrules", "data.json", "notes.md"])
        self.assertIn("sub", dirs)
        self.assertNotIn("passport.json.snapshots", dirs)
        self.assertEqual([s["key"] for s in res["shortcuts"]], ["home", "app_home", "cwd"])
        self.assertEqual(res["parent"], str(self.home.parent))
        self.assertGuiError("not_found", self.svc.fs_list, {"dir": str(self.home / "nope"), "lang": "en"})
        # a file path resolves to its directory
        res = self.svc.fs_list({"dir": str(self.home / "notes.md"), "lang": "en"})
        self.assertEqual(res["dir"], str(self.home.resolve()))

    def test_fs_read(self):
        p = self.home / "notes.md"
        p.write_text("hello 世界", encoding="utf-8")
        res = self.svc.fs_read({"path": str(p), "lang": "en"})
        self.assertEqual((res["name"], res["text"]), ("notes.md", "hello 世界"))
        self.assertGuiError("not_found", self.svc.fs_read, {"path": str(self.home / "nope.md"), "lang": "en"})
        self.assertGuiError("not_found", self.svc.fs_read, {"path": "", "lang": "en"})

    def test_quit_app_triggers_callback(self):
        called = []
        svc = GuiService(today=datetime.date(2026, 12, 31))
        svc._on_quit = lambda: called.append(True)
        self.assertEqual(svc.quit_app(), {"ok": True})
        self.assertEqual(svc.quit_app({}), {"ok": True})
        for _ in range(50):
            if called:
                break
            import time
            time.sleep(0.01)
        self.assertEqual(len(called), 2)

    def test_doctor_and_validate(self):
        file = self.new_passport(template="sample")["file"]
        res = self.svc.validate_file({"file": file, "lang": "en"})
        self.assertTrue(res["validation"]["valid"])
        rep = self.svc.doctor({"file": file, "stale_days": 30, "lang": "en"})
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["ok_health"])
        self.assertEqual(rep["stale_days"], 30)
        self.assertIn("findings", rep)


if __name__ == "__main__":
    unittest.main()
