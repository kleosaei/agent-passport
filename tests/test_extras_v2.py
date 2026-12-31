import copy
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent_passport import __version__
from agent_passport.cli import (TEMPLATE, _keywords, build_template,
                                grade_quiz, import_markdown, make_quiz,
                                merge_passports, recommend_agent, render_export,
                                validate_passport)
from agent_passport.diffmerge import diff_passports
from agent_passport.doctor import run_doctor
from agent_passport.exporter import REDACT_EXCLUDE
from agent_passport.i18n import (CATALOGS, SUPPORTED_LANGS, is_rtl, normalize_lang,
                                 privacy_label, t, unit)
from agent_passport.privacy import load_extra_patterns, scan_text
from agent_passport.quiz import grade_ordered, quiz_id
from agent_passport.schema import load_schema, schema_errors
from agent_passport.text import (guess_text_lang, match_keywords, strength_matches)

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = json.loads((ROOT / "examples" / "example.passport.json").read_text(encoding="utf-8"))
ZH = json.loads((ROOT / "examples" / "example.passport.zh-CN.json").read_text(encoding="utf-8"))


def run_cli(*args, cwd, lang="en", home=None, input_text=None, extra_env=None):
    env = {"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin",
           "AGENT_PASSPORT_LANG": lang, "PYTHONIOENCODING": "utf-8"}
    if home:
        env["AGENT_PASSPORT_HOME"] = str(home)
    if extra_env:
        env.update(extra_env)
    return subprocess.run([sys.executable, "-m", "agent_passport", *args],
                          capture_output=True, text=True, cwd=cwd, encoding="utf-8",
                          env=env, input=input_text)


