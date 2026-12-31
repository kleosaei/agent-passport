import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent_passport.cli import (TEMPLATE, _keywords, build_template,
                                diff_passports, grade_quiz,
                                import_markdown, make_quiz, merge_passports,
                                recommend_agent, render_export,
                                validate_passport)
from agent_passport.i18n import (CATALOGS, SUPPORTED_LANGS, normalize_lang, t)
from agent_passport.privacy import scan_text

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "examples" / "example.passport.json").read_text(encoding="utf-8"))
ZH = json.loads((ROOT / "examples" / "example.passport.zh-CN.json").read_text(encoding="utf-8"))


class TestValidate(unittest.TestCase):
    def test_example_valid(self):
        errors, warnings, findings = validate_passport(EXAMPLE)
        self.assertEqual(errors, [])
        self.assertEqual(findings, [])

    def test_bad_confidence_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["memory"][0]["confidence"] = "certain"
        errors, _, _ = validate_passport(data)
        self.assertTrue(any("confidence" in e for e in errors))

    def test_bad_quota_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["quota"][0]["remaining_percent"] = 150
        errors, _, _ = validate_passport(data)
        self.assertTrue(errors)

    def test_template_valid(self):
        errors, _, findings = validate_passport(TEMPLATE)
        self.assertEqual(errors, [])
        self.assertEqual(findings, [])


class TestPrivacy(unittest.TestCase):
    def test_api_key_blocked(self):
        self.assertTrue(scan_text("key is sk-abcdefghijklmnopqrstuvwxyz012345"))

    def test_password_blocked(self):
        self.assertTrue(scan_text("password=hunter2secret"))

    def test_phone_blocked(self):
        self.assertTrue(scan_text("call me at 13800138000 please"))

    def test_id_number_blocked(self):
        self.assertTrue(scan_text("id 110101199001011234"))

    def test_clean_text_passes(self):
        self.assertEqual(scan_text("Alex likes browser games and monthly billing"), [])

    def test_privacy_in_passport_detected(self):
        data = copy.deepcopy(EXAMPLE)
        data["memory"].append({"id": "mx", "fact": "token=abcdefgh12345678",
                               "confidence": "verified", "source": "x", "date": ""})
        _, _, findings = validate_passport(data)
        self.assertTrue(findings)


class TestExport(unittest.TestCase):
    def test_all_targets(self):
        for target in ("claude", "codex", "deepseek", "doubao", "generic"):
            out = render_export(EXAMPLE, target)
            self.assertIn("Alex Example", out)
            self.assertIn("Red lines", out)
            self.assertIn("[guess]", out)  # guesses stay labelled

    def test_claude_header(self):
        self.assertIn("CLAUDE.md", render_export(EXAMPLE, "claude"))

    def test_codex_header(self):
        self.assertIn("AGENTS.md", render_export(EXAMPLE, "codex"))


class TestImport(unittest.TestCase):
    MD = """# My Rules
## Rules
- Always show evidence before claiming done
## Memory
- User prefers monthly billing
## Red lines
- Never publish without approval
## Tasks
- [ ] Polish the game
- [x] Ship the demo
"""

    def test_import_sections(self):
        data = import_markdown(self.MD, "claude-md")
        self.assertEqual(len(data["rules"]), 1)
        self.assertEqual(len(data["memory"]), 1)
        self.assertEqual(data["memory"][0]["confidence"], "unconfirmed")
        self.assertEqual(len(data["red_lines"]), 1)
        self.assertEqual([t["status"] for t in data["tasks"]], ["todo", "done"])

    def test_imported_passport_validates(self):
        errors, _, findings = validate_passport(import_markdown(self.MD, "agents-md"))
        self.assertEqual(errors, [])
        self.assertEqual(findings, [])


class TestQuota(unittest.TestCase):
    def test_recommends_free_with_quota_for_coding(self):
        ranked = recommend_agent(EXAMPLE, "coding task")
        self.assertEqual(ranked[0]["agent"], "deepseek")

    def test_strength_match_matters(self):
        ranked = recommend_agent(EXAMPLE, "make a video")
        self.assertEqual(ranked[0]["agent"], "doubao")


