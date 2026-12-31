"""Passport validation (structure + localized diagnostics + privacy scan)."""
import datetime
import re

from .i18n import t
from .privacy import scan_obj
from .schema import schema_errors

CONFIDENCE = {"verified", "unconfirmed", "guess"}
TASK_STATUS = {"todo", "doing", "done", "cancelled", "parked"}
SEVERITY = {"must", "should"}
COST_PENALTY = {"free": 0, "cheap": 10, "paid": 25}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def parse_date(value, default=None):
    """Parse YYYY-MM-DD (or ISO datetime prefix); return date or default."""
    if not value:
        return default
    m = _DATE_RE.match(str(value).strip())
    if not m:
        return default
    try:
        return datetime.date.fromisoformat(m.group(0))
    except ValueError:
        return default


def validate_passport(data, lang="en", today=None, extra_patterns=None):
    """Return (errors, warnings, privacy_findings)."""
    T = lambda key, **kw: t(lang, key, **kw)
    today = today or datetime.date.today()
    errors, warnings = [], []
    if not isinstance(data, dict):
        return [T("val.not_object")], [], []
    if data.get("passport_version") != "1.0":
        errors.append(T("val.version"))
    owner = data.get("owner")
    if not isinstance(owner, dict) or not owner.get("display_name"):
        errors.append(T("val.owner_name"))

    def section_items(name):
        value = data.get(name)
        if value is None:
            return []
        if not isinstance(value, list):
            errors.append(T("val.section_list", section=name))
            return []
        items = []
        for item in value:
            if isinstance(item, dict):
                items.append(item)
            else:
                errors.append(T("val.item_not_object", section=name))
        return items

    seen_ids = set()

    def check_id(section, item):
        ident = item.get("id")
        if not ident:
            errors.append(T("val.missing_field", section=section, id="?", field="id"))
            return None
        if ident in seen_ids:
            errors.append(T("val.duplicate_id", id=ident))
        seen_ids.add(ident)
        return ident

    for item in section_items("memory"):
        ident = check_id("memory", item)
        if not item.get("fact"):
            errors.append(T("val.missing_field", section="memory", id=ident or "?", field="fact"))
        if item.get("confidence") not in CONFIDENCE:
            errors.append(T("val.memory_confidence", allowed=sorted(CONFIDENCE), id=ident or "?"))
        if item.get("confidence") == "guess":
            warnings.append(T("val.memory_guess_warn", id=ident or "?"))
        expires = parse_date(item.get("expires"))
        if expires and expires < today:
            warnings.append(T("val.memory_expired", id=ident or "?", date=expires.isoformat()))

    for rule in section_items("rules"):
        ident = check_id("rules", rule)
        for field in ("scene", "action"):
            if not rule.get(field):
                errors.append(T("val.missing_field", section="rule", id=ident or "?", field=field))
        if rule.get("severity") is not None and rule.get("severity") not in SEVERITY:
            errors.append(T("val.rule_severity", id=ident or "?", allowed=sorted(SEVERITY)))

    for task in section_items("tasks"):
        ident = check_id("tasks", task)
        if not task.get("title"):
            errors.append(T("val.missing_field", section="task", id=ident or "?", field="title"))
        if task.get("status") not in TASK_STATUS:
            errors.append(T("val.task_status", id=ident or "?", allowed=sorted(TASK_STATUS)))
        due = parse_date(task.get("due"))
        if due and due < today and task.get("status") in ("todo", "doing"):
            warnings.append(T("val.task_overdue", id=ident or "?", date=due.isoformat()))

    for quota in section_items("quota"):
        agent = quota.get("agent")
        if not agent:
            errors.append(T("val.missing_field", section="quota", id="?", field="agent"))
        pct = quota.get("remaining_percent")
        if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0 <= pct <= 100:
            errors.append(T("val.quota_percent", agent=agent or "?"))
        if quota.get("cost_tier") not in COST_PENALTY:
            errors.append(T("val.quota_tier", agent=agent or "?"))

    for skill in section_items("skills"):
        for field in ("name", "purpose"):
            if not skill.get(field):
                errors.append(T("val.missing_field", section="skill", id=skill.get("name") or "?", field=field))

    for item in section_items("rejected"):
        if not item.get("idea"):
            errors.append(T("val.missing_field", section="rejected", id="?", field="idea"))

    for name in ("red_lines", "handoff_checklist"):
        value = data.get(name)
        if value is not None and not isinstance(value, list):
            errors.append(T("val.section_list", section=name))

    if not data.get("red_lines"):
        warnings.append(T("val.no_red_lines"))

    # Schema is the source of truth; only add schema findings when the manual
    # pass did not already flag anything (keeps diagnostics friendly + catches drift).
    if not errors:
        for msg in schema_errors(data):
            errors.append(T("val.schema", msg))
    return errors, warnings, scan_obj(data, extra_patterns)
