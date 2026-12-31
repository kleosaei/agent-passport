"""Agent Passport CLI (stdlib only).

Commands: init, validate, export, import, quota, verify, diff, merge, add,
done, doctor, log, restore, profile, mcp, gui. Multi-language: see i18n.py.
"""
import argparse
import datetime
import json
import os
import sys
from pathlib import Path

from . import __version__
from . import mcp as mcp_server
from .diffmerge import diff_passports, format_conflict, item_key, merge_passports
from .doctor import run_doctor
from .exporter import (HEADER_NAMES, REDACT_EXCLUDE, TARGETS, default_output_name,
                       render_export)
from .i18n import (SUPPORTED_LANGS, normalize_lang, privacy_label, resolve_content_lang,
                   resolve_ui_lang, t, unit)
from .importer import import_markdown
from .privacy import load_extra_patterns, scan_obj, scan_text
from .quiz import (_default_content_lang, _clip, answers_from_payload, grade_ordered,
                   grade_quiz, grade_with_external_judge, make_quiz, quiz_id)
from .quota import recommend_agent
from .store import (current_profile, list_snapshots, load_passport_file, profile_path,
                    profiles_dir, read_text_file, resolve_target, restore_snapshot,
                    save_json, set_current_profile, take_snapshot, valid_profile_name,
                    write_text)
from .template import build_template
from .text import (cjk_bigrams as _cjk_bigrams, compact_text as _compact,
                   guess_text_lang as _guess_text_lang, has_cjk as _has_cjk,
                   keywords as _keywords, match_keywords as _match_keywords,
                   normalize_text as _normalize_text, strength_matches as _strength_matches,
                   word_tokens as _word_tokens)
from .validate import (CONFIDENCE, COST_PENALTY, SEVERITY, TASK_STATUS,
                       validate_passport)

TEMPLATE = build_template("en")
IMPORT_SOURCES = ["claude-md", "agents-md", "generic-md"]