class TestVerify(unittest.TestCase):
    def test_quiz_generated(self):
        questions = make_quiz(EXAMPLE)
        self.assertGreaterEqual(len(questions), 5)
        # guesses must not be quizzed as facts
        self.assertFalse(any("spicy" in q["question"] for q in questions))

    def test_good_answers_pass(self):
        questions = make_quiz(EXAMPLE)
        answers = [" ".join(q["expected_keywords"]) for q in questions]
        report = grade_quiz(questions, answers)
        self.assertTrue(report["handoff_accepted"])
        self.assertEqual(report["score_percent"], 100.0)

    def test_empty_answers_fail(self):
        questions = make_quiz(EXAMPLE)
        report = grade_quiz(questions, [""] * len(questions))
        self.assertFalse(report["handoff_accepted"])


class TestDiffMerge(unittest.TestCase):
    def test_diff_detects_changes(self):
        other = copy.deepcopy(EXAMPLE)
        other["tasks"].append({"id": "t9", "title": "New", "status": "todo", "next_step": ""})
        other["memory"][0]["fact"] = "changed"
        changes = diff_passports(EXAMPLE, other)
        self.assertTrue(any("t9" in c for c in changes))
        self.assertTrue(any("m1" in c for c in changes))

    def test_diff_identical(self):
        self.assertEqual(diff_passports(EXAMPLE, copy.deepcopy(EXAMPLE)), [])

    def test_merge_adds_and_reports_conflict(self):
        other = copy.deepcopy(EXAMPLE)
        other["memory"].append({"id": "m9", "fact": "new fact", "confidence": "verified",
                                "source": "user", "date": ""})
        other["memory"][0]["fact"] = "conflicting version"
        merged, conflicts = merge_passports(EXAMPLE, other)
        self.assertTrue(any(m["id"] == "m9" for m in merged["memory"]))
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["key"], "m1")


