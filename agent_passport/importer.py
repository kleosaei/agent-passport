"""Markdown -> passport importer (front-matter, code fences, ordered and nested lists)."""
import re

from .i18n import normalize_lang, t
from .template import build_template
from .text import guess_text_lang

_SECTION_HINTS = [
    ("red", ("red line", "redline", "红线", "紅線", "禁止", "never", "forbidden",
             "レッドライン", "금지", "línea roja", "ligne rouge", "rote linie", "красн",
             "linha vermelha", "linee rosse", "giới hạn đỏ", "เส้นแดง", "خط أحمر", "קו אדום")),
    ("rejected", ("reject", "否决", "否決", "废弃", "廢棄", "却下", "거부",
                  "rechaz", "rejet", "abgelehnt", "отклон", "rejeitad", "rifiutat",
                  "từ chối", "ถูกปฏิเสธ", "مرفوض", "رفض", "נדחה")),
    ("task", ("task", "todo", "to-do", "任务", "任務", "待办", "待辦", "タスク",
              "할 일", "tarea", "tâche", "aufgabe", "задач", "tarefa", "attività",
              "nhiệm vụ", "งาน", "مهمة", "משימה")),
    ("memory", ("memory", "fact", "记忆", "記憶", "事实", "事實", "メモリ",
                "기억", "memoria", "mémoire", "gedächtnis", "память", "memória",
                "ký ức", "ความจำ", "ذاكرة", "זיכרון")),
    ("skill", ("skill", "技能", "スキル", "스킬", "habilidad", "compétence",
               "fähigkeit", "навык", "habilidade", "abilità", "kỹ năng", "ทักษะ",
               "مهارة", "כישרון", "מיומנות")),
    ("quota", ("quota", "额度", "額度", "配额", "配額", "残量", "한도",
               "cuota", "kontingent", "квот", "cota", "hạn mức", "โควตา", "الحصة", "מכסה")),
    ("ignore", ("checklist", "check list", "清单", "清單", "チェックリスト",
                "체크리스트", "liste de passation", "übergabe", "чек-лист",
                "lista de verificação", "danh sách", "รายการ", "قائمة", "רשימה")),
    ("rule", ("rule", "规则", "規則", "约束", "約束", "preference", "偏好",
              "ルール", "규칙", "regla", "règle", "regel", "правил", "regra",
              "regola", "quy tắc", "กฎ", "قاعدة", "כלל")),
]

_INLINE_PREFIXES = [
    ("task", re.compile(
        r"^(?:任务|任務|待办|待辦|task|todo|to-do|タスク|할\s*일|tarea|tâche|aufgabe|задача|"
        r"tarefa|attività|nhiệm\s*vụ|งาน|مهمة|משימה)\s*[:：]\s*(.+)$", re.I)),
    ("red", re.compile(
        r"^(?:红线|紅線|禁止|red\s*line|never|línea\s*roja|ligne\s*rouge|rote\s*linie|"
        r"красная\s*линия|linha\s*vermelha|linea\s*rossa|giới\s*hạn\s*đỏ|เส้นแดง|"
        r"خط\s*أحمر|קו\s*אדום)\s*[:：]\s*(.+)$", re.I)),
    ("memory", re.compile(
        r"^(?:记忆|記憶|事实|事實|memory|fact|memoria|mémoire|gedächtnis|память|"
        r"memória|ký\s*ức|ความจำ|ذاكرة|זיכרון)\s*[:：]\s*(.+)$", re.I)),
    ("rejected", re.compile(
        r"^(?:否决|否決|废弃|廢棄|rejected|rechazado|rejeté|abgelehnt|отклонено|"
        r"rejeitado|rifiutato|bị\s*từ\s*chối|ถูกปฏิเสธ|مرفوض|נדחה)\s*[:：]\s*(.+)$", re.I)),
]

