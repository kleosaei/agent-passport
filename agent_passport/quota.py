"""Quota-based agent recommendation (expiry-aware)."""
import datetime

from .text import strength_matches
from .validate import COST_PENALTY, parse_date


def is_expired(reset_at, today=None):
    today = today or datetime.date.today()
    reset = parse_date(reset_at)
    return bool(reset and reset < today)


def recommend_agent(data, task_text="", today=None):
    """Score agents by remaining quota, cost tier and strength match.

    A quota entry whose ``reset_at`` date is in the past is treated as having
    0% remaining (marked expired=True). ``plan`` is carried through to the
    result for display/automation.
    """
    today = today or datetime.date.today()
    scored = []
    for q in data.get("quota", []) or []:
        if not isinstance(q, dict):
            continue
        expired = is_expired(q.get("reset_at"), today)
        remaining = q.get("remaining_percent", 0)
        if isinstance(remaining, bool) or not isinstance(remaining, (int, float)):
            remaining = 0
        effective = 0 if expired else remaining
        score = float(effective) - COST_PENALTY.get(q.get("cost_tier"), 25)
        matched = [s for s in q.get("strengths", []) or [] if strength_matches(s, task_text)]
        score += 30 * len(matched)
        scored.append({"agent": q.get("agent"), "score": round(score, 1),
                       "remaining_percent": q.get("remaining_percent"),
                       "cost_tier": q.get("cost_tier"), "plan": q.get("plan", ""),
                       "expired": expired,
                       "matched_strengths": matched,
                       "reset_at": q.get("reset_at", "")})
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored
