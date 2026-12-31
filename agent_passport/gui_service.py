"""Business logic behind the desktop GUI (stdlib only, no HTTP or Tk imports).

Every public method returns JSON-serializable dictionaries and raises
``GuiError`` for expected failures. The HTTP server in ``server.py`` is a thin
transport around this service, which keeps the behaviour easy to test.
"""
import copy
import datetime
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

from . import __version__
from .diffmerge import diff_passports, format_conflict, item_key, merge_passports
from .doctor import run_doctor
from .exporter import REDACT_EXCLUDE, TARGETS, default_output_name, render_export
from .gui_i18n import gui_text, language_info
from .i18n import (LANGUAGE_NAMES, SUPPORTED_LANGS, normalize_lang,
                   resolve_ui_lang, t)
from .importer import import_markdown
from .privacy import load_extra_patterns
from .quiz import _default_content_lang, grade_ordered, make_quiz, quiz_id
from .quota import recommend_agent
from .store import (current_profile, list_snapshots, load_passport_file,
                    passport_home, profile_path, profiles_dir, read_text_file,
                    restore_snapshot, save_json, set_current_profile,
                    take_snapshot, valid_profile_name, write_text)
from .template import build_template
from .validate import (CONFIDENCE, COST_PENALTY, SEVERITY, TASK_STATUS,
                       parse_date, validate_passport)

SECTION_KEYS = ("memory", "rules", "red_lines", "skills", "tasks", "rejected",
                "quota", "handoff_checklist")
EXPORT_SECTIONS = ("memory", "rules", "red_lines", "skills", "tasks", "rejected", "checklist")
IMPORT_SOURCES = ("claude-md", "agents-md", "generic-md")
THEMES = ("system", "light", "dark")
THEME_KEYS = ("system", "light", "dark")
PROFILE_FILE_SUFFIX = ".passport.json"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FILE_EXTS = (".json", ".md", ".markdown", ".txt", ".yaml", ".yml")


class GuiError(Exception):
    """Expected failure surfaced to the UI as ``{"ok": false, ...}``."""

    def __init__(self, message, code="error", status=400, extra=None):
        super().__init__(message)
        self.message = str(message)
        self.code = code
        self.status = int(status)
        self.extra = dict(extra or {})