_NEXT_STEP_RE = re.compile(
    r"^(.*?)\s*[,，;；]\s*(?:下一步|next(?:\s+step)?|次のステップ|次|다음\s*단계|"
    r"siguiente\s+paso|prochaine\s+étape|nächster\s+schritt|следующий\s+шаг|"
    r"próximo\s+passo|prossimo\s+passo|bước\s*tiếp\s*theo|ขั้นตอนถัดไป|"
    r"الخطوة\s*التالية|השלב\s*הבא)"
    r"\s*(?:是|为|為|is|:|：)?\s*(.+)$", re.I)

_QUOTA_RE = re.compile(
    r"^(.+?)\s*[:：]\s*(\d{1,3})\s*%[,\s，]*(free|cheap|paid)?"
    r"(?:[,\s，]+(\d{4}-\d{2}-\d{2}))?", re.I)

_BULLET_RE = re.compile(r"^(\s*)(?:[-*+•]|\d+[.)、]|[一二三四五六七八九十]+[、.])\s+(.*)$")


def _classify_section(heading):
    h = (heading or "").lower()
    for kind, hints in _SECTION_HINTS:
        if any(hint in h for hint in hints):
            return kind
    return ""


def _strip_md(body):
    body = body.replace("**", "").replace("__", "").replace("`", "")
    body = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", body)
    return body.strip()


def _parse_front_matter(lines):
    meta = {}
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line.strip())
        if not m:
            continue
        value = m.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        meta[m.group(1).lower()] = value
    return meta