class TestGradingStrictness(unittest.TestCase):
    def test_keywords_not_prefix_truncated(self):
        words = ["alphaone", "betaone", "gammaone", "deltaone", "epsilonone",
                 "zetaone", "etaone", "thetaone", "iotaone", "kappaone",
                 "lambdaone", "muone", "nuone", "xione", "omicrone", "piome",
                 "rhoone", "sigmaone", "tauone", "upsilonone", "phione",
                 "chione", "psione", "omegazeta"]
        kws = _keywords(" ".join(words))
        self.assertLessEqual(len(kws), 16)
        self.assertIn("alphaone", kws)
        self.assertIn("omegazeta", kws)

    def test_half_keywords_not_enough(self):
        q = {"id": "q-x", "type": "rule",
             "expected_keywords": ["alpha", "bravo", "charlie", "delta"]}
        report = grade_quiz([q], ["alpha"])
        self.assertEqual(report["passed"], 0)
        self.assertEqual(report["results"][0]["required"], 2)
        report = grade_quiz([q], ["alpha bravo"])
        self.assertEqual(report["passed"], 1)

    def test_strict_requires_three_quarters(self):
        q = {"id": "q-x", "type": "rule",
             "expected_keywords": ["alpha", "bravo", "charlie", "delta"]}
        self.assertEqual(grade_quiz([q], ["alpha bravo"])["passed"], 1)
        self.assertEqual(grade_quiz([q], ["alpha bravo"], min_ratio=0.75)["passed"], 0)
        self.assertEqual(grade_quiz([q], ["alpha bravo charlie"], min_ratio=0.75)["passed"], 1)

    def test_single_keyword_needs_that_keyword(self):
        q = {"id": "q-y", "type": "red_line", "expected_keywords": ["honesty"]}
        self.assertEqual(grade_quiz([q], ["honesty matters"])["passed"], 1)
        self.assertEqual(grade_quiz([q], ["something else"])["passed"], 0)

    def test_quiz_id_changes_with_questions(self):
        questions = make_quiz(EXAMPLE)
        qid = quiz_id(EXAMPLE, "en", questions)
        self.assertNotEqual(qid, quiz_id(EXAMPLE, "en", questions[:1]))
        self.assertEqual(qid, quiz_id(EXAMPLE, "en", questions))

    def test_quiz_id_binding_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp, "p.json")
            p.write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("verify", "p.json", "--quiz", "quiz.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            quiz = json.loads(Path(tmp, "quiz.json").read_text(encoding="utf-8"))
            self.assertTrue(quiz.get("quiz_id"))
            self.assertIn("quiz_id", quiz["instructions"])
            answers = {"quiz_id": "deadbeef0000", "answers": {"q-m1": "x"}}
            Path(tmp, "answers.json").write_text(json.dumps(answers), encoding="utf-8")
            r = run_cli("verify", "p.json", "--answers", "answers.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("quiz_id", r.stdout)
            r = run_cli("verify", "p.json", "--answers", "answers.json",
                        "--ignore-quiz-id", cwd=tmp)
            self.assertEqual(r.returncode, 1)  # answers were wrong; no mismatch message
            self.assertNotIn("quiz_id mismatch", r.stdout)


class TestMergeDiffSafety(unittest.TestCase):
    def _bad(self, tmp):
        bad = copy.deepcopy(EXAMPLE)
        bad["memory"][0]["confidence"] = "certain"
        Path(tmp, "bad.json").write_text(json.dumps(bad), encoding="utf-8")

    def test_merge_rejects_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            self._bad(tmp)
            r = run_cli("merge", "a.json", "bad.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Invalid passport", r.stdout)
            self.assertFalse(Path(tmp, "merged.passport.json").exists())

    def test_diff_rejects_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            self._bad(tmp)
            r = run_cli("diff", "a.json", "bad.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("Invalid passport", r.stdout)

    def test_merge_second_strategy_and_conflict_details(self):
        a = copy.deepcopy(EXAMPLE)
        b = copy.deepcopy(EXAMPLE)
        a["memory"][0]["fact"] = "first version fact"
        b["memory"][0]["fact"] = "second version fact"
        merged, conflicts = merge_passports(a, b, "first")
        self.assertEqual(merged["memory"][0]["fact"], "first version fact")
        self.assertTrue(any(c["kept"]["fact"] == "first version fact"
                            and c["dropped"]["fact"] == "second version fact" for c in conflicts))
        merged2, _ = merge_passports(a, b, "second")
        self.assertEqual(merged2["memory"][0]["fact"], "second version fact")

    def test_owner_preferences_and_lists_reported(self):
        a = copy.deepcopy(EXAMPLE)
        b = copy.deepcopy(EXAMPLE)
        b["owner"]["display_name"] = "Other Owner"
        b["preferences"]["tone"] = "grumpy"
        b["red_lines"].append("new red line")
        _, conflicts = merge_passports(a, b)
        sections = {c["section"] for c in conflicts}
        self.assertIn("owner", sections)
        self.assertIn("preferences", sections)
        self.assertIn("red_lines", sections)

    def test_merge_abort_and_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = copy.deepcopy(EXAMPLE)
            b = copy.deepcopy(EXAMPLE)
            a["memory"][0]["fact"] = "alpha fact"
            b["memory"][0]["fact"] = "beta fact"
            Path(tmp, "a.json").write_text(json.dumps(a), encoding="utf-8")
            Path(tmp, "b.json").write_text(json.dumps(b), encoding="utf-8")
            r = run_cli("merge", "a.json", "b.json", "--output", "out.json",
                        "--on-conflict", "abort", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("aborted", r.stdout)
            self.assertFalse(Path(tmp, "out.json").exists())
            r = run_cli("merge", "a.json", "b.json", "--output", "out.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("kept:", r.stdout)
            self.assertIn("dropped:", r.stdout)
            r = run_cli("merge", "a.json", "b.json", "--output", "out.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("already exists", r.stdout)
            r = run_cli("merge", "a.json", "b.json", "--output", "out.json", "--force", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)


class TestOverwriteProtection(unittest.TestCase):
    def test_export_import_need_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("export", "p.json", "--to", "claude", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(Path(tmp, "CLAUDE.md").exists())
            r = run_cli("export", "p.json", "--to", "claude", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("already exists", r.stdout)
            r = run_cli("export", "p.json", "--to", "claude", "--force", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)

            Path(tmp, "notes.md").write_text("# Notes\n- be brief\n", encoding="utf-8")
            r = run_cli("import", "notes.md", "--output", "imported.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = run_cli("import", "notes.md", "--output", "imported.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("already exists", r.stdout)

    def test_new_export_targets_default_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            for target, filename in (("gemini", "GEMINI.md"), ("cursor", ".cursorrules"),
                                     ("windsurf", ".windsurfrules")):
                r = run_cli("export", "p.json", "--to", target, cwd=tmp)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue(Path(tmp, filename).exists(), filename)
                self.assertIn("Agent Passport", Path(tmp, filename).read_text(encoding="utf-8"))


class TestPrivacyV2(unittest.TestCase):
    def kinds(self, text):
        return {f["kind"] for f in scan_text(text)}

    def test_chinese_assignments(self):
        self.assertIn("cn_password_assignment", self.kinds("登录密码：hunter2"))
        self.assertIn("cn_password_assignment", self.kinds("密码是hunter2"))
        self.assertIn("cn_secret_assignment", self.kinds("密钥：abc12345"))
        self.assertNotIn("cn_secret_assignment", self.kinds("绝不把密码或 API 密钥写进护照"))

    def test_pgp_private_key_block(self):
        self.assertIn("private_key_block", self.kinds("-----BEGIN PGP PRIVATE KEY BLOCK-----"))

    def test_credit_card_luhn(self):
        self.assertIn("credit_card_number", self.kinds("card 4111 1111 1111 1111"))
        self.assertNotIn("credit_card_number", self.kinds("order 1234567890123456"))

    def test_email_and_international_phone_and_aws_secret(self):
        self.assertIn("email_address", self.kinds("mail me: alex@example.com"))
        self.assertIn("international_phone_number", self.kinds("call +14155552671"))
        secret = "aws_secret_access_key = " + "A" * 40
        self.assertIn("aws_secret_key", self.kinds(secret))

    def test_extra_patterns_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = Path(tmp, "rules.txt")
            rules.write_text("# comment\nproject_code\tPROJECT-[A-Z]{4}\ncustom\n", encoding="utf-8")
            extra = load_extra_patterns(str(rules))
            kinds = {f["kind"] for f in scan_text("code PROJECT-OMEGA", extra)}
            self.assertIn("project_code", kinds)
            # CLI flag
            md = Path(tmp, "notes.md")
            md.write_text("# Rules\n- keep PROJECT-OMEGA secret\n", encoding="utf-8")
            r = run_cli("import", "notes.md", "--privacy-rules", str(rules), cwd=tmp)
            self.assertEqual(r.returncode, 2)
            self.assertIn("project_code", r.stdout)

    def test_all_privacy_kinds_have_labels(self):
        from agent_passport.privacy import PATTERNS
        kinds = [k for k, _, _ in PATTERNS] + ["custom"]
        for lang in SUPPORTED_LANGS:
            for kind in kinds:
                if kind == "custom":
                    continue
                self.assertNotEqual(privacy_label(lang, kind), kind, (lang, kind))
        self.assertNotEqual(privacy_label("en", "aws_secret_key"), "aws_secret_key")


class TestSchemaAlignment(unittest.TestCase):
    def test_valid_examples_pass_schema(self):
        self.assertTrue(load_schema())
        self.assertEqual(schema_errors(EXAMPLE), [])
        self.assertEqual(schema_errors(ZH), [])
        self.assertEqual(schema_errors(TEMPLATE), [])

    def test_schema_flags_what_validate_flags(self):
        cases = []
        d = copy.deepcopy(EXAMPLE); d["passport_version"] = "9.9"; cases.append(d)
        d = copy.deepcopy(EXAMPLE); d["owner"]["display_name"] = ""; cases.append(d)
        d = copy.deepcopy(EXAMPLE); d["quota"][0]["remaining_percent"] = 150; cases.append(d)
        d = copy.deepcopy(EXAMPLE); d["memory"][0]["confidence"] = "certain"; cases.append(d)
        d = copy.deepcopy(EXAMPLE); d["rules"] = "not-a-list"; cases.append(d)
        for data in cases:
            self.assertTrue(schema_errors(data))
            errors, _, _ = validate_passport(data)
            self.assertTrue(errors)

    def test_bundled_schema_matches_repo_schema(self):
        self.assertEqual((ROOT / "schema" / "passport.schema.json").read_text(encoding="utf-8"),
                         (ROOT / "agent_passport" / "passport.schema.json").read_text(encoding="utf-8"))

    def test_expires_and_due_are_validated_as_warnings(self):
        data = copy.deepcopy(EXAMPLE)
        data["memory"][0]["expires"] = "2020-01-01"
        data["tasks"][0]["due"] = "2020-01-01"
        errors, warnings, _ = validate_passport(data, "en",
                                                today=datetime.date(2026, 1, 1))
        self.assertEqual(errors, [])
        self.assertTrue(any("expired" in w for w in warnings))
        self.assertTrue(any("due" in w for w in warnings))


class TestLanguageEdgeCases(unittest.TestCase):
    def test_traditional_answer_matches_simplified_keywords(self):
        kws = _keywords("先列出计划再开始执行")
        hits = match_keywords(kws, "先列出計劃再開始執行")
        self.assertGreaterEqual(len(hits), max(2, (len(kws) + 1) // 2))

    def test_diacritics_folding(self):
        self.assertTrue(strength_matches("música", "Necesito musica para el video"))
        self.assertTrue(strength_matches("café", "un cafe por favor"))

    def test_korean_particle_stripping(self):
        kws = _keywords("코딩을 잘한다")
        self.assertIn("코딩", kws)
        self.assertTrue(strength_matches("코딩", "코딩을 도와줘"))

    def test_japanese_stop_bigrams(self):
        kws = _keywords("本を読むときは静かにする")
        self.assertNotIn("とき", kws)
        self.assertNotIn("する", kws)

    def test_script_detection(self):
        self.assertEqual(guess_text_lang("我們這個國家說時為與來對會"), "zh-TW")
        self.assertEqual(guess_text_lang("今天我们讨论项目安排"), "zh-CN")
        self.assertEqual(guess_text_lang("これは日本語の文章です"), "ja")
        self.assertEqual(guess_text_lang("이것은 한국어 문장입니다"), "ko")

    def test_new_languages_and_rtl(self):
        self.assertEqual(normalize_lang("pt-BR"), "pt")
        self.assertEqual(normalize_lang("it"), "it")
        self.assertEqual(normalize_lang("vi-VN"), "vi")
        self.assertEqual(normalize_lang("th"), "th")
        self.assertEqual(normalize_lang("ar-SA"), "ar")
        self.assertEqual(normalize_lang("iw_IL"), "he")
        self.assertTrue(is_rtl("ar"))
        self.assertTrue(is_rtl("he"))
        self.assertFalse(is_rtl("en"))
        for lang in ("pt", "it", "vi", "th", "ar", "he"):
            self.assertNotEqual(t(lang, "cmd.add"), "cmd.add")
            self.assertEqual(set(CATALOGS[lang]), set(CATALOGS["en"]))
            self.assertEqual(validate_passport(build_template(lang))[0], [], lang)

    def test_english_plurals_and_russian_forms(self):
        self.assertEqual(unit("en", "memory", 1), "memory")
        self.assertEqual(unit("en", "memory", 3), "memories")
        self.assertEqual(unit("en", "rules", 1), "rule")
        self.assertEqual(unit("ru", "tasks", 1), "задача")
        self.assertEqual(unit("ru", "tasks", 2), "задачи")
        self.assertEqual(unit("ru", "tasks", 5), "задач")


class TestImportV2(unittest.TestCase):
    def test_front_matter_ordered_nested_continuation_codeblock(self):
        md = """---
name: 小明
language: zh-CN
tone: 直接
---
# 任务
1. 完成报告
   - 补充附录
2. 另一个任务
   继续说明文字
```
- 不该导入
```
# 规则
- 规则：先列出计划
"""
        data = import_markdown(md, "generic-md")
        self.assertEqual(data["owner"]["display_name"], "小明")
        self.assertEqual(data["owner"]["language"], "zh-CN")
        self.assertEqual(data["preferences"]["tone"], "直接")
        self.assertEqual(len(data["tasks"]), 2)
        self.assertIn("补充附录", data["tasks"][0]["title"])
        self.assertIn("继续说明文字", data["tasks"][1]["title"])
        self.assertEqual(len(data["rules"]), 1)
        rule = data["rules"][0]
        self.assertEqual(rule["scene"], "规则")
        self.assertEqual(rule["action"], "先列出计划")
        self.assertNotEqual(rule["evidence"], "show proof")
        self.assertNotIn("不该导入", json.dumps(data, ensure_ascii=False))

    def test_bullet_continuation_and_ordered_tasks(self):
        md = "# Tasks\n- first task\n  wrapped detail\n3. third task\n"
        data = import_markdown(md, "generic-md")
        self.assertEqual(len(data["tasks"]), 2)
        self.assertIn("wrapped detail", data["tasks"][0]["title"])


class TestQuotaExpiry(unittest.TestCase):
    def test_expired_quota_treated_as_zero(self):
        data = {"quota": [
            {"agent": "old", "remaining_percent": 100, "cost_tier": "free",
             "reset_at": "2020-01-01", "plan": "pro"},
            {"agent": "fresh", "remaining_percent": 40, "cost_tier": "cheap",
             "reset_at": "2099-01-01", "plan": "free"},
        ]}
        ranked = recommend_agent(data, "", today=datetime.date(2026, 1, 1))
        by = {r["agent"]: r for r in ranked}
        self.assertTrue(by["old"]["expired"])
        self.assertFalse(by["fresh"]["expired"])
        self.assertEqual(ranked[0]["agent"], "fresh")
        self.assertEqual(by["fresh"]["plan"], "free")

    def test_cli_shows_expired(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = copy.deepcopy(EXAMPLE)
            data["quota"][0]["reset_at"] = "2020-01-01"
            Path(tmp, "p.json").write_text(json.dumps(data), encoding="utf-8")
            r = run_cli("quota", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("expired", r.stdout)


class TestExportV2(unittest.TestCase):
    def test_redact_drops_memory_and_skills(self):
        out = render_export(EXAMPLE, "generic", "en", exclude=REDACT_EXCLUDE)
        for m in EXAMPLE["memory"]:
            self.assertNotIn(m["fact"], out)
        for r in EXAMPLE["rules"]:
            self.assertIn(r["action"], out)
        for line in EXAMPLE["red_lines"]:
            self.assertIn(line, out)

    def test_max_chars_budget(self):
        for limit in (300, 500, 900):
            out = render_export(EXAMPLE, "generic", "en", max_chars=limit)
            self.assertLessEqual(len(out), limit)

    def test_exclude_sections_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("export", "p.json", "--exclude", "memory,rules",
                        "--output", "x.md", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            text = Path(tmp, "x.md").read_text(encoding="utf-8")
            self.assertNotIn("## Memory", text)
            self.assertNotIn("## Rules", text)
            self.assertIn("## Red lines", text)
            r = run_cli("export", "p.json", "--redact", "--output", "red.md", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)


class TestWriteCommandsAndSnapshots(unittest.TestCase):
    def test_add_done_snapshot_restore_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp, "p.json")
            p.write_text(json.dumps(EXAMPLE, indent=2), encoding="utf-8")
            original_memories = len(EXAMPLE["memory"])
            r = run_cli("add", "memory", "新事实：用户喜欢直接给结论", "--confidence", "verified",
                        "--file", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Added memory", r.stdout)
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(len(data["memory"]), original_memories + 1)
            self.assertEqual(data["memory"][-1]["fact"], "新事实：用户喜欢直接给结论")
            self.assertTrue(Path(str(p) + ".snapshots").is_dir())

            r = run_cli("add", "rule", "宣称完成前", "出示证据", "--file", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = run_cli("add", "task", "写测试", "--next", "先跑现有用例", "--file", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = run_cli("add", "redline", "不编造引用", "--file", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = run_cli("add", "quota", "doubao", "70", "--tier", "cheap",
                        "--file", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(p.read_text(encoding="utf-8"))
            doubao = next(q for q in data["quota"] if q["agent"] == "doubao")
            self.assertEqual(doubao["remaining_percent"], 70)
            self.assertEqual(doubao["cost_tier"], "cheap")

            r = run_cli("done", "t1", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("done", r.stdout)
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(data["tasks"][0]["status"], "done")
            r = run_cli("done", "nope", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("not found", r.stdout)

            r = run_cli("log", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("Snapshots", r.stdout)
            snaps = sorted(Path(str(p) + ".snapshots").glob("*.json"))
            self.assertGreaterEqual(len(snaps), 4)
            r = run_cli("restore", "latest", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("Restored", r.stdout)
            r = run_cli("restore", "missing.json", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("not found", r.stdout)

    def test_add_refuses_privacy_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("add", "memory", "密码：hunter2", "--file", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(json.loads(Path(tmp, "p.json").read_text())["memory"][-1], EXAMPLE["memory"][-1])


class TestDoctorAndProfiles(unittest.TestCase):
    def test_doctor_ok_and_stale_and_privacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("doctor", "p.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Doctor", r.stdout)
            data = copy.deepcopy(EXAMPLE)
            data["memory"].append({"id": "mold", "fact": "still unconfirmed", "confidence": "unconfirmed",
                                   "source": "user", "date": "2020-01-01"})
            data["quota"][0]["reset_at"] = "2020-01-01"
            Path(tmp, "stale.json").write_text(json.dumps(data), encoding="utf-8")
            r = run_cli("doctor", "stale.json", "--json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            report = json.loads(r.stdout)
            self.assertTrue(report["ok"])
            self.assertTrue(any("days old" in w for w in report["warnings"]))
            self.assertTrue(any("expired" in w for w in report["warnings"]))
            bad = copy.deepcopy(EXAMPLE)
            bad["memory"][0]["fact"] = "key sk-abcdefghijklmnopqrstuvwxyz012345"
            Path(tmp, "bad.json").write_text(json.dumps(bad), encoding="utf-8")
            r = run_cli("doctor", "bad.json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            r = run_cli("doctor", "bad.json", "--json", cwd=tmp)
            self.assertEqual(r.returncode, 1)
            self.assertFalse(json.loads(r.stdout)["ok"])

    def test_profiles_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp, "home")
            r = run_cli("profile", "list", cwd=tmp, home=home)
            self.assertEqual(r.returncode, 0)
            self.assertIn("No profiles", r.stdout)
            r = run_cli("profile", "create", "work", "--lang", "zh-CN", cwd=tmp, home=home)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("work", r.stdout)
            r = run_cli("profile", "create", "work", cwd=tmp, home=home)
            self.assertEqual(r.returncode, 1)
            r = run_cli("profile", "list", cwd=tmp, home=home)
            self.assertIn("work", r.stdout)
            r = run_cli("profile", "use", "work", cwd=tmp, home=home)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = run_cli("profile", "current", cwd=tmp, home=home)
            self.assertIn("work", r.stdout)
            r = run_cli("profile", "use", "missing", cwd=tmp, home=home)
            self.assertEqual(r.returncode, 1)
            # active profile is used when no file is given
            r = run_cli("validate", cwd=tmp, home=home, lang="en")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            active = home / "profiles" / "work.passport.json"
            self.assertEqual(json.loads(active.read_text(encoding="utf-8"))["owner"]["language"], "zh-CN")


class TestVerifyV2AndJsonAndMcp(unittest.TestCase):
    def test_json_validate_and_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("validate", "p.json", "--json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            payload = json.loads(r.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["errors"], [])
            r = run_cli("--version", cwd=tmp)
            self.assertEqual(r.returncode, 0)
            self.assertIn(f"Agent Passport {__version__}", r.stdout)

    def test_full_verify_with_quiz_id_and_strict_and_judge(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "p.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
            r = run_cli("verify", "p.json", "--quiz", "quiz.json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            quiz = json.loads(Path(tmp, "quiz.json").read_text(encoding="utf-8"))
            questions = make_quiz(EXAMPLE, "en")
            answers = {"quiz_id": quiz["quiz_id"],
                       "answers": {q["id"]: " ".join(q["expected_keywords"]) for q in questions}}
            Path(tmp, "answers.json").write_text(json.dumps(answers), encoding="utf-8")
            r = run_cli("verify", "p.json", "--answers", "answers.json", "--json", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            payload = json.loads(r.stdout)
            self.assertTrue(payload["accepted"])
            self.assertEqual(payload["report"]["quiz_id"], quiz["quiz_id"])
            # fewer than half of the keywords on one question now fails
            first = questions[0]
            n_kws = len(first["expected_keywords"])
            need = 1 if n_kws <= 1 else max(2, (n_kws + 1) // 2)
            half = " ".join(first["expected_keywords"][:need - 1]) or "unrelated answer"
            answers["answers"][first["id"]] = half
            Path(tmp, "half.json").write_text(json.dumps(answers), encoding="utf-8")
            r = run_cli("verify", "p.json", "--answers", "half.json", "--json", cwd=tmp)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertFalse(json.loads(r.stdout)["accepted"])

            judge = Path(tmp, "judge.py")
            judge.write_text("import json,sys\njson.load(sys.stdin)\n"
                             "print(json.dumps({'accepted': True, 'passed': 1, 'total': 1,"
                             " 'results': [{'id': 'x', 'passed': True}]}))\n",
                             encoding="utf-8")
            cmd = f'"{sys.executable}" "{judge}"'
            r = run_cli("verify", "p.json", "--answers", "half.json", "--judge-cmd", cmd,
                        cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"judge": "external"', r.stdout)
            self.assertIn("HANDOFF ACCEPTED", r.stdout)

    def test_mcp_server_stdio(self):
        with tempfile.TemporaryDirectory() as tmp:
            messages = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "passport_quiz", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "passport_get", "arguments": {}}},
            ]
            payload = "\n".join(json.dumps(m) for m in messages) + "\n"
            r = run_cli("mcp", str(ROOT / "examples" / "example.passport.json"),
                        cwd=tmp, input_text=payload)
            self.assertEqual(r.returncode, 0, r.stderr)
            lines = [json.loads(x) for x in r.stdout.strip().splitlines()]
            self.assertEqual(len(lines), 4)
            self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "agent-passport")
            names = [t_["name"] for t_ in lines[1]["result"]["tools"]]
            self.assertIn("passport_quiz", names)
            self.assertIn("passport_grade", names)
            quiz = json.loads(lines[2]["result"]["content"][0]["text"])
            self.assertTrue(quiz["quiz_id"])
            passport = json.loads(lines[3]["result"]["content"][0]["text"])
            self.assertEqual(passport["owner"]["display_name"], EXAMPLE["owner"]["display_name"])


if __name__ == "__main__":
    unittest.main()
