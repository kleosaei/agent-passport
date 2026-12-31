"""Health checks for `passport doctor` (CI / pre-commit friendly)."""
import datetime

from .i18n import normalize_lang, t
from .quota import is_expired
from .validate import parse_date, validate_passport


def run_doctor(data, lang="en", stale_days=30, today=None, extra_patterns=None):
    """Return a report dict: ok, errors, warnings, findings, stale_days.

    ``ok`` is False when there are validation errors or privacy findings;
    warnings (guess/unconfirmed memory, stale memory, expired quota/memory,
    overdue task) do not fail CI but are surfaced.
    """
    today = today or datetime.date.today()
    errors, warnings, findings = validate_passport(data, lang, today=today,
                                                   extra_patterns=extra_patterns)
    owner = data.get("owner") if isinstance(data, dict) else None
    if isinstance(owner, dict) and owner.get("language") and not normalize_lang(owner.get("language")):
        warnings.append(t(lang, "err.unknown_lang", lang=owner.get("language"), supported=""))
    for m in (data.get("memory") if isinstance(data, dict) else None) or []:
        if not isinstance(m, dict) or m.get("confidence") != "unconfirmed":
            continue
        created = parse_date(m.get("date"))
        if created and (today - created).days > stale_days:
            warnings.append(t(lang, "val.memory_stale", id=m.get("id") or "?",
                              days=(today - created).days))
    for q in (data.get("quota") if isinstance(data, dict) else None) or []:
        if isinstance(q, dict) and is_expired(q.get("reset_at"), today):
            warnings.append(t(lang, "doctor.expired_quota", agent=q.get("agent") or "?"))
    return {"ok": not errors and not findings, "errors": errors, "warnings": warnings,
            "findings": findings, "stale_days": stale_days}