class TestCLIEndToEnd(unittest.TestCase):
    def run_cli(self, *args, cwd):
        return subprocess.run([sys.executable, "-m", "agent_passport", *args],
                              capture_output=True, text=True, cwd=cwd, encoding="utf-8",
                              env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin",
                                   "AGENT_PASSPORT_LANG": "en",
                                   "PYTHONIOENCODING": "utf-8"})

    def test_full_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_cli("init", "--output", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = self.run_cli("validate", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = self.run_cli("export", "p.json", "--to", "codex", "--output", "AGENTS.md", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("AGENTS.md", Path(tmp, "AGENTS.md").read_text())
            r = self.run_cli("quota", str(ROOT / "examples" / "example.passport.json"),
                             "--task", "coding", cwd=tmp)
            self.assertIn("Recommended", r.stdout)
            r = self.run_cli("verify", str(ROOT / "examples" / "example.passport.json"),
                             "--quiz", "quiz.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(Path(tmp, "quiz.json").exists())

    def test_privacy_blocks_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = copy.deepcopy(EXAMPLE)
            data["memory"][0]["fact"] = "my key sk-abcdefghijklmnopqrstuvwxyz012345"
            Path(tmp, "bad.json").write_text(json.dumps(data))
            r = self.run_cli("export", "bad.json", "--to", "generic", cwd=tmp)
            self.assertEqual(r.returncode, 2)
            self.assertIn("BLOCKED", r.stdout)


# --- new coverage: i18n, Chinese support, bug fixes -----------------------

class TestI18n(unittest.TestCase):
    def test_catalogs_complete(self):
        self.assertEqual(len(SUPPORTED_LANGS), 15)
        self.assertTrue({"pt", "it", "vi", "th", "ar", "he"}.issubset(set(SUPPORTED_LANGS)))
        en_keys = set(CATALOGS["en"])
        for lang in SUPPORTED_LANGS:
            self.assertEqual(set(CATALOGS[lang]), en_keys, lang)

    def test_normalize_lang(self):
        self.assertEqual(normalize_lang("zh_CN"), "zh-CN")
        self.assertEqual(normalize_lang("zh-Hans"), "zh-CN")
        self.assertEqual(normalize_lang("zh-Hant"), "zh-TW")
        self.assertEqual(normalize_lang("zh-TW"), "zh-TW")
        self.assertEqual(normalize_lang("ja-JP"), "ja")
        self.assertEqual(normalize_lang("ko-KR"), "ko")
        self.assertEqual(normalize_lang("Chinese (Simplified)_China"), "zh-CN")
        self.assertEqual(normalize_lang("Chinese (Traditional)_Taiwan"), "zh-TW")
        self.assertEqual(normalize_lang("en_US"), "en")
        self.assertEqual(normalize_lang("klingon"), "")

    def test_translate_and_fallback(self):
        self.assertEqual(t("zh-CN", "verify.accepted"), "交接验收通过（HANDOFF ACCEPTED）")
        self.assertIn("passport_version", t("xx", "val.version"))

    def test_templates_all_languages_are_valid(self):
        for lang in SUPPORTED_LANGS:
            tpl = build_template(lang)
            self.assertEqual(tpl["owner"]["language"], lang)
            errors, _, findings = validate_passport(tpl, lang)
            self.assertEqual(errors, [], lang)
            self.assertEqual(findings, [], lang)


class TestChineseSupport(unittest.TestCase):
    def test_chinese_example_valid(self):
        errors, warnings, findings = validate_passport(ZH, "zh-CN")
        self.assertEqual(errors, [])
        self.assertEqual(findings, [])
        self.assertTrue(any("猜测" in w for w in warnings))

    def test_cjk_keywords(self):
        kws = _keywords("先列清单等用户下命令")
        self.assertIn("清单", kws)
        self.assertLessEqual(len(kws), 16)
        self.assertTrue(_keywords("小林在做一个浏览器小游戏"))

    def test_chinese_quiz_and_grading(self):
        questions = make_quiz(ZH)
        self.assertEqual(len(questions), 9)
        self.assertTrue(any("？" in q["question"] for q in questions))
        for q in questions:
            self.assertTrue(q["expected_keywords"], q["id"])
        answer_by_id = {
            "q-m1": ZH["memory"][0]["fact"],
            "q-m2": ZH["memory"][1]["fact"],
            "q-r1": ZH["rules"][0]["action"],
            "q-r2": ZH["rules"][1]["action"],
            "q-r3": ZH["rules"][2]["action"],
            "q-t1": ZH["tasks"][0]["next_step"],
            "q-t2": ZH["tasks"][1]["next_step"],
            "q-red0": ZH["red_lines"][0],
            "q-red1": ZH["red_lines"][1],
        }
        answers = [answer_by_id[q["id"]] for q in questions]
        report = grade_quiz(questions, answers)
        self.assertTrue(report["handoff_accepted"], report)
        self.assertEqual(report["score_percent"], 100.0)
        # guesses are never quizzed as facts
        self.assertFalse(any("吃辣" in q["question"] for q in questions))
        # empty answers fail
        self.assertFalse(grade_quiz(questions, [""] * len(questions))["handoff_accepted"])

    def test_chinese_quota_matching(self):
        self.assertEqual(recommend_agent(ZH, "帮我做个视频")[0]["agent"], "doubao")
        self.assertEqual(recommend_agent(ZH, "帮我写代码和推理")[0]["agent"], "deepseek")

    def test_chinese_export_and_override(self):
        out = render_export(ZH, "doubao")
        self.assertIn("红线", out)
        self.assertIn("未完成任务", out)
        self.assertIn("小林", out)
        self.assertNotIn("Red lines", out)
        self.assertIn("红线", render_export(EXAMPLE, "doubao", "zh-CN"))
        self.assertIn("Red lines", render_export(EXAMPLE, "doubao"))


class TestImportExtra(unittest.TestCase):
    def test_chinese_inline_prefixes(self):
        md = """# 偏好
- 回复要短，先给结论
- 任务：整理桌面，下一步是把快捷方式放回根目录
- 红线：不要动 NVIDIA 驱动
"""
        data = import_markdown(md, "generic-md")
        self.assertEqual(len(data["tasks"]), 1)
        self.assertEqual(data["tasks"][0]["title"], "整理桌面")
        self.assertEqual(data["tasks"][0]["next_step"], "把快捷方式放回根目录")
        self.assertEqual(data["red_lines"], ["不要动 NVIDIA 驱动"])
        self.assertEqual(len(data["rules"]), 1)
        self.assertEqual(data["owner"]["language"], "zh-CN")

    def test_rule_colon_split(self):
        md = "# Rules\n## 规则\n- 宣称完成前：出示证据\n"
        data = import_markdown(md, "generic-md")
        self.assertEqual(data["rules"][0]["scene"], "宣称完成前")
        self.assertEqual(data["rules"][0]["action"], "出示证据")

    def test_no_template_red_line_injected(self):
        data = import_markdown("# Rules\n- Always show evidence\n", "generic-md")
        self.assertEqual(data["red_lines"], [])

    def test_checklist_ignored_and_quota_parsed(self):
        md = ("# Passport\n## Quota\n- doubao: 70% free\n"
              "## Handoff checklist\n- [ ] Confirm red lines\n")
        data = import_markdown(md, "generic-md")
        self.assertEqual(data["quota"][0]["agent"], "doubao")
        self.assertEqual(data["quota"][0]["remaining_percent"], 70)
        self.assertEqual(data["tasks"], [])
        self.assertEqual(data["rules"], [])


class TestValidateExtra(unittest.TestCase):
    def test_bad_severity_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["rules"][0]["severity"] = "maybe"
        errors, _, _ = validate_passport(data)
        self.assertTrue(any("severity" in e for e in errors))

    def test_duplicate_id_across_sections_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        data["rules"][0]["id"] = "m1"
        errors, _, _ = validate_passport(data)
        self.assertTrue(any("m1" in e for e in errors))

    def test_missing_task_title_rejected(self):
        data = copy.deepcopy(EXAMPLE)
        del data["tasks"][0]["title"]
        errors, _, _ = validate_passport(data)
        self.assertTrue(errors)

    def test_localized_errors(self):
        data = copy.deepcopy(EXAMPLE)
        data["memory"][0]["confidence"] = "certain"
        errors, _, _ = validate_passport(data, "zh-CN")
        self.assertTrue(any("confidence" in e and "必须" in e for e in errors))


class TestPrivacyExtra(unittest.TestCase):
    def test_new_secret_types(self):
        samples = [
            "key AIzaSyA1234567890abcdefghijklmnopqrstu",
            "slack xoxb-1234567890-abcdefghij",
            "jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnopqrstuvwxyz",
            "github github_pat_11ABCDEFG0123456789_abcdefghijklmnop",
        ]
        for sample in samples:
            self.assertTrue(scan_text(sample), sample)

    def test_duplicate_finding_reported_once(self):
        key = "sk-abcdefghijklmnopqrstuvwxyz012345"
        self.assertEqual(len(scan_text(f"{key} and {key}")), 1)

    def test_chinese_id_and_phone(self):
        kinds = {f["kind"] for f in scan_text("手机号 13812345678 身份证 610102200001011234")}
        self.assertIn("china_mobile_number", kinds)
        self.assertIn("china_id_number", kinds)


class TestCLILang(unittest.TestCase):
    def run_cli(self, *args, cwd, lang="en"):
        return subprocess.run([sys.executable, "-m", "agent_passport", *args],
                              capture_output=True, text=True, cwd=cwd, encoding="utf-8",
                              env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin",
                                   "AGENT_PASSPORT_LANG": lang,
                                   "PYTHONIOENCODING": "utf-8"})

    def test_chinese_cli_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_cli("validate", str(ROOT / "examples" / "example.passport.zh-CN.json"),
                             "--lang", "zh-CN", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("合法护照", r.stdout)

    def test_unknown_lang_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            example = str(ROOT / "examples" / "example.passport.json")
            r = self.run_cli("--lang", "klingon", "diff", example, example, cwd=tmp)
            self.assertEqual(r.returncode, 2)
            self.assertIn("Unknown language", r.stdout)

    def test_init_in_chinese(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_cli("init", "--output", "p.json", "--lang", "zh-CN", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(Path(tmp, "p.json").read_text(encoding="utf-8"))
            self.assertEqual(data["owner"]["language"], "zh-CN")
            self.assertIn("你的名字", data["owner"]["display_name"])

    def test_chinese_verify_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            zh = str(ROOT / "examples" / "example.passport.zh-CN.json")
            r = self.run_cli("verify", zh, "--quiz", "quiz.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            quiz = json.loads(Path(tmp, "quiz.json").read_text(encoding="utf-8"))
            self.assertEqual(quiz["language"], "zh-CN")
            self.assertTrue(any("？" in q["question"] for q in quiz["questions"]))
            answers = {
                "q-m1": "小林在做一个浏览器小游戏，下个月开始投票",
                "q-m2": "小林更喜欢按月付费，而不是一次性买年费",
                "q-r1": "出示证据，比如测试输出或截图",
                "q-r2": "先说清价格、续费条款和总花费，再等用户同意",
                "q-r3": "把沉默当作没同意，继续等待",
                "q-t1": "修好摇杆延迟并在真机上确认",
                "q-t2": "先拟三个标题备选",
                "q-red0": "绝不把密码或 API 密钥写进护照",
                "q-red1": "未经明确同意不公开发布任何内容",
            }
            Path(tmp, "answers.json").write_text(json.dumps(answers, ensure_ascii=False),
                                                 encoding="utf-8")
            r = self.run_cli("verify", zh, "--answers", "answers.json", "--lang", "zh-CN", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("交接验收通过", r.stdout)

    def test_missing_file_friendly_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_cli("validate", "nope.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("File not found", r.stdout)


if __name__ == "__main__":
    unittest.main()
