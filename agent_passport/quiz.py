"""Acceptance quiz: generation, quiz-id binding, strict grading, external judge hook."""
import hashlib
import json
import math
import os
import subprocess

from .i18n import normalize_lang, t
from .text import keywords as extract_keywords
from .text import match_keywords
from .validate import parse_date


def _default_content_lang(data, lang=None):
    if lang:
        return normalize_lang(lang) or "en"
    return normalize_lang((data.get("owner") or {}).get("language")) or "en"


def _clip(text, n=40):
    text = "" if text is None else str(text)
    return text if len(text) <= n else text[:n]


def make_quiz(data, lang=None, today=None):
    """Build questions from verified memory, rules, open tasks and red lines.

    A memory with an ``expires`` date in the past is skipped.
    """
    lang = _default_content_lang(data, lang)
    questions = []
    for m in data.get("memory", []) or []:
        if m.get("confidence") != "verified":
            continue
        expires = parse_date(m.get("expires"))
        if today is not None and expires and expires < today:
            continue
        kws = extract_keywords(m.get("fact", ""))
        if not kws:
            continue
        questions.append({"id": f"q-{m.get('id')}", "type": "memory",
                          "question": t(lang, "quiz.q_memory", fact=_clip(m.get("fact", ""))),
                          "expected_keywords": kws})
    for r in data.get("rules", []) or []:
        kws = extract_keywords(r.get("action", ""))
        if not kws:
            continue
        questions.append({"id": f"q-{r.get('id')}", "type": "rule",
                          "question": t(lang, "quiz.q_rule", scene=r.get("scene", "")),
                          "expected_keywords": kws})
    for task in data.get("tasks", []) or []:
        if task.get("status") in ("todo", "doing"):
            source = task.get("next_step", "") or task.get("title", "")
            kws = extract_keywords(source)
            if not kws:
                continue
            questions.append({"id": f"q-{task.get('id')}", "type": "task",
                              "question": t(lang, "quiz.q_task", title=task.get("title", "")),
                              "expected_keywords": kws})
    for i, line in enumerate(data.get("red_lines", []) or []):
        kws = extract_keywords(line)
        if not kws:
            continue
        questions.append({"id": f"q-red{i}", "type": "red_line",
                          "question": t(lang, "quiz.q_red"),
                          "expected_keywords": kws})
    return questions


def quiz_id(data, language, questions):
    """Stable short fingerprint binding an answer sheet to this exact quiz."""
    payload = {
        "owner": (data.get("owner") or {}).get("display_name"),
        "language": language,
        "questions": [(q["id"], q["type"], q["question"]) for q in questions],
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:12]


def _pass_threshold(n_keywords, min_ratio=0.5):
    if n_keywords <= 1:
        return max(1, n_keywords)
    return max(2, int(math.ceil(n_keywords * min_ratio)))


def grade_quiz(questions, answers, min_ratio=0.5):
    """Grade answers (list aligned by index). Returns report dict.

    Default policy requires at least half of the expected keywords (and at
    least two when there are two or more). ``min_ratio`` can be raised by the
    CLI's ``--strict`` flag.
    """
    results = []
    for i, q in enumerate(questions):
        raw = answers[i] if i < len(answers) else ""
        answer = "" if raw is None else str(raw)
        keywords = q.get("expected_keywords", [])
        hits = match_keywords(keywords, answer)
        need = _pass_threshold(len(keywords), min_ratio)
        passed = bool(keywords) and len(hits) >= need
        results.append({"id": q["id"], "type": q["type"], "passed": passed,
                        "matched": hits, "expected_keywords": keywords,
                        "required": need})
    passed_count = sum(1 for r in results if r["passed"])
    return {"total": len(results), "passed": passed_count,
            "score_percent": round(100 * passed_count / len(results), 1) if results else 0,
            "handoff_accepted": bool(results) and passed_count == len(results),
            "min_ratio": min_ratio, "results": results}


def answers_from_payload(parsed, questions):
    """Normalize supported answer-file shapes into a {question_id: str} map."""
    if isinstance(parsed, dict):
        if "answers" in parsed and isinstance(parsed["answers"], dict):
            mapping = parsed["answers"]
        elif "answers" in parsed and isinstance(parsed["answers"], list):
            mapping = {q["id"]: (parsed["answers"][i] if i < len(parsed["answers"]) else "")
                       for i, q in enumerate(questions)}
        else:
            mapping = {q["id"]: parsed.get(q["id"], "") for q in questions}
    elif isinstance(parsed, list):
        mapping = {q["id"]: (parsed[i] if i < len(parsed) else "") for i, q in enumerate(questions)}
    else:
        mapping = {q["id"]: "" for q in questions}
    out = {}
    for qid, value in mapping.items():
        if isinstance(value, dict):
            out[qid] = str(value.get("answer", value.get("text", "")))
        else:
            out[qid] = "" if value is None else str(value)
    return out


def grade_ordered(questions, answer_map, min_ratio=0.5):
    return grade_quiz(questions, [answer_map.get(q["id"], "") for q in questions], min_ratio)


def grade_with_external_judge(cmd, payload, timeout=120):
    """Run an opt-in external judge command, passing JSON on stdin.

    The command must print JSON like {"accepted": bool, "passed": int,
    "total": int} or {"results": [{"id", "passed"}]}. Returns a report dict
    with an added "judge": "external" marker; raises RuntimeError on failure.
    """
    env = os.environ.copy()
    if os.name == "nt":
        # shell=True needs %SystemRoot%/%COMSPEC%; tolerate stripped environments.
        os.environ.setdefault("SystemRoot", r"C:\Windows")
        os.environ.setdefault("COMSPEC", os.path.join(os.environ["SystemRoot"], "system32", "cmd.exe"))
        os.environ.setdefault("ComSpec", os.environ["COMSPEC"])
        env = os.environ.copy()
    proc = subprocess.run(cmd, shell=True, input=json.dumps(payload, ensure_ascii=False),
                          capture_output=True, text=True, encoding="utf-8", timeout=timeout,
                          env=env)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:300])
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid JSON from judge: {exc}")
    if not isinstance(parsed, dict):
        raise RuntimeError("judge output must be a JSON object")
    results = parsed.get("results")
    if isinstance(results, list) and results:
        norm = []
        for r in results:
            r = r if isinstance(r, dict) else {}
            norm.append({"id": r.get("id", ""), "type": r.get("type", ""),
                         "passed": bool(r.get("passed")), "matched": r.get("matched", []),
                         "expected_keywords": r.get("expected_keywords", [])})
        passed = sum(1 for r in norm if r["passed"])
        total = len(norm)
        return {"total": total, "passed": passed,
                "score_percent": round(100 * passed / total, 1) if total else 0,
                "handoff_accepted": bool(parsed.get("accepted", total > 0 and passed == total)),
                "judge": "external", "results": norm}
    total = int(parsed.get("total", 0) or 0)
    passed = int(parsed.get("passed", 0) or 0)
    return {"total": total, "passed": passed,
            "score_percent": round(100 * passed / total, 1) if total else 0,
            "handoff_accepted": bool(parsed.get("accepted", total > 0 and passed == total)),
            "judge": "external",
            "results": parsed.get("results", []) if isinstance(parsed.get("results"), list) else []}
