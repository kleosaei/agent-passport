"""Prompt-pack export renderer (multilingual, supports redaction + size budget)."""
from .i18n import normalize_lang, t

TARGETS = ["claude", "codex", "deepseek", "doubao", "generic", "cursor", "windsurf", "gemini"]

HEADER_NAMES = {
    "claude": "CLAUDE.md",
    "codex": "AGENTS.md",
    "cursor": "Cursor Rules",
    "windsurf": "Windsurf Rules",
    "gemini": "GEMINI.md",
}

TARGET_FILES = {
    "claude": "CLAUDE.md",
    "codex": "AGENTS.md",
    "gemini": "GEMINI.md",
    "cursor": ".cursorrules",
    "windsurf": ".windsurfrules",
}

# Sections removed by ``export --redact`` (safe to hand to a less trusted agent).
REDACT_EXCLUDE = ("memory", "skills", "rejected", "quota")

SECTION_ORDER = ("memory", "rules", "red_lines", "skills", "tasks", "rejected", "checklist")


def default_output_name(target):
    return TARGET_FILES.get(target, f"passport-export-{target}.md")


def render_export(data, target, lang=None, exclude=None, max_chars=None):
    lang = normalize_lang(lang) or normalize_lang((data.get("owner") or {}).get("language")) or "en"
    owner = data.get("owner") or {}
    prefs = data.get("preferences") or {}
    L = lambda key, **kw: t(lang, key, **kw)
    excluded = {str(x).strip().lower() for x in (exclude or []) if str(x).strip()}

    def build(skip):
        lines = []
        header_name = HEADER_NAMES.get(target)
        if header_name:
            lines += [L("export.hdr_generated", name=header_name), ""]
        else:
            lines += [L("export.hdr_prompt", target=target), ""]
        lines += [L("export.assist", name=owner.get("display_name") or "the user"),
                  L("export.meta", language=owner.get("language", "en"), tone=prefs.get("tone", "")),
                  L("export.reports", length=prefs.get("report_length", "")), ""]
        if prefs.get("address_as"):
            lines += [L("export.address", name=prefs["address_as"]), ""]
        if "memory" not in skip:
            lines.append(L("export.sec_memory"))
            for m in data.get("memory", []) or []:
                lines.append(L("export.memory_line", confidence=m.get("confidence"), fact=m.get("fact"),
                               source=m.get("source", "?"), date=m.get("date", "?")))
            lines.append("")
        if "rules" not in skip:
            lines.append(L("export.sec_rules"))
            for r in data.get("rules", []) or []:
                lines.append(L("export.rule_line", scene=r.get("scene"), action=r.get("action"),
                               evidence=r.get("evidence") or L("export.evidence_default")))
            lines.append("")
        if "red_lines" not in skip:
            lines.append(L("export.sec_red"))
            lines += [f"- {x}" for x in data.get("red_lines", []) or []]
            lines.append("")
        if "skills" not in skip and data.get("skills"):
            lines.append(L("export.sec_skills"))
            lines += [L("export.skill_line", name=s.get("name"), purpose=s.get("purpose"),
                        trigger=s.get("trigger", "")) for s in data["skills"]]
            lines.append("")
        if "tasks" not in skip:
            lines.append(L("export.sec_tasks"))
            for task in data.get("tasks", []) or []:
                if task.get("status") in ("todo", "doing", "parked"):
                    line = f"- [{task.get('status')}] {task.get('title')}"
                    if task.get("next_step"):
                        line += L("export.task_next", step=task.get("next_step"))
                    lines.append(line)
            lines.append("")
        if "rejected" not in skip and data.get("rejected"):
            lines.append(L("export.sec_rejected"))
            lines += [L("export.rejected_line", idea=x.get("idea"), reason=x.get("reason", ""))
                      for x in data["rejected"]]
            lines.append("")
        if "checklist" not in skip:
            lines.append(L("export.sec_checklist"))
            lines += [f"- [ ] {x}" for x in data.get("handoff_checklist", []) or []]
            lines.append("")
        return "\n".join(lines).rstrip("\n") + "\n"

    text = build(excluded)
    if max_chars and len(text) > max_chars:
        # Drop optional sections from lowest priority until the pack fits.
        for optional in ("skills", "rejected", "memory", "checklist"):
            if optional in excluded:
                continue
            excluded.add(optional)
            text = build(excluded)
            if len(text) <= max_chars:
                return text
        if len(text) > max_chars:
            cut = text[:max(1, max_chars - 2)]
            newline = cut.rfind("\n")
            if newline > 0:
                cut = cut[:newline]
            candidate = cut + "\n…"
            if len(candidate) > max_chars:
                candidate = text[:max_chars]
            return candidate
    return text
