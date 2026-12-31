"""Passport template builder."""
from .i18n import normalize_lang, t


def build_template(lang="en"):
    """Return an init template localized into ``lang``."""
    lang = normalize_lang(lang) or "en"
    L = lambda key: t(lang, key)
    return {
        "passport_version": "1.0",
        "owner": {"display_name": L("tpl.owner_name"), "language": lang},
        "preferences": {"address_as": "", "tone": L("tpl.tone"),
                        "report_length": L("tpl.report_length")},
        "memory": [{"id": "m1", "fact": L("tpl.memory_fact"),
                    "confidence": "verified", "source": "user", "date": "2026-01-01"}],
        "rules": [{"id": "r1", "scene": L("tpl.rule_scene"),
                   "action": L("tpl.rule_action"),
                   "evidence": L("tpl.rule_evidence"), "severity": "must"}],
        "red_lines": [L("tpl.red_line")],
        "skills": [],
        "tasks": [{"id": "t1", "title": L("tpl.task_title"), "status": "todo", "next_step": ""}],
        "rejected": [],
        "quota": [{"agent": "example-agent", "plan": "free", "remaining_percent": 100,
                   "reset_at": "", "cost_tier": "free", "strengths": ["coding"]}],
        "handoff_checklist": [L("tpl.checklist_1"), L("tpl.checklist_2")],
    }