def import_markdown(text, source):
    """Parse a CLAUDE.md / AGENTS.md / generic markdown file into a passport.

    Handles YAML front matter, fenced code blocks (ignored), ``#`` headings,
    unordered/ordered/Chinese-numbered bullets, nested sub-bullets, multi-line
    continuation text, inline prefixes in 15 languages, checkboxes as tasks,
    ``task, next: ...`` notes and ``doubao: 70% free 2027-01-01`` quota lines.
    """
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    start = 0
    meta = {}
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                meta = _parse_front_matter(lines[1:i])
                start = i + 1
                break
    body_lines = lines[start:]
    lang = normalize_lang(meta.get("language") or meta.get("lang")) or guess_text_lang("\n".join(body_lines)) or "en"
    data = build_template(lang)
    data["memory"], data["rules"], data["tasks"], data["quota"] = [], [], [], []
    data["red_lines"], data["rejected"], data["skills"] = [], [], []
    owner_name = meta.get("display_name") or meta.get("name") or meta.get("owner") or "Imported User"
    data["owner"] = {"display_name": owner_name, "language": lang}
    if meta.get("tone"):
        data["preferences"]["tone"] = meta["tone"]
    if meta.get("report_length"):
        data["preferences"]["report_length"] = meta["report_length"]
    if meta.get("address_as"):
        data["preferences"]["address_as"] = meta["address_as"]

    section = ""
    counters = {"memory": 0, "rules": 0, "tasks": 0}
    in_code = False
    current_indent = None
    last = None  # {"kind", "index", "field"}

    def append_to_last(extra):
        if not last or not extra:
            return False
        kind, idx, field = last["kind"], last["index"], last["field"]
        if kind == "red":
            data["red_lines"][idx] = data["red_lines"][idx] + " " + extra
            return True
        if kind == "rejected":
            data["rejected"][idx]["idea"] += " " + extra
            return True
        if kind == "skill":
            data["skills"][idx]["purpose"] += " " + extra
            return True
        if kind == "rule":
            data["rules"][idx]["action"] += " " + extra
            return True
        if kind == "memory":
            data["memory"][idx]["fact"] += " " + extra
            return True
        if kind == "task":
            data["tasks"][idx]["title"] += " " + extra
            return True
        return False

    def handle_item(body, indent):
        nonlocal last, current_indent
        item = _strip_md(body)
        if not item:
            return
        if indent > (current_indent or 0) and last is not None and section not in ("quota", "ignore"):
            append_to_last(item)
            return
        current_indent = indent
        checkbox = re.match(r"^\[([ xX])\]\s*(.*)$", item)
        checked, body2 = None, item
        if checkbox:
            checked = checkbox.group(1).lower() == "x"
            body2 = checkbox.group(2).strip()
        kind = section
        for prefix_kind, pattern in _INLINE_PREFIXES:
            pm = pattern.match(body2)
            if pm:
                kind = prefix_kind
                body2 = pm.group(1).strip()
                break
        if checked is not None and kind in ("", "task", "rule"):
            kind = "task"
        if kind == "ignore":
            last = None
            return
        if kind == "red":
            data["red_lines"].append(body2)
            last = {"kind": "red", "index": len(data["red_lines"]) - 1, "field": ""}
        elif kind == "rejected":
            data["rejected"].append({"idea": body2, "reason": "", "date": ""})
            last = {"kind": "rejected", "index": len(data["rejected"]) - 1, "field": "idea"}
        elif kind == "skill":
            name = re.split(r"[:：]", body2, 1)[0].strip()
            data["skills"].append({"name": name or body2[:30], "purpose": body2,
                                   "trigger": "", "path": ""})
            last = {"kind": "skill", "index": len(data["skills"]) - 1, "field": "purpose"}
        elif kind == "quota":
            qm = _QUOTA_RE.match(body2)
            if qm and int(qm.group(2)) <= 100:
                data["quota"].append({"agent": qm.group(1).strip(), "plan": "",
                                      "remaining_percent": int(qm.group(2)),
                                      "reset_at": qm.group(4) or "",
                                      "cost_tier": (qm.group(3) or "free").lower(),
                                      "strengths": []})
            last = None
        elif kind == "task":
            ns = _NEXT_STEP_RE.match(body2)
            title, next_step = (ns.group(1).strip(), ns.group(2).strip()) if ns else (body2, "")
            counters["tasks"] += 1
            data["tasks"].append({"id": f"t{counters['tasks']}", "title": title,
                                  "status": "done" if checked else "todo", "next_step": next_step})
            last = {"kind": "task", "index": len(data["tasks"]) - 1, "field": "title"}
        elif kind == "memory":
            counters["memory"] += 1
            data["memory"].append({"id": f"m{counters['memory']}", "fact": body2,
                                   "confidence": "unconfirmed", "source": source, "date": ""})
            last = {"kind": "memory", "index": len(data["memory"]) - 1, "field": "fact"}
        else:
            scene, action = "general", body2
            colon = re.search(r"[:：]", body2)
            if colon and 0 < colon.start() < len(body2) - 1:
                scene = body2[:colon.start()].strip() or "general"
                action = body2[colon.end():].strip()
            counters["rules"] += 1
            data["rules"].append({"id": f"r{counters['rules']}", "scene": scene,
                                  "action": action, "evidence": t(lang, "export.evidence_default"),
                                  "severity": "must"})
            last = {"kind": "rule", "index": len(data["rules"]) - 1, "field": "action"}

    for raw in body_lines:
        stripped = raw.strip()
        if in_code:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_code = False
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code = True
            continue
        if not stripped:
            continue
        if stripped.startswith("#"):
            section = _classify_section(stripped.lstrip("#").strip())
            last = None
            current_indent = None
            continue
        bm = _BULLET_RE.match(raw)
        if bm:
            indent = len(bm.group(1).replace("\t", "    "))
            handle_item(bm.group(2), indent)
            continue
        # Non-bullet lines: inline-prefixed lines act as items, otherwise they
        # continue the previous bullet (multi-line wrapped descriptions).
        cleaned = _strip_md(stripped)
        matched_prefix = False
        for _, pattern in _INLINE_PREFIXES:
            if pattern.match(cleaned):
                matched_prefix = True
                break
        if matched_prefix:
            handle_item(cleaned, 0)
        elif last is not None and section not in ("quota", "ignore"):
            append_to_last(cleaned)
    return data