class GuiService:
    def __init__(self, home=None, today=None, extra_patterns=None, on_quit=None):
        self._lock = threading.RLock()
        self._today = today
        self._extra_override = extra_patterns
        self._on_quit = on_quit
        self.self_test_report = None

    # ------------------------------------------------------------------ utils
    def _today_date(self):
        if callable(self._today):
            return self._today()
        return self._today or datetime.date.today()

    def _today_iso(self):
        return self._today_date().isoformat()

    def _msg(self, lang, key, **kw):
        return gui_text(lang, key, **kw)

    def _ui_lang(self, explicit=None):
        return (normalize_lang(explicit)
                or normalize_lang(self.load_settings().get("language"))
                or resolve_ui_lang())

    def _extra(self):
        if self._extra_override is not None:
            return self._extra_override
        rules = self.load_settings().get("privacy_rules") or ""
        if not rules:
            return None
        path = Path(rules).expanduser()
        if not path.is_file():
            return None
        try:
            return load_extra_patterns(str(path))
        except Exception:
            return None

    def _abs(self, file):
        return str(Path(file).expanduser().resolve())

    def _safe_name(self, name):
        return Path(str(name)).name or "file.json"

    def _resolve_file(self, file=""):
        if file:
            return self._abs(file)
        s = self.load_settings()
        if s.get("last_file"):
            return self._abs(s["last_file"])
        name = current_profile()
        if name:
            return self._abs(profile_path(name))
        return self._abs(passport_home() / "passport.json")

    # --------------------------------------------------------------- settings
    def settings_path(self):
        return passport_home() / "gui-settings.json"

    def _default_settings(self):
        return {
            "language": "",
            "onboarded": False,
            "theme": "system",
            "last_file": "",
            "recent": [],
            "stale_days": 30,
            "privacy_rules": "",
        }

    def load_settings(self):
        s = self._default_settings()
        try:
            raw = json.loads(self.settings_path().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = {}
        if isinstance(raw, dict):
            if isinstance(raw.get("language"), str):
                lang = normalize_lang(raw["language"])
                s["language"] = lang
            if isinstance(raw.get("onboarded"), bool):
                s["onboarded"] = raw["onboarded"]
            if raw.get("theme") in THEMES:
                s["theme"] = raw["theme"]
            if isinstance(raw.get("last_file"), str):
                s["last_file"] = raw["last_file"]
            recent = raw.get("recent")
            if isinstance(recent, list):
                s["recent"] = [str(x) for x in recent if isinstance(x, str)][:10]
            try:
                s["stale_days"] = max(1, min(3650, int(raw.get("stale_days", 30))))
            except (TypeError, ValueError):
                s["stale_days"] = 30
            if isinstance(raw.get("privacy_rules"), str):
                s["privacy_rules"] = raw["privacy_rules"]
        return s

    def _write_settings(self, settings):
        save_json(self.settings_path(), settings)

    def _remember_file(self, settings, file):
        if not file:
            return
        abs_file = self._abs(file)
        settings["last_file"] = abs_file
        recent = [x for x in settings.get("recent", []) if x != abs_file]
        recent.insert(0, abs_file)
        settings["recent"] = recent[:8]

    def set_settings(self, payload):
        lang_ui = self._ui_lang((payload or {}).get("lang"))
        with self._lock:
            s = self.load_settings()
            if "language" in payload and payload["language"] not in ("", None):
                lang = normalize_lang(payload["language"])
                if not lang:
                    raise GuiError(self._msg(lang_ui, "err_unknown_lang"), "unknown_lang")
                s["language"] = lang
            if "onboarded" in payload:
                s["onboarded"] = bool(payload["onboarded"])
            if "theme" in payload:
                if payload["theme"] not in THEMES:
                    raise GuiError(self._msg(lang_ui, "err_bad_theme"), "bad_theme")
                s["theme"] = payload["theme"]
            if "last_file" in payload and isinstance(payload["last_file"], str):
                s["last_file"] = payload["last_file"]
            if "recent" in payload and isinstance(payload["recent"], list):
                s["recent"] = [str(x) for x in payload["recent"] if isinstance(x, str)][:10]
            if "stale_days" in payload:
                try:
                    days = int(payload["stale_days"])
                except (TypeError, ValueError):
                    raise GuiError(self._msg(lang_ui, "err_bad_number"), "bad_number")
                if not 1 <= days <= 3650:
                    raise GuiError(self._msg(lang_ui, "err_bad_number"), "bad_number")
                s["stale_days"] = days
            if "privacy_rules" in payload and isinstance(payload["privacy_rules"], str):
                rules = payload["privacy_rules"].strip()
                if rules:
                    rpath = Path(rules).expanduser()
                    if not rpath.is_file():
                        raise GuiError(self._msg(lang_ui, "err_privacy_rules"), "privacy_rules")
                    try:
                        load_extra_patterns(str(rpath))
                    except Exception as exc:
                        raise GuiError(self._msg(lang_ui, "err_privacy_rules") + f": {exc}",
                                       "privacy_rules")
                    rules = str(rpath.resolve())
                s["privacy_rules"] = rules
            self._write_settings(s)
            needs = (not s["onboarded"]) or (not s["language"])
            return {"ok": True, "settings": s, "needs_language": needs}

    def bootstrap(self, payload=None):
        s = self.load_settings()
        file = self._resolve_file("")
        profile_name = current_profile()
        profiles = self._profile_list(profile_name)
        lang = normalize_lang(s.get("language"))
        needs = (not s.get("onboarded")) or (not lang)
        return {
            "ok": True,
            "version": __version__,
            "settings": s,
            "needs_language": needs,
            "language": lang,
            "languages": language_info(),
            "file": file,
            "file_exists": Path(file).is_file(),
            "profiles": profiles,
            "current_profile": profile_name,
            "home": str(passport_home()),
            "default_file": self._abs(passport_home() / "passport.json"),
        }

    def i18n_payload(self, payload=None):
        from .gui_i18n import gui_catalogs_all
        return {"ok": True, "languages": language_info(), "strings": gui_catalogs_all(),
                "fallback": "en"}

    # ------------------------------------------------------------- summary/io
    def _counts(self, data):
        if not isinstance(data, dict):
            return {k: 0 for k in SECTION_KEYS}
        return {k: len(data.get(k) or []) if isinstance(data.get(k), list) else 0
                for k in SECTION_KEYS}

    def _validate(self, data, lang):
        errors, warnings, findings = validate_passport(
            data, lang, today=self._today_date(), extra_patterns=self._extra())
        return {"errors": list(errors), "warnings": list(warnings),
                "findings": list(findings), "valid": not errors,
                "privacy_ok": not findings,
                "ok": (not errors) and (not findings)}

    def _load(self, file, lang):
        path = Path(file).expanduser()
        if not path.is_file():
            raise GuiError(self._msg(lang, "err_not_found", path=str(path)),
                           "not_found", 404, {"path": str(path)})
        data, err = load_passport_file(str(path), lang)
        if err:
            raise GuiError(err, "bad_json", 400, {"path": str(path)})
        return data, path

    def _open_result(self, file, data, path, lang, extra=None):
        validation = self._validate(data, lang)
        st = path.stat()
        out = {
            "ok": True,
            "exists": True,
            "file": str(path.resolve()),
            "data": data,
            "validation": validation,
            "counts": self._counts(data),
            "summary": {
                "owner": (data.get("owner") or {}).get("display_name", "") if isinstance(data, dict) else "",
                "language": (data.get("owner") or {}).get("language", "") if isinstance(data, dict) else "",
                "size": st.st_size,
                "modified": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
            },
            "settings": self.load_settings(),
        }
        if extra:
            out.update(extra)
        return out

    def open_passport(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        file = payload.get("file") or ""
        path = Path(self._resolve_file(file))
        with self._lock:
            if not path.is_file():
                return {"ok": True, "exists": False, "file": str(path), "data": None,
                        "validation": None, "counts": self._counts({}), "summary": {}}
            data, err = load_passport_file(str(path), lang)
            if err:
                raise GuiError(err, "bad_json", 400, {"path": str(path)})
            s = self.load_settings()
            self._remember_file(s, str(path))
            self._write_settings(s)
            return self._open_result(str(path), data, path, lang)

    def save_raw(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        file = payload.get("file") or self._resolve_file("")
        text = payload.get("text")
        if not isinstance(text, str) or not text.strip():
            raise GuiError(self._msg(lang, "err_empty"), "empty")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise GuiError(self._msg(lang, "err_bad_json", msg=str(exc)), "bad_json")
        if not isinstance(data, dict):
            raise GuiError(self._msg(lang, "err_invalid_object"), "invalid")
        val = self._validate(data, lang)
        if val["errors"]:
            raise GuiError("; ".join(val["errors"]), "invalid", 400, {"validation": val})
        if val["findings"]:
            raise GuiError(self._msg(lang, "err_privacy_block"), "privacy", 400,
                           {"validation": val})
        with self._lock:
            path = Path(self._resolve_file(file))
            if path.exists():
                take_snapshot(path)
            save_json(path, data)
            s = self.load_settings()
            self._remember_file(s, str(path))
            self._write_settings(s)
            return self._open_result(str(path), data, path, lang, {"saved": True})

    # ------------------------------------------------------------------- init
    def init_passport(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        file = payload.get("file") or str(passport_home() / "passport.json")
        path = Path(file).expanduser()
        if not path.suffix:
            path = path.with_suffix(".json")
        path = Path(self._abs(str(path)))
        template = payload.get("template") or "sample"
        content_lang = normalize_lang(payload.get("language")) or normalize_lang(lang) or "en"
        owner = (payload.get("owner") or "").strip()
        force = bool(payload.get("force"))
        with self._lock:
            if path.exists() and not force:
                raise GuiError(self._msg(lang, "err_exists", path=str(path)), "exists", 409,
                               {"path": str(path)})
            if template == "blank":
                data = {
                    "passport_version": "1.0",
                    "owner": {"display_name": owner or t(content_lang, "tpl.owner_name"),
                              "language": content_lang},
                    "preferences": {"address_as": "", "tone": "", "report_length": ""},
                    "memory": [], "rules": [], "red_lines": [], "skills": [],
                    "tasks": [], "rejected": [], "quota": [], "handoff_checklist": [],
                }
            else:
                data = build_template(content_lang)
                if owner:
                    data["owner"]["display_name"] = owner
                for m in data.get("memory", []):
                    m["date"] = self._today_iso()
            val = self._validate(data, lang)
            if val["errors"]:
                raise GuiError("; ".join(val["errors"]), "invalid", 400, {"validation": val})
            if val["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy", 400,
                               {"validation": val})
            if path.exists():
                take_snapshot(path)
            save_json(path, data)
            s = self.load_settings()
            self._remember_file(s, str(path))
            self._write_settings(s)
            return self._open_result(str(path), data, path, lang, {"created": True})

    # ----------------------------------------------------------- validation etc
    def validate_file(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        with self._lock:
            data, path = self._load(payload.get("file") or self._resolve_file(""), lang)
            val = self._validate(data, lang)
            return {"ok": True, "file": str(path.resolve()), "validation": val,
                    "counts": self._counts(data)}

    def doctor(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        stale_days = payload.get("stale_days")
        if stale_days in (None, ""):
            stale_days = self.load_settings().get("stale_days", 30)
        try:
            stale_days = max(1, int(stale_days))
        except (TypeError, ValueError):
            stale_days = 30
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            report = run_doctor(data, lang, stale_days=stale_days,
                                today=self._today_date(), extra_patterns=self._extra())
            report["file"] = str(path.resolve())
            report["ok_health"] = report.pop("ok")
            report["ok"] = True
            return report

    def _next_id(self, items, prefix):
        used = set()
        for item in items or []:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                used.add(item["id"])
        n = len(used) + 1
        while f"{prefix}{n}" in used:
            n += 1
        return f"{prefix}{n}"

    def _find_index(self, items, key):
        """Locate an item by its stable key (``item_key`` for dicts, text for strings)."""
        target = str(key)
        for i, item in enumerate(items or []):
            if isinstance(item, dict):
                if str(item_key(item)) == target:
                    return i
            elif str(item) == target:
                return i
        return None

    def _check_date(self, value, lang, required=False):
        value = (value or "").strip()
        if not value:
            if required:
                raise GuiError(self._msg(lang, "err_date"), "bad_date")
            return ""
        if not _DATE_RE.match(value):
            raise GuiError(self._msg(lang, "err_date"), "bad_date")
        if parse_date(value) is None:
            raise GuiError(self._msg(lang, "err_date"), "bad_date")
        return value

    def _check_choice(self, value, allowed, lang):
        if value not in allowed:
            raise GuiError(self._msg(lang, "err_invalid"), "invalid")
        return value

    def add_item(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        kind = payload.get("kind")
        fields = payload.get("data") or {}
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            content_lang = _default_content_lang(data, None)
            if kind == "memory":
                fact = (fields.get("fact") or "").strip()
                if not fact:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                conf = self._check_choice(fields.get("confidence") or "unconfirmed",
                                          CONFIDENCE, lang)
                ident = self._next_id(data.get("memory"), "m")
                entry = {"id": ident, "fact": fact, "confidence": conf,
                         "source": (fields.get("source") or "user").strip() or "user",
                         "date": self._check_date(fields.get("date"), lang) or self._today_iso()}
                expires = self._check_date(fields.get("expires"), lang)
                if expires:
                    entry["expires"] = expires
                data.setdefault("memory", []).append(entry)
            elif kind == "rule":
                scene = (fields.get("scene") or "").strip()
                action = (fields.get("action") or "").strip()
                if not scene or not action:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                ident = self._next_id(data.get("rules"), "r")
                data.setdefault("rules", []).append({
                    "id": ident, "scene": scene, "action": action,
                    "evidence": (fields.get("evidence") or t(content_lang, "export.evidence_default")),
                    "severity": self._check_choice(fields.get("severity") or "must", SEVERITY, lang),
                })
            elif kind == "task":
                title = (fields.get("title") or "").strip()
                if not title:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                ident = self._next_id(data.get("tasks"), "t")
                status = fields.get("status") or "todo"
                if status not in ("todo", "doing"):
                    status = "todo"
                entry = {"id": ident, "title": title, "status": status,
                         "next_step": (fields.get("next_step") or "").strip()}
                due = self._check_date(fields.get("due"), lang)
                if due:
                    entry["due"] = due
                data.setdefault("tasks", []).append(entry)
            elif kind == "redline":
                text = (fields.get("text") or "").strip()
                if not text:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                data.setdefault("red_lines", []).append(text)
                ident = str(len(data["red_lines"]))
            elif kind == "rejected":
                idea = (fields.get("idea") or "").strip()
                if not idea:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                data.setdefault("rejected", []).append({
                    "idea": idea, "reason": (fields.get("reason") or "").strip(),
                    "date": self._today_iso()})
                ident = str(len(data["rejected"]))
            elif kind == "skill":
                name = (fields.get("name") or "").strip()
                purpose = (fields.get("purpose") or "").strip()
                if not name or not purpose:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                data.setdefault("skills", []).append({
                    "name": name, "purpose": purpose,
                    "trigger": (fields.get("trigger") or "").strip(),
                    "path": (fields.get("path") or "").strip()})
                ident = name
            elif kind == "quota":
                agent = (fields.get("agent") or "").strip()
                if not agent:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                try:
                    percent = float(fields.get("percent"))
                except (TypeError, ValueError):
                    raise GuiError(self._msg(lang, "err_percent"), "bad_percent")
                if percent < 0 or percent > 100:
                    raise GuiError(self._msg(lang, "err_percent"), "bad_percent")
                if percent.is_integer():
                    percent = int(percent)
                tier = self._check_choice(fields.get("tier") or "free", COST_PENALTY, lang)
                reset_at = self._check_date(fields.get("reset_at"), lang)
                plan = (fields.get("plan") or "").strip()
                raw_strengths = fields.get("strengths") or []
                if isinstance(raw_strengths, str):
                    strengths = [s.strip() for s in raw_strengths.replace("，", ",").split(",") if s.strip()]
                elif isinstance(raw_strengths, list):
                    strengths = [str(s).strip() for s in raw_strengths if str(s).strip()]
                else:
                    strengths = []
                quotas = data.setdefault("quota", [])
                existing = next((q for q in quotas if isinstance(q, dict) and q.get("agent") == agent), None)
                if existing is None:
                    quotas.append({"agent": agent, "plan": plan, "remaining_percent": percent,
                                   "reset_at": reset_at, "cost_tier": tier, "strengths": strengths})
                else:
                    existing["remaining_percent"] = percent
                    existing["cost_tier"] = tier
                    existing["plan"] = plan
                    existing["reset_at"] = reset_at
                    existing["strengths"] = strengths
                ident = agent
            else:
                raise GuiError(self._msg(lang, "err_unknown_kind"), "unknown_kind")
            after = self._validate(data, lang)
            if after["errors"]:
                raise GuiError("; ".join(after["errors"]), "invalid", 400, {"validation": after})
            if after["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy", 400,
                               {"validation": after})
            take_snapshot(path)
            save_json(path, data)
            return self._open_result(str(path), data, path, lang, {"added": kind, "id": ident})

    def done_task(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        task_id = payload.get("task_id")
        status = payload.get("status") or "done"
        if status not in TASK_STATUS:
            raise GuiError(self._msg(lang, "err_invalid"), "invalid")
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            tasks = data.get("tasks") if isinstance(data, dict) else None
            task = next((x for x in (tasks or []) if isinstance(x, dict) and x.get("id") == task_id), None)
            if task is None:
                raise GuiError(self._msg(lang, "err_no_task", id=task_id), "no_task")
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            task["status"] = status
            if "next_step" in payload and payload["next_step"] is not None:
                task["next_step"] = str(payload["next_step"]).strip()
            take_snapshot(path)
            save_json(path, data)
            return self._open_result(str(path), data, path, lang, {"task_id": task_id, "status": status})

    def delete_item(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        section = payload.get("section")
        key = payload.get("key")
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            items = data.get(section)
            if not isinstance(items, list):
                raise GuiError(self._msg(lang, "err_unknown_kind"), "unknown_kind")
            index = self._find_index(items, key)
            if index is None:
                raise GuiError(self._msg(lang, "err_no_item"), "no_item")
            removed = items.pop(index)
            after = self._validate(data, lang)
            if after["errors"]:
                raise GuiError("; ".join(after["errors"]), "invalid")
            take_snapshot(path)
            save_json(path, data)
            return self._open_result(str(path), data, path, lang,
                                     {"deleted": {"section": section, "key": key}, "removed": removed})

    def edit_item(self, payload):
        """Update an existing item in place while keeping its identity (id/name/agent)."""
        lang = self._ui_lang(payload.get("lang"))
        section = payload.get("section")
        key = payload.get("key")
        fields = payload.get("data") or {}
        if section not in SECTION_KEYS:
            raise GuiError(self._msg(lang, "err_unknown_kind"), "unknown_kind")
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            items = data.get(section)
            if not isinstance(items, list):
                raise GuiError(self._msg(lang, "err_unknown_kind"), "unknown_kind")
            index = self._find_index(items, key)
            if index is None:
                raise GuiError(self._msg(lang, "err_no_item"), "no_item")
            old = items[index]
            content_lang = _default_content_lang(data, None)

            def need(name):
                value = (fields.get(name) or "").strip()
                if not value:
                    raise GuiError(self._msg(lang, "err_required"), "required")
                return value

            if section == "memory":
                entry = copy.deepcopy(old) if isinstance(old, dict) else {"id": self._next_id(items, "m")}
                entry["fact"] = need("fact")
                entry["confidence"] = self._check_choice(
                    fields.get("confidence") or entry.get("confidence") or "unconfirmed", CONFIDENCE, lang)
                source = (fields.get("source") or "").strip()
                if source:
                    entry["source"] = source
                date = self._check_date(fields.get("date"), lang)
                if date:
                    entry["date"] = date
                expires = self._check_date(fields.get("expires"), lang)
                if expires:
                    entry["expires"] = expires
                else:
                    entry.pop("expires", None)
                items[index] = entry
                ident = entry.get("id")
            elif section == "rules":
                entry = copy.deepcopy(old) if isinstance(old, dict) else {"id": self._next_id(items, "r")}
                entry["scene"] = need("scene")
                entry["action"] = need("action")
                evidence = (fields.get("evidence") or "").strip()
                if evidence:
                    entry["evidence"] = evidence
                elif not entry.get("evidence"):
                    entry["evidence"] = t(content_lang, "export.evidence_default")
                entry["severity"] = self._check_choice(
                    fields.get("severity") or entry.get("severity") or "must", SEVERITY, lang)
                items[index] = entry
                ident = entry.get("id")
            elif section == "tasks":
                entry = copy.deepcopy(old) if isinstance(old, dict) else {"id": self._next_id(items, "t")}
                entry["title"] = need("title")
                status = fields.get("status") or entry.get("status") or "todo"
                if status not in TASK_STATUS:
                    raise GuiError(self._msg(lang, "err_invalid"), "invalid")
                entry["status"] = status
                entry["next_step"] = (fields.get("next_step") or "").strip()
                due = self._check_date(fields.get("due"), lang)
                if due:
                    entry["due"] = due
                else:
                    entry.pop("due", None)
                items[index] = entry
                ident = entry.get("id")
            elif section == "red_lines":
                items[index] = need("text")
                ident = items[index]
            elif section == "rejected":
                entry = copy.deepcopy(old) if isinstance(old, dict) else {"date": self._today_iso()}
                entry["idea"] = need("idea")
                entry["reason"] = (fields.get("reason") or "").strip()
                items[index] = entry
                ident = entry.get("idea")
            elif section == "skills":
                entry = copy.deepcopy(old) if isinstance(old, dict) else {}
                entry["name"] = need("name")
                entry["purpose"] = need("purpose")
                entry["trigger"] = (fields.get("trigger") or "").strip()
                entry["path"] = (fields.get("path") or "").strip()
                items[index] = entry
                ident = entry.get("name")
            elif section == "quota":
                agent = need("agent")
                try:
                    percent = float(fields.get("percent"))
                except (TypeError, ValueError):
                    raise GuiError(self._msg(lang, "err_percent"), "bad_percent")
                if percent < 0 or percent > 100:
                    raise GuiError(self._msg(lang, "err_percent"), "bad_percent")
                if percent.is_integer():
                    percent = int(percent)
                tier = self._check_choice(fields.get("tier") or "free", COST_PENALTY, lang)
                reset_at = self._check_date(fields.get("reset_at"), lang)
                raw_strengths = fields.get("strengths") or []
                if isinstance(raw_strengths, str):
                    strengths = [s.strip() for s in raw_strengths.replace("，", ",").split(",") if s.strip()]
                elif isinstance(raw_strengths, list):
                    strengths = [str(s).strip() for s in raw_strengths if str(s).strip()]
                else:
                    strengths = []
                entry = copy.deepcopy(old) if isinstance(old, dict) else {}
                entry.update({"agent": agent, "plan": (fields.get("plan") or "").strip(),
                              "remaining_percent": percent, "reset_at": reset_at,
                              "cost_tier": tier, "strengths": strengths})
                if agent != key and any(isinstance(q, dict) and q is not old and q.get("agent") == agent for q in items):
                    raise GuiError(self._msg(lang, "err_invalid"), "invalid")
                items[index] = entry
                ident = agent
            elif section == "handoff_checklist":
                items[index] = need("text")
                ident = items[index]
            else:
                raise GuiError(self._msg(lang, "err_unknown_kind"), "unknown_kind")

            after = self._validate(data, lang)
            if after["errors"]:
                raise GuiError("; ".join(after["errors"]), "invalid", 400, {"validation": after})
            if after["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy", 400,
                               {"validation": after})
            take_snapshot(path)
            save_json(path, data)
            return self._open_result(str(path), data, path, lang,
                                     {"edited": {"section": section, "key": key, "new_key": ident}})

    # ------------------------------------------------------------------ import
    def import_preview(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        text = payload.get("text")
        source = payload.get("source") or "generic-md"
        if source not in IMPORT_SOURCES:
            raise GuiError(self._msg(lang, "err_invalid"), "invalid")
        if not isinstance(text, str) or not text.strip():
            raise GuiError(self._msg(lang, "err_empty"), "empty")
        data = import_markdown(text, source)
        val = self._validate(data, lang)
        return {"ok": True, "data": data, "validation": val, "counts": self._counts(data),
                "language": (data.get("owner") or {}).get("language", "")}

    def import_save(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        text = payload.get("text")
        source = payload.get("source") or "generic-md"
        owner = (payload.get("owner") or "").strip()
        content_lang = normalize_lang(payload.get("language"))
        if source not in IMPORT_SOURCES:
            raise GuiError(self._msg(lang, "err_invalid"), "invalid")
        if not isinstance(text, str) or not text.strip():
            raise GuiError(self._msg(lang, "err_empty"), "empty")
        with self._lock:
            file = payload.get("file") or str(passport_home() / "imported.passport.json")
            path = Path(file).expanduser()
            if not path.suffix:
                path = path.with_suffix(".json")
            path = Path(self._abs(str(path)))
            force = bool(payload.get("force"))
            if path.exists() and not force:
                raise GuiError(self._msg(lang, "err_exists", path=str(path)), "exists", 409,
                               {"path": str(path)})
            data = import_markdown(text, source)
            if owner:
                data["owner"]["display_name"] = owner
            if content_lang:
                data["owner"]["language"] = content_lang
            val = self._validate(data, lang)
            if val["errors"]:
                raise GuiError("; ".join(val["errors"]), "invalid", 400, {"validation": val})
            if val["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy", 400,
                               {"validation": val})
            if path.exists():
                take_snapshot(path)
            save_json(path, data)
            s = self.load_settings()
            self._remember_file(s, str(path))
            self._write_settings(s)
            return self._open_result(str(path), data, path, lang, {"imported": True})

    # ------------------------------------------------------------------ export
    def export(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        file = payload.get("file") or self._resolve_file("")
        target = payload.get("target") or "generic"
        if target not in TARGETS:
            raise GuiError(self._msg(lang, "err_invalid"), "invalid")
        with self._lock:
            data, path = self._load(file, lang)
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            exclude = []
            raw_exclude = payload.get("exclude") or []
            if isinstance(raw_exclude, str):
                raw_exclude = raw_exclude.split(",")
            for item in raw_exclude:
                item = str(item).strip().lower()
                if not item:
                    continue
                if item not in EXPORT_SECTIONS:
                    raise GuiError(self._msg(lang, "err_invalid"), "invalid")
                exclude.append(item)
            if payload.get("redact"):
                for item in REDACT_EXCLUDE:
                    if item not in exclude:
                        exclude.append(item)
            max_chars = payload.get("max_chars") or 0
            try:
                max_chars = int(max_chars)
            except (TypeError, ValueError):
                raise GuiError(self._msg(lang, "err_bad_number"), "bad_number")
            if max_chars < 0:
                raise GuiError(self._msg(lang, "err_bad_number"), "bad_number")
            language = normalize_lang(payload.get("language")) or None
            text = render_export(data, target, lang=language, exclude=exclude, max_chars=max_chars)
            suggested = str(path.with_name(default_output_name(target)))
            saved = ""
            if payload.get("save"):
                out = payload.get("output") or suggested
                out_path = Path(out).expanduser()
                if out_path.is_dir():
                    out_path = out_path / default_output_name(target)
                out_path = Path(self._abs(str(out_path)))
                force = bool(payload.get("force"))
                if out_path.exists() and not force:
                    raise GuiError(self._msg(lang, "err_exists", path=str(out_path)), "exists", 409,
                                   {"path": str(out_path), "text": text})
                if out_path.exists():
                    take_snapshot(out_path)
                write_text(out_path, text)
                saved = str(out_path)
            return {"ok": True, "text": text, "target": target, "chars": len(text),
                    "suggested_path": suggested, "saved": saved}

    # ------------------------------------------------------------------- quiz
    def _content_lang(self, data, explicit, ui_lang):
        return normalize_lang(explicit) or _default_content_lang(data, ui_lang)

    def quiz_create(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            content_lang = self._content_lang(data, payload.get("language"), lang)
            questions = make_quiz(data, content_lang, today=self._today_date())
            qid = quiz_id(data, content_lang, questions)
            client_quiz = {
                "passport_owner": (data.get("owner") or {}).get("display_name", ""),
                "language": content_lang,
                "quiz_id": qid,
                "questions": [{"id": q["id"], "type": q["type"], "question": q["question"]}
                              for q in questions],
            }
            saved = ""
            save_path = (payload.get("save_path") or "").strip()
            if save_path:
                sp = Path(self._abs(save_path))
                force = bool(payload.get("force"))
                if sp.exists() and not force:
                    raise GuiError(self._msg(lang, "err_exists", path=str(sp)), "exists", 409,
                                   {"path": str(sp)})
                full = dict(client_quiz)
                full["instructions"] = t(content_lang, "verify.instructions")
                if sp.exists():
                    take_snapshot(sp)
                save_json(sp, full)
                saved = str(sp)
            return {"ok": True, "quiz": client_quiz, "count": len(questions),
                    "quiz_id": qid, "saved": saved}

    def quiz_grade(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            before = self._validate(data, lang)
            if before["errors"]:
                raise GuiError("; ".join(before["errors"]), "invalid")
            if before["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
            content_lang = self._content_lang(data, payload.get("language"), lang)
            questions = make_quiz(data, content_lang, today=self._today_date())
            current_id = quiz_id(data, content_lang, questions)
            got_id = (payload.get("quiz_id") or "").strip()
            if got_id and got_id != current_id and not payload.get("ignore_quiz_id"):
                raise GuiError(self._msg(lang, "err_quiz_mismatch"), "quiz_mismatch", 409,
                               {"expected": current_id, "got": got_id})
            raw_answers = payload.get("answers") or {}
            answer_map = {}
            by_id = {q["id"]: q for q in questions}
            if isinstance(raw_answers, dict):
                for qid, value in raw_answers.items():
                    if qid in by_id:
                        answer_map[qid] = "" if value is None else str(value)
            elif isinstance(raw_answers, list):
                for i, q in enumerate(questions):
                    value = raw_answers[i] if i < len(raw_answers) else ""
                    answer_map[q["id"]] = "" if value is None else str(value)
            for q in questions:
                answer_map.setdefault(q["id"], "")
            min_ratio = 0.75 if payload.get("strict") else 0.5
            report = grade_ordered(questions, answer_map, min_ratio)
            report["quiz_id"] = current_id
            report["min_ratio"] = min_ratio
            ordered = []
            for q, res in zip(questions, report.get("results", [])):
                entry = dict(res)
                entry["question"] = q["question"]
                entry["answer"] = answer_map.get(q["id"], "")
                ordered.append(entry)
            report["results"] = ordered
            return {"ok": True, "report": report, "quiz_id": current_id,
                    "language": content_lang}

    # ------------------------------------------------------------------ quota
    def quota(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            data, path = self._load(file, lang)
            if not isinstance(data, dict):
                raise GuiError(self._msg(lang, "err_invalid"), "invalid")
            ranked = recommend_agent(data, payload.get("task") or "", today=self._today_date())
            return {"ok": True, "ranked": ranked,
                    "has_quota": isinstance(data.get("quota"), list) and bool(data.get("quota"))}

    # ------------------------------------------------------------- diff/merge
    def _load_pair(self, payload, lang):
        a_file = payload.get("a") or self._resolve_file("")
        b_file = payload.get("b") or ""
        if not b_file:
            raise GuiError(self._msg(lang, "err_choose_b"), "choose_b")
        a_path = Path(self._abs(a_file))
        b_path = Path(self._abs(b_file))
        if a_path == b_path:
            raise GuiError(self._msg(lang, "err_same_file"), "same_file")
        a, a_path = self._load(str(a_path), lang)
        b, b_path = self._load(str(b_path), lang)
        for label, data in (("A", a), ("B", b)):
            val = self._validate(data, lang)
            if val["errors"]:
                raise GuiError(f"{label}: " + "; ".join(val["errors"]), "invalid")
            if val["findings"]:
                raise GuiError(f"{label}: " + self._msg(lang, "err_privacy_block"), "privacy")
        return a, a_path, b, b_path

    def diff(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        with self._lock:
            a, _ap, b, _bp = self._load_pair(payload, lang)
            changes = diff_passports(a, b, lang)
            return {"ok": True, "changes": changes, "count": len(changes)}

    def merge(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        on_conflict = payload.get("on_conflict") or "first"
        if on_conflict not in ("first", "second", "abort"):
            raise GuiError(self._msg(lang, "err_invalid"), "invalid")
        with self._lock:
            a, a_path, b, b_path = self._load_pair(payload, lang)
            changes = diff_passports(a, b, lang)
            strategy = "second" if on_conflict == "second" else "first"
            merged, conflicts = merge_passports(a, b, strategy=strategy)
            detailed = []
            for c in conflicts:
                d = dict(c)
                d["detail"] = format_conflict(c, lang)
                detailed.append(d)
            preview = bool(payload.get("preview"))
            aborted = on_conflict == "abort" and bool(conflicts)
            out = {"ok": True, "changes": changes, "conflicts": detailed,
                   "conflict_count": len(detailed), "aborted": aborted, "saved": "",
                   "file": str(a_path), "b_file": str(b_path)}
            if preview or aborted:
                out["merged_counts"] = self._counts(merged)
                return out
            val = self._validate(merged, lang)
            if val["errors"]:
                raise GuiError("; ".join(val["errors"]), "invalid", 400, {"validation": val})
            if val["findings"]:
                raise GuiError(self._msg(lang, "err_privacy_block"), "privacy", 400,
                               {"validation": val})
            output = payload.get("output") or str(a_path.with_name("merged.passport.json"))
            out_path = Path(self._abs(output))
            force = bool(payload.get("force"))
            if out_path.exists() and not force:
                raise GuiError(self._msg(lang, "err_exists", path=str(out_path)), "exists", 409,
                               {"path": str(out_path), "conflicts": detailed, "changes": changes})
            if out_path.exists():
                take_snapshot(out_path)
            save_json(out_path, merged)
            out["saved"] = str(out_path)
            out["merged_counts"] = self._counts(merged)
            out["passport"] = self._open_result(str(out_path), merged, out_path, lang)
            s = self.load_settings()
            self._remember_file(s, str(out_path))
            self._write_settings(s)
            return out

    # -------------------------------------------------------------- snapshots
    def snapshots(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            path = Path(self._abs(file))
            if not path.is_file():
                raise GuiError(self._msg(lang, "err_not_found", path=str(path)), "not_found", 404)
            snaps = list_snapshots(path)
            items = []
            for i, snap in enumerate(snaps):
                st = snap.stat()
                items.append({
                    "name": snap.name, "stem": snap.stem, "size": st.st_size,
                    "modified": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                    "latest": i == len(snaps) - 1,
                })
            items.reverse()
            return {"ok": True, "file": str(path), "snapshots": items}

    def snapshot_preview(self, payload):
        """Read a snapshot without touching the live file so users can inspect before restoring."""
        lang = self._ui_lang(payload.get("lang"))
        which = payload.get("which") or ""
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            path = Path(self._abs(file))
            if not path.is_file():
                raise GuiError(self._msg(lang, "err_not_found", path=str(path)), "not_found", 404)
            chosen = None
            for snap in list_snapshots(path):
                if snap.name == which or snap.stem == which:
                    chosen = snap
                    break
            if chosen is None:
                raise GuiError(self._msg(lang, "err_no_snapshot"), "no_snapshot")
            data, err = load_passport_file(str(chosen), lang)
            if err:
                raise GuiError(err, "bad_json")
            st = chosen.stat()
            taken_at = ""
            try:
                dt = datetime.datetime.strptime(chosen.stem, "%Y%m%d-%H%M%S-%f")
                taken_at = dt.isoformat(sep=" ", timespec="seconds")
            except ValueError:
                taken_at = datetime.datetime.fromtimestamp(st.st_mtime).isoformat(sep=" ", timespec="seconds")
            owner = data.get("owner") if isinstance(data, dict) else {}
            owner = owner if isinstance(owner, dict) else {}
            return {"ok": True, "file": str(path), "name": chosen.name, "stem": chosen.stem,
                    "size": st.st_size, "taken_at": taken_at, "data": data,
                    "counts": self._counts(data),
                    "summary": {"owner": owner.get("display_name") or "",
                                "language": owner.get("language") or ""}}

    def restore(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        which = payload.get("which") or ""
        with self._lock:
            file = payload.get("file") or self._resolve_file("")
            path = Path(self._abs(file))
            if not path.is_file():
                raise GuiError(self._msg(lang, "err_not_found", path=str(path)), "not_found", 404)
            restored = restore_snapshot(str(path), which)
            if restored is None:
                raise GuiError(self._msg(lang, "err_no_snapshot"), "no_snapshot")
            data, err = load_passport_file(str(path), lang)
            if err:
                raise GuiError(err, "bad_json")
            return self._open_result(str(path), data, path, lang, {"restored": restored.name})

    # ---------------------------------------------------------------- profiles
    def _profile_list(self, active=None):
        directory = profiles_dir()
        active = active if active is not None else current_profile()
        out = []
        if directory.is_dir():
            for p in sorted(directory.glob("*" + PROFILE_FILE_SUFFIX)):
                name = p.name[:-len(PROFILE_FILE_SUFFIX)]
                try:
                    st = p.stat()
                    size, mtime = st.st_size, datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
                except OSError:
                    size, mtime = 0, ""
                out.append({"name": name, "path": str(p.resolve()), "active": name == active,
                            "size": size, "modified": mtime})
        return out

    def profiles(self, payload=None):
        current = current_profile()
        return {"ok": True, "profiles": self._profile_list(current), "current": current}

    def profile_create(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        name = (payload.get("name") or "").strip()
        with self._lock:
            if not valid_profile_name(name):
                raise GuiError(self._msg(lang, "err_profile_name"), "profile_name")
            target = profile_path(name)
            if target.exists():
                raise GuiError(self._msg(lang, "err_profile_exists", name=name), "profile_exists", 409)
            content_lang = normalize_lang(payload.get("language")) or normalize_lang(lang) or "en"
            from_file = (payload.get("from_file") or "").strip()
            if from_file:
                data, src = self._load(from_file, lang)
                val = self._validate(data, lang)
                if val["errors"]:
                    raise GuiError("; ".join(val["errors"]), "invalid")
                if val["findings"]:
                    raise GuiError(self._msg(lang, "err_privacy_block"), "privacy")
                data = copy.deepcopy(data)
            else:
                data = build_template(content_lang)
                owner = (payload.get("owner") or "").strip()
                if owner:
                    data["owner"]["display_name"] = owner
            save_json(target, data)
            if payload.get("use", True):
                set_current_profile(name)
                s = self.load_settings()
                self._remember_file(s, str(target))
                self._write_settings(s)
            return {"ok": True, "profile": name, "path": str(target),
                    "profiles": self._profile_list(), "current": current_profile()}

    def profile_use(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        name = (payload.get("name") or "").strip()
        with self._lock:
            if not valid_profile_name(name) or not profile_path(name).is_file():
                raise GuiError(self._msg(lang, "err_profile_not_found", name=name),
                               "profile_not_found", 404)
            set_current_profile(name)
            s = self.load_settings()
            self._remember_file(s, str(profile_path(name)))
            self._write_settings(s)
            data, path = self._load(str(profile_path(name)), lang)
            return self._open_result(str(path), data, path, lang,
                                     {"profiles": self._profile_list(name), "current": name})

    def profile_rename(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        old = (payload.get("name") or "").strip()
        new = (payload.get("new_name") or "").strip()
        with self._lock:
            if not valid_profile_name(old) or not profile_path(old).is_file():
                raise GuiError(self._msg(lang, "err_profile_not_found", name=old),
                               "profile_not_found", 404)
            if not valid_profile_name(new):
                raise GuiError(self._msg(lang, "err_profile_name"), "profile_name")
            if new == old:
                return {"ok": True, "unchanged": True, "profiles": self._profile_list(),
                        "current": current_profile()}
            if profile_path(new).exists():
                raise GuiError(self._msg(lang, "err_profile_exists", name=new),
                               "profile_exists", 409)
            os.replace(str(profile_path(old)), str(profile_path(new)))
            was_current = current_profile() == old
            if was_current:
                set_current_profile(new)
                s = self.load_settings()
                self._remember_file(s, str(profile_path(new)))
                s["recent"] = [x for x in s.get("recent", [])
                               if self._abs(x) != self._abs(str(profile_path(old)))]
                self._write_settings(s)
            return {"ok": True, "renamed": old, "to": new, "path": str(profile_path(new)),
                    "was_current": was_current, "settings": self.load_settings(),
                    "profiles": self._profile_list(), "current": current_profile()}

    # ------------------------------------------------------------ file browser
    def fs_list(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        raw_dir = (payload.get("dir") or "").strip()
        base = Path(raw_dir).expanduser() if raw_dir else Path.home()
        try:
            base = base.resolve()
        except OSError:
            base = Path(os.path.abspath(str(base)))
        if base.is_file():
            base = base.parent
        if not base.is_dir():
            raise GuiError(self._msg(lang, "err_not_found", path=str(base)), "not_found", 404)
        dirs, files = [], []
        try:
            entries = list(base.iterdir())
        except OSError as exc:
            raise GuiError(self._msg(lang, "err_permission", msg=str(exc)), "permission", 403)
        for entry in entries:
            try:
                if entry.name.startswith(".") and entry.name not in (".cursorrules", ".windsurfrules"):
                    continue
                if entry.is_dir():
                    # internal snapshot folders are noise for pickers
                    if entry.name.endswith(".snapshots"):
                        continue
                    dirs.append({"name": entry.name, "path": str(entry), "type": "dir"})
                elif entry.is_file() and (entry.suffix.lower() in _FILE_EXTS
                                          or entry.name in (".cursorrules", ".windsurfrules")):
                    st = entry.stat()
                    files.append({"name": entry.name, "path": str(entry), "type": "file",
                                  "size": st.st_size,
                                  "modified": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")})
            except OSError:
                continue
        dirs.sort(key=lambda x: x["name"].lower())
        files.sort(key=lambda x: x["name"].lower())
        parent = str(base.parent) if base.parent != base else ""
        shortcuts = [
            {"key": "home", "path": str(Path.home())},
            {"key": "app_home", "path": str(passport_home())},
            {"key": "cwd", "path": str(Path.cwd())},
        ]
        return {"ok": True, "dir": str(base), "parent": parent,
                "shortcuts": shortcuts, "dirs": dirs[:500], "files": files[:500]}

    def fs_read(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        file = (payload.get("path") or "").strip()
        if not file:
            raise GuiError(self._msg(lang, "err_not_found", path=""), "not_found", 404)
        path = Path(self._abs(file))
        if not path.is_file():
            raise GuiError(self._msg(lang, "err_not_found", path=str(path)), "not_found", 404)
        try:
            if path.stat().st_size > 2 * 1024 * 1024:
                raise GuiError(self._msg(lang, "err_too_large"), "too_large", 413)
        except OSError:
            raise GuiError(self._msg(lang, "err_not_found", path=str(path)), "not_found", 404)
        text, err = read_text_file(str(path), lang)
        if err:
            raise GuiError(err, "decode")
        return {"ok": True, "path": str(path), "text": text, "name": path.name}

    # ---------------------------------------------------------------- system
    def reveal(self, payload):
        lang = self._ui_lang(payload.get("lang"))
        raw = (payload.get("path") or "").strip()
        target = Path(raw).expanduser() if raw else passport_home()
        if target.is_file():
            target = target.parent
        if not target.exists():
            target = target.parent if target.parent.exists() else Path.home()
        try:
            if sys.platform == "win32":
                os.startfile(str(target))  # noqa: S606 - local desktop helper
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
        except Exception as exc:
            raise GuiError(self._msg(lang, "err_reveal", msg=str(exc)), "reveal")
        return {"ok": True, "path": str(target)}

    def quit_app(self, payload=None):
        if self._on_quit:
            threading.Thread(target=self._on_quit, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------- self test
    def set_self_test_report(self, report):
        self.self_test_report = report
        return {"ok": True}
