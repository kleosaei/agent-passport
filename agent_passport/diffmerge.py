"""Passport diff and merge with conflict details and strategies."""
import json

from .i18n import t

_SECTIONS = ("memory", "rules", "tasks", "quota", "skills", "rejected")


def item_key(item):
    return item.get("id") or item.get("agent") or item.get("name") or item.get("idea")


def diff_passports(a, b, lang="en"):
    changes = []

    def emit(key, section, item_id):
        changes.append(t(lang, key, section=section, key=item_id))

    for section in _SECTIONS:
        a_by = {item_key(x): x for x in (a.get(section) or []) if isinstance(x, dict)}
        b_by = {item_key(x): x for x in (b.get(section) or []) if isinstance(x, dict)}
        for key in sorted(set(a_by) | set(b_by), key=str):
            if key is None:
                continue
            if key not in a_by:
                emit("diff.added", section, key)
            elif key not in b_by:
                emit("diff.removed", section, key)
            elif a_by[key] != b_by[key]:
                emit("diff.changed", section, key)
    for key in ("owner", "preferences"):
        if a.get(key) != b.get(key):
            emit("diff.changed", key, "")
    for key in ("red_lines", "handoff_checklist"):
        if a.get(key) != b.get(key):
            emit("diff.changed", key, "")
    return changes


def _dump(value, limit=120):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text if len(text) <= limit else text[:limit] + "…"


def merge_passports(a, b, strategy="first"):
    """Merge two passports.

    strategy="first": ``a`` wins conflicts (default); "second": ``b`` wins.
    Returns (merged, conflicts) where each conflict carries section, key,
    kept and dropped values. owner/preferences and list sections differences
    are reported as conflicts too.
    """
    if strategy not in ("first", "second"):
        raise ValueError("strategy must be 'first' or 'second'")
    winner, other = (a, b) if strategy == "first" else (b, a)
    merged = json.loads(json.dumps(winner))
    conflicts = []

    for section in _SECTIONS:
        existing = {item_key(x): x for x in (merged.get(section) or []) if isinstance(x, dict)}
        for item in other.get(section, []) or []:
            if not isinstance(item, dict):
                continue
            key = item_key(item)
            if key is None:
                continue
            if key not in existing:
                merged.setdefault(section, []).append(json.loads(json.dumps(item)))
                existing[key] = item
            elif existing[key] != item:
                conflicts.append({"section": section, "key": key,
                                  "kept": json.loads(json.dumps(existing[key])),
                                  "dropped": json.loads(json.dumps(item))})
    for key in ("owner", "preferences"):
        mine, theirs = winner.get(key), other.get(key)
        if theirs and mine != theirs:
            conflicts.append({"section": key, "key": "",
                              "kept": json.loads(json.dumps(mine)),
                              "dropped": json.loads(json.dumps(theirs))})
        merged[key] = json.loads(json.dumps(mine if mine is not None else (theirs or {})))
    for key in ("red_lines", "handoff_checklist"):
        mine_list = list(merged.get(key, []) or [])
        theirs_list = list(other.get(key, []) or [])
        only_theirs = [x for x in theirs_list if x not in mine_list]
        only_mine = [x for x in mine_list if x not in theirs_list]
        if only_theirs or only_mine:
            conflicts.append({"section": key, "key": "",
                              "kept": mine_list, "dropped": theirs_list})
        for item in only_theirs:
            mine_list.append(item)
        merged[key] = mine_list
    return merged, conflicts


def format_conflict(conflict, lang="en"):
    """Compact kept/dropped detail lines for a conflict."""
    return t(lang, "merge.conflict_detail", section=conflict["section"],
             key=conflict.get("key", ""), kept=_dump(conflict.get("kept")),
             dropped=_dump(conflict.get("dropped")))