def load_passport(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_text(path, lang="en"):
    return read_text_file(path, lang)


def _load_passport(path, lang="en"):
    return load_passport_file(path, lang)


def _emit_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _fail(ui_lang, json_mode, msg, code=1, **extra):
    if json_mode:
        payload = {"ok": False, "error": msg}
        payload.update(extra)
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(msg)
    return code


def _blocked(findings, lang="en", json_mode=False):
    if json_mode:
        print(json.dumps({"ok": False, "blocked": True, "findings": findings}, ensure_ascii=False))
        return 2
    print(t(lang, "blocked.title"))
    for f in findings:
        print(t(lang, "blocked.item", kind=privacy_label(lang, f["kind"]), preview=f["preview"]))
    return 2


def _validation_units(data, lang):
    quota_n = len(data.get("quota", []) or [])
    return {
        "u_memory": unit(lang, "memory", len(data.get("memory", []) or [])),
        "u_rules": unit(lang, "rules", len(data.get("rules", []) or [])),
        "u_tasks": unit(lang, "tasks", len(data.get("tasks", []) or [])),
        "u_quota": unit(lang, "quota", quota_n),
        "u_redlines": unit(lang, "red_lines", len(data.get("red_lines", []) or [])),
    }


def _next_id(items, prefix):
    used = set()
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            used.add(item["id"])
    n = len(used) + 1
    while f"{prefix}{n}" in used:
        n += 1
    return f"{prefix}{n}"


def _today_iso():
    return datetime.date.today().isoformat()


def _load_valid(path, ui_lang, json_mode, extra):
    """Load + validate a passport. Returns (data, code) where code 0 means OK."""
    data, err = load_passport_file(path, ui_lang)
    if err:
        return None, _fail(ui_lang, json_mode, err)
    errors, warnings, findings = validate_passport(data, ui_lang, extra_patterns=extra)
    if findings:
        return None, _blocked(findings, ui_lang, json_mode)
    if not isinstance(data, dict) or errors:
        return None, _fail(ui_lang, json_mode, t(ui_lang, "validate.invalid", errors="; ".join(errors)))
    return (data, warnings), 0


def main(argv=None):
    base_lang = resolve_ui_lang()
    parser = argparse.ArgumentParser(prog="passport", description=t(base_lang, "app.description"))
    parser.add_argument("--lang", metavar="LANG", default=None, help=t(base_lang, "arg.lang"))
    parser.add_argument("--json", dest="json", action="store_true", help="machine-readable JSON output")
    parser.add_argument("--privacy-rules", dest="privacy_rules", default=None,
                        help="extra privacy patterns file (JSON list or kind<TAB>regex lines)")
    parser.add_argument("--version", action="version", version=f"Agent Passport {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def new_parser(name):
        p = sub.add_parser(name, help=t(base_lang, "cmd." + name),
                           description=t(base_lang, "cmd." + name))
        p.add_argument("--lang", dest="lang", default=argparse.SUPPRESS,
                       metavar="LANG", help=t(base_lang, "arg.lang"))
        p.add_argument("--json", dest="json", action="store_true", default=argparse.SUPPRESS)
        p.add_argument("--privacy-rules", dest="privacy_rules", default=argparse.SUPPRESS)
        return p

    # --- standard commands -------------------------------------------------
    p = new_parser("init")
    p.add_argument("--output", default="passport.json", help=t(base_lang, "arg.output"))
    p.add_argument("--force", action="store_true", help=t(base_lang, "arg.force"))

    p = new_parser("validate")
    p.add_argument("file", nargs="?", default=None)

    p = new_parser("export")
    p.add_argument("file", nargs="?", default=None)
    p.add_argument("--to", choices=TARGETS, default="generic", help=t(base_lang, "arg.to"))
    p.add_argument("--output", default="", help=t(base_lang, "arg.output"))
    p.add_argument("--force", action="store_true", help=t(base_lang, "arg.force"))
    p.add_argument("--redact", action="store_true", help="drop memory/skills/rejected before export")
    p.add_argument("--exclude", default="", help="comma separated sections to drop (memory,rules,red_lines,skills,tasks,rejected,checklist)")
    p.add_argument("--max-chars", type=int, default=0, dest="max_chars",
                   help="trim the pack to at most N characters")

    p = new_parser("import")
    p.add_argument("file")
    p.add_argument("--from", dest="source", choices=IMPORT_SOURCES, default="generic-md",
                   help=t(base_lang, "arg.source"))
    p.add_argument("--output", default="passport.json", help=t(base_lang, "arg.output"))
    p.add_argument("--force", action="store_true", help=t(base_lang, "arg.force"))

    p = new_parser("quota")
    p.add_argument("file", nargs="?", default=None)
    p.add_argument("--task", default="", help=t(base_lang, "arg.task"))

    p = new_parser("verify")
    p.add_argument("file", nargs="?", default=None)
    p.add_argument("--quiz", default="", help=t(base_lang, "arg.quiz"))
    p.add_argument("--answers", default="", help=t(base_lang, "arg.answers"))
    p.add_argument("--strict", action="store_true", help="require 75% keyword coverage instead of 50%")
    p.add_argument("--ignore-quiz-id", action="store_true", dest="ignore_quiz_id")
    p.add_argument("--judge-cmd", default="", dest="judge_cmd",
                   help="external judge command: receives JSON on stdin and prints JSON verdict")

    p = new_parser("diff")
    p.add_argument("a")
    p.add_argument("b")

    p = new_parser("merge")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--output", default="merged.passport.json", help=t(base_lang, "arg.output"))
    p.add_argument("--force", action="store_true", help=t(base_lang, "arg.force"))
    p.add_argument("--on-conflict", dest="on_conflict", choices=["first", "second", "abort"],
                   default="first")

    p = new_parser("done")
    p.add_argument("task_id")
    p.add_argument("file", nargs="?", default=None)
    p.add_argument("--status", choices=sorted(TASK_STATUS), default="done")
    p.add_argument("--next", dest="next_step", default=None)

    p = new_parser("doctor")
    p.add_argument("file", nargs="?", default=None)
    p.add_argument("--stale-days", dest="stale_days", type=int, default=30)

    p = new_parser("log")
    p.add_argument("file", nargs="?", default=None)

    p = new_parser("restore")
    p.add_argument("snapshot")
    p.add_argument("file", nargs="?", default=None)

    # --- add (nested kinds) ------------------------------------------------
    p = new_parser("add")
    p.add_argument("-f", "--file", dest="file", default=None)
    add_sub = p.add_subparsers(dest="kind", required=True)

    def add_nested(name):
        np = add_sub.add_parser(name)
        np.add_argument("-f", "--file", dest="file", default=argparse.SUPPRESS)
        np.add_argument("--lang", dest="lang", default=argparse.SUPPRESS, metavar="LANG")
        np.add_argument("--json", dest="json", action="store_true", default=argparse.SUPPRESS)
        np.add_argument("--privacy-rules", dest="privacy_rules", default=argparse.SUPPRESS)
        return np

    np = add_nested("memory")
    np.add_argument("fact")
    np.add_argument("--confidence", choices=sorted(CONFIDENCE), default="unconfirmed")
    np.add_argument("--source", default="user")
    np.add_argument("--date", default="")
    np.add_argument("--expires", default="")
    np = add_nested("rule")
    np.add_argument("scene")
    np.add_argument("action")
    np.add_argument("--evidence", default="")
    np.add_argument("--severity", choices=sorted(SEVERITY), default="must")
    np = add_nested("task")
    np.add_argument("title")
    np.add_argument("--next", dest="next_step", default="")
    np.add_argument("--status", choices=["todo", "doing"], default="todo")
    np.add_argument("--due", default="")
    np = add_nested("redline")
    np.add_argument("text")
    np = add_nested("rejected")
    np.add_argument("idea")
    np.add_argument("--reason", default="")
    np = add_nested("skill")
    np.add_argument("name")
    np.add_argument("purpose")
    np.add_argument("--trigger", default="")
    np.add_argument("--path", default="")
    np = add_nested("quota")
    np.add_argument("agent")
    np.add_argument("percent", type=float)
    np.add_argument("--tier", choices=sorted(COST_PENALTY), default=None)
    np.add_argument("--plan", default=None)
    np.add_argument("--strengths", default=None)
    np.add_argument("--reset", dest="reset_at", default=None)

    # --- profiles ----------------------------------------------------------
    p = new_parser("profile")
    psub = p.add_subparsers(dest="profile_action", required=True)
    psub.add_parser("list")
    p_create = psub.add_parser("create")
    p_create.add_argument("name")
    p_create.add_argument("--lang", dest="profile_lang", default=None)
    p_create.add_argument("--from", dest="source", default=None)
    p_use = psub.add_parser("use")
    p_use.add_argument("name")
    psub.add_parser("current")

    # --- desktop GUI -------------------------------------------------------
    p = new_parser("gui")
    p.add_argument("--no-window", action="store_true", dest="no_window",
                   help="serve on localhost only and print the URL (no browser window)")
    p.add_argument("--port", type=int, default=0, help="localhost port (0 = auto)")
    p.add_argument("--browser", choices=["auto", "edge", "chrome", "default"], default="auto",
                   help="app window host (auto prefers Edge/Chrome app mode)")

    # --- MCP ---------------------------------------------------------------
    p = new_parser("mcp")
    p.add_argument("file", nargs="?", default=None)

    args = parser.parse_args(argv)
    if args.lang is not None and not normalize_lang(args.lang):
        bad_lang = resolve_ui_lang()
        print(t(bad_lang, "err.unknown_lang", lang=args.lang, supported=", ".join(SUPPORTED_LANGS)))
        return 2
    ui_lang = resolve_ui_lang(args.lang)
    json_mode = bool(getattr(args, "json", False))
    extra_patterns = load_extra_patterns(getattr(args, "privacy_rules", None))

    if args.cmd == "gui":
        from .launcher import run_gui
        return run_gui(no_window=bool(args.no_window), port=args.port,
                       browser=None if args.browser == "auto" else args.browser)

    if args.cmd == "init":
        out = Path(args.output)
        if out.exists() and not args.force:
            return _fail(ui_lang, json_mode, t(ui_lang, "init.exists", path=out))
        if out.exists():
            take_snapshot(out)
        tpl_lang = resolve_content_lang(args.lang)
        save_json(out, build_template(tpl_lang))
        if json_mode:
            _emit_json({"ok": True, "path": str(out), "language": tpl_lang})
        else:
            print(t(ui_lang, "init.created", path=out))
        return 0

    if args.cmd == "import":
        try:
            text, err = _read_text(args.file, ui_lang)
        except FileNotFoundError:
            return _fail(ui_lang, json_mode, t(ui_lang, "err.not_found", path=args.file))
        if err:
            return _fail(ui_lang, json_mode, err)
        findings = scan_text(text, extra_patterns)
        if findings:
            return _blocked(findings, ui_lang, json_mode)
        data = import_markdown(text, args.source)
        out = Path(args.output)
        if out.exists() and not args.force:
            return _fail(ui_lang, json_mode, t(ui_lang, "init.exists", path=out))
        if out.exists():
            take_snapshot(out)
        save_json(out, data)
        if json_mode:
            _emit_json({"ok": True, "output": str(out), "rules": len(data["rules"]),
                        "memory": len(data["memory"]), "tasks": len(data["tasks"]),
                        "red_lines": len(data["red_lines"])})
        else:
            counts = {"rules": len(data["rules"]), "memory": len(data["memory"]),
                      "tasks": len(data["tasks"]), "red_lines": len(data["red_lines"])}
            counts.update(_validation_units(data, ui_lang))
            print(t(ui_lang, "import.done", src=args.file, dst=str(out), **counts))
        return 0

    if args.cmd == "diff":
        loaded = []
        for path in (args.a, args.b):
            res, code = _load_valid(path, ui_lang, json_mode, extra_patterns)
            if code:
                return code
            loaded.append(res[0])
        changes = diff_passports(loaded[0], loaded[1], ui_lang)
        if json_mode:
            _emit_json({"ok": True, "changes": changes})
        else:
            print("\n".join(changes) if changes else t(ui_lang, "diff.none"))
        return 0

    if args.cmd == "merge":
        loaded = []
        for path in (args.a, args.b):
            res, code = _load_valid(path, ui_lang, json_mode, extra_patterns)
            if code:
                return code
            loaded.append(res[0])
        strategy = "first" if args.on_conflict == "abort" else args.on_conflict
        merged, conflicts = merge_passports(loaded[0], loaded[1], strategy)
        if conflicts and args.on_conflict == "abort":
            msg = t(ui_lang, "merge.aborted", conflicts=len(conflicts))
            if json_mode:
                print(json.dumps({"ok": False, "error": msg, "conflicts": conflicts}, ensure_ascii=False))
            else:
                print(msg)
                for c in conflicts:
                    print(format_conflict(c, ui_lang))
            return 1
        errors, _warnings, findings = validate_passport(merged, ui_lang, extra_patterns=extra_patterns)
        if findings:
            return _blocked(findings, ui_lang, json_mode)
        if errors:
            return _fail(ui_lang, json_mode, t(ui_lang, "validate.invalid", errors="; ".join(errors)))
        out = Path(args.output)
        if out.exists() and not args.force:
            return _fail(ui_lang, json_mode, t(ui_lang, "init.exists", path=out))
        if out.exists():
            take_snapshot(out)
        save_json(out, merged)
        if json_mode:
            _emit_json({"ok": True, "output": str(out), "conflicts": conflicts})
        else:
            print(t(ui_lang, "merge.done", path=str(out), conflicts=len(conflicts)))
            for c in conflicts:
                print(format_conflict(c, ui_lang))
        return 0

    if args.cmd == "profile":
        action = args.profile_action
        if action == "create":
            if not valid_profile_name(args.name):
                return _fail(ui_lang, json_mode, t(ui_lang, "profile.not_found", name=args.name))
            target = profile_path(args.name)
            if target.exists():
                return _fail(ui_lang, json_mode, t(ui_lang, "init.exists", path=target))
            if args.source:
                data, err = load_passport_file(args.source, ui_lang)
                if err:
                    return _fail(ui_lang, json_mode, err)
                errors, _w, findings = validate_passport(data, ui_lang, extra_patterns=extra_patterns)
                if findings:
                    return _blocked(findings, ui_lang, json_mode)
                if errors:
                    return _fail(ui_lang, json_mode,
                                 t(ui_lang, "validate.invalid", errors="; ".join(errors)))
            else:
                data = build_template(resolve_content_lang(args.profile_lang))
            save_json(target, data)
            if json_mode:
                _emit_json({"ok": True, "profile": args.name, "path": str(target)})
            else:
                print(t(ui_lang, "profile.created", name=args.name, path=target))
            return 0
        if action == "use":
            target = profile_path(args.name)
            if not valid_profile_name(args.name) or not target.is_file():
                return _fail(ui_lang, json_mode, t(ui_lang, "profile.not_found", name=args.name))
            set_current_profile(args.name)
            if json_mode:
                _emit_json({"ok": True, "profile": args.name, "path": str(target)})
            else:
                print(t(ui_lang, "profile.used", name=args.name))
            return 0
        if action == "current":
            name = current_profile()
            if name:
                if json_mode:
                    _emit_json({"ok": True, "profile": name, "path": str(profile_path(name))})
                else:
                    print(t(ui_lang, "profile.current", name=name, path=profile_path(name)))
            else:
                if json_mode:
                    _emit_json({"profile": ""})
                else:
                    print(t(ui_lang, "profile.none"))
            return 0
        # list
        names = []
        directory = profiles_dir()
        if directory.is_dir():
            for f in sorted(directory.glob("*.passport.json")):
                names.append(f.name[:-len(".passport.json")])
        current = current_profile()
        if json_mode:
            _emit_json({"profiles": names, "current": current})
        elif not names:
            print(t(ui_lang, "profile.empty"))
        else:
            print(t(ui_lang, "profile.list_title"))
            for name in names:
                marker = " *" if name == current else ""
                print(f"  {name}{marker}")
        return 0

    if args.cmd == "mcp":
        path = resolve_target(args.file)
        if not path.is_file():
            print(t(ui_lang, "err.not_found", path=path), file=sys.stderr)
            return 1
        mcp_server.serve(path)
        return 0

    if args.cmd == "add":
        path = resolve_target(args.file)
        res, code = _load_valid(path, ui_lang, json_mode, extra_patterns)
        if code:
            return code
        data = res[0]
        content_lang = resolve_content_lang(args.lang, (data.get("owner") or {}).get("language"))
        kind = args.kind
        ident = kind
        if kind == "memory":
            ident = _next_id(data.get("memory", []), "m")
            entry = {"id": ident, "fact": args.fact, "confidence": args.confidence,
                     "source": args.source or "user", "date": args.date or _today_iso()}
            if args.expires:
                entry["expires"] = args.expires
            data.setdefault("memory", []).append(entry)
        elif kind == "rule":
            ident = _next_id(data.get("rules", []), "r")
            data.setdefault("rules", []).append({
                "id": ident, "scene": args.scene, "action": args.action,
                "evidence": args.evidence or t(content_lang, "export.evidence_default"),
                "severity": args.severity})
        elif kind == "task":
            ident = _next_id(data.get("tasks", []), "t")
            entry = {"id": ident, "title": args.title, "status": args.status,
                     "next_step": args.next_step}
            if args.due:
                entry["due"] = args.due
            data.setdefault("tasks", []).append(entry)
        elif kind == "redline":
            data.setdefault("red_lines", []).append(args.text)
            ident = str(len(data["red_lines"]))
        elif kind == "rejected":
            data.setdefault("rejected", []).append({
                "idea": args.idea, "reason": args.reason, "date": _today_iso()})
            ident = str(len(data["rejected"]))
        elif kind == "skill":
            data.setdefault("skills", []).append({
                "name": args.name, "purpose": args.purpose,
                "trigger": args.trigger, "path": args.path})
            ident = args.name
        elif kind == "quota":
            percent = args.percent
            if float(percent).is_integer():
                percent = int(percent)
            quotas = data.setdefault("quota", [])
            existing = next((q for q in quotas if isinstance(q, dict)
                             and q.get("agent") == args.agent), None)
            if existing is None:
                entry = {"agent": args.agent, "plan": args.plan or "",
                         "remaining_percent": percent, "reset_at": args.reset_at or "",
                         "cost_tier": args.tier or "free",
                         "strengths": [s.strip() for s in (args.strengths or "").split(",") if s.strip()]}
                quotas.append(entry)
            else:
                existing["remaining_percent"] = percent
                if args.tier is not None:
                    existing["cost_tier"] = args.tier
                if args.plan is not None:
                    existing["plan"] = args.plan
                if args.reset_at is not None:
                    existing["reset_at"] = args.reset_at
                if args.strengths is not None:
                    existing["strengths"] = [s.strip() for s in args.strengths.split(",") if s.strip()]
            ident = args.agent
        errors, _w, findings = validate_passport(data, ui_lang, extra_patterns=extra_patterns)
        if findings:
            return _blocked(findings, ui_lang, json_mode)
        if errors:
            return _fail(ui_lang, json_mode, t(ui_lang, "validate.invalid", errors="; ".join(errors)))
        take_snapshot(path)
        save_json(path, data)
        if json_mode:
            _emit_json({"ok": True, "kind": kind, "id": ident, "path": str(path)})
        else:
            print(t(ui_lang, "add.done", kind=kind, id=ident, path=str(path)))
        return 0

    if args.cmd == "done":
        path = resolve_target(args.file)
        res, code = _load_valid(path, ui_lang, json_mode, extra_patterns)
        if code:
            return code
        data = res[0]
        task = next((x for x in data.get("tasks", []) or []
                     if isinstance(x, dict) and x.get("id") == args.task_id), None)
        if task is None:
            return _fail(ui_lang, json_mode, t(ui_lang, "err.task_not_found", id=args.task_id))
        task["status"] = args.status
        if args.next_step is not None:
            task["next_step"] = args.next_step
        errors, _w, findings = validate_passport(data, ui_lang, extra_patterns=extra_patterns)
        if findings:
            return _blocked(findings, ui_lang, json_mode)
        if errors:
            return _fail(ui_lang, json_mode, t(ui_lang, "validate.invalid", errors="; ".join(errors)))
        take_snapshot(path)
        save_json(path, data)
        if json_mode:
            _emit_json({"ok": True, "id": args.task_id, "status": args.status, "path": str(path)})
        else:
            print(t(ui_lang, "done.done", id=args.task_id, status=args.status, path=str(path)))
        return 0

    if args.cmd == "log":
        path = resolve_target(args.file)
        snaps = list_snapshots(path)
        if json_mode:
            _emit_json({"path": str(path),
                        "snapshots": [{"name": s.name, "size": s.stat().st_size}
                                      for s in snaps]})
        elif not snaps:
            print(t(ui_lang, "log.empty"))
        else:
            print(t(ui_lang, "log.title", path=str(path)))
            for s in snaps:
                print(f"  {s.name}  ({s.stat().st_size} B)")
        return 0

    if args.cmd == "restore":
        path = resolve_target(args.file)
        chosen = restore_snapshot(path, args.snapshot)
        if chosen is None:
            return _fail(ui_lang, json_mode, t(ui_lang, "restore.not_found", name=args.snapshot))
        if json_mode:
            _emit_json({"ok": True, "path": str(path), "snapshot": chosen.name})
        else:
            print(t(ui_lang, "restore.done", path=str(path), snapshot=chosen.name))
        return 0

    if args.cmd == "doctor":
        path = resolve_target(args.file)
        data, err = load_passport_file(path, ui_lang)
        if err:
            return _fail(ui_lang, json_mode, err)
        report = run_doctor(data, ui_lang, stale_days=args.stale_days,
                            extra_patterns=extra_patterns)
        if json_mode:
            _emit_json({"ok": report["ok"], "path": str(path), **{k: report[k] for k in
                                                                  ("errors", "warnings", "findings", "stale_days")}})
        else:
            for w in report["warnings"]:
                print(t(ui_lang, "validate.warning", msg=w))
            for e in report["errors"]:
                print(t(ui_lang, "validate.error", msg=e))
            if report["findings"]:
                print(t(ui_lang, "blocked.title"))
                for f in report["findings"]:
                    print(t(ui_lang, "blocked.item", kind=privacy_label(ui_lang, f["kind"]),
                            preview=f["preview"]))
            if report["ok"]:
                print(t(ui_lang, "doctor.ok", warnings=len(report["warnings"])))
            else:
                print(t(ui_lang, "doctor.issues",
                        count=len(report["errors"]) + len(report["findings"])))
        return 0 if report["ok"] else 1

    # --- commands needing a validated passport -----------------------------
    path = resolve_target(args.file)
    res, code = _load_valid(path, ui_lang, json_mode, extra_patterns)
    if code:
        return code
    data, warnings = res
    content_lang = resolve_content_lang(args.lang, (data.get("owner") or {}).get("language"))

    if args.cmd == "validate":
        errors, warns, findings = validate_passport(data, ui_lang, extra_patterns=extra_patterns)
        if json_mode:
            _emit_json({"ok": not errors and not findings, "path": str(path),
                        "errors": errors, "warnings": warns, "findings": findings})
            return 0 if (not errors and not findings) else 1
        for w in warns:
            print(t(ui_lang, "validate.warning", msg=w))
        for e in errors:
            print(t(ui_lang, "validate.error", msg=e))
        if findings:
            return _blocked(findings, ui_lang)
        if errors:
            return 1
        print(t(ui_lang, "validate.ok", path=str(path),
                memory=len(data.get("memory", [])), rules=len(data.get("rules", [])),
                tasks=len(data.get("tasks", [])), quota=len(data.get("quota", [])),
                **_validation_units(data, ui_lang)))
        return 0

    if args.cmd == "export":
        exclude = set()
        if args.redact:
            exclude.update(REDACT_EXCLUDE)
        if args.exclude:
            exclude.update(x.strip().lower() for x in args.exclude.split(",") if x.strip())
        content = render_export(data, args.to, content_lang, exclude=exclude,
                                max_chars=args.max_chars or None)
        out = Path(args.output or default_output_name(args.to))
        if out.exists() and not args.force:
            return _fail(ui_lang, json_mode, t(ui_lang, "init.exists", path=out))
        write_text(out, content)
        if json_mode:
            _emit_json({"ok": True, "target": args.to, "path": str(out),
                        "language": content_lang, "chars": len(content)})
        else:
            print(t(ui_lang, "export.done", target=args.to, path=out))
        return 0

    if args.cmd == "quota":
        ranked = recommend_agent(data, args.task)
        if json_mode:
            _emit_json({"ok": True, "task": args.task, "ranked": ranked})
            return 0
        if not ranked:
            print(t(ui_lang, "quota.none"))
            return 0
        for r in ranked:
            line = t(ui_lang, "quota.line", agent=r["agent"], percent=r["remaining_percent"],
                     tier=r["cost_tier"], score=r["score"])
            if r["matched_strengths"]:
                line += t(ui_lang, "quota.matched", items=r["matched_strengths"])
            if r["reset_at"]:
                line += t(ui_lang, "quota.resets", when=r["reset_at"])
            if r["expired"]:
                line += t(ui_lang, "quota.expired")
            print(line)
        task_label = args.task or t(ui_lang, "quota.general_task")
        print(t(ui_lang, "quota.recommended", task=task_label, agent=ranked[0]["agent"]))
        return 0

    if args.cmd == "verify":
        questions = make_quiz(data, content_lang)
        current_quiz_id = quiz_id(data, content_lang, questions)
        if args.answers:
            try:
                raw, rerr = _read_text(args.answers, ui_lang)
            except FileNotFoundError:
                return _fail(ui_lang, json_mode, t(ui_lang, "err.not_found", path=args.answers))
            if rerr:
                return _fail(ui_lang, json_mode, rerr)
            raw = raw.strip()
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw.splitlines()
            answer_quiz_id = parsed.get("quiz_id") if isinstance(parsed, dict) else None
            if answer_quiz_id and answer_quiz_id != current_quiz_id and not args.ignore_quiz_id:
                msg = t(ui_lang, "verify.quiz_mismatch")
                if json_mode:
                    _emit_json({"ok": False, "error": msg, "expected_quiz_id": current_quiz_id,
                                "answers_quiz_id": answer_quiz_id})
                else:
                    print(msg)
                return 1
            answer_map = answers_from_payload(parsed, questions)
            judge_cmd = args.judge_cmd or os.environ.get("AGENT_PASSPORT_JUDGE_CMD", "")
            if judge_cmd:
                payload = {"passport": data, "language": content_lang, "quiz_id": current_quiz_id,
                           "questions": questions, "answers": answer_map}
                try:
                    report = grade_with_external_judge(judge_cmd, payload)
                except Exception as exc:  # noqa: BLE001
                    return _fail(ui_lang, json_mode, t(ui_lang, "judge.failed", msg=str(exc)), 2)
            else:
                min_ratio = 0.75 if args.strict else 0.5
                report = grade_ordered(questions, answer_map, min_ratio)
            report["quiz_id"] = current_quiz_id
            if json_mode:
                _emit_json({"ok": report["handoff_accepted"], "accepted": report["handoff_accepted"],
                            "report": report})
            else:
                print(json.dumps(report, indent=2, ensure_ascii=False))
                if report["handoff_accepted"]:
                    print(t(ui_lang, "verify.accepted"))
                else:
                    print(t(ui_lang, "verify.rejected", passed=report["passed"], total=report["total"]))
            return 0 if report["handoff_accepted"] else 1
        quiz = {"passport_owner": (data.get("owner") or {}).get("display_name"),
                "language": content_lang, "quiz_id": current_quiz_id,
                "instructions": t(content_lang, "verify.instructions"),
                "questions": [{k: q[k] for k in ("id", "type", "question")} for q in questions]}
        if args.quiz:
            qpath = Path(args.quiz)
            qpath.parent.mkdir(parents=True, exist_ok=True)
            qpath.write_text(json.dumps(quiz, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            if json_mode:
                _emit_json({"ok": True, "path": str(qpath), "count": len(questions),
                            "quiz_id": current_quiz_id})
            else:
                print(t(ui_lang, "verify.wrote", count=len(questions), path=args.quiz))
        else:
            print(json.dumps(quiz, indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
