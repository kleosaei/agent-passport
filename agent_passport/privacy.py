"""Privacy scanner: block secrets and personal identifiers from passports.

A passport is meant to be shared between agents, so it must never carry
credentials. The scanner is deliberately conservative: a false positive
costs one edit, a false negative leaks a secret to every agent you use.
"""
import json
import os
import re
from pathlib import Path


def _luhn_ok(raw):
    digits = [int(c) for c in raw if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


# (kind id, compiled pattern, validator or None). Kind ids are translated in
# the locale catalogs under "privacy.<kind>".
PATTERNS = [
    ("openai_api_key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}\b"), None),
    ("github_token", re.compile(r"\b(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{20,}\b"), None),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), None),
    ("aws_secret_key", re.compile(r"(?i)\baws[_\s-]?(?:secret|secret[_\s-]?access)[_\s-]?key\s*[:=]\s*[\"']?[A-Za-z0-9/+=]{40}\b"), None),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), None),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), None),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), None),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{16,}"), None),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY(?: BLOCK)?-----"), None),
    ("password_assignment", re.compile(r"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*\S+"), None),
    ("secret_assignment", re.compile(r"(?i)\b(?:api[_-]?key|secret|token|access[_-]?key)\s*[:=]\s*[\"']?[A-Za-z0-9._-]{8,}"), None),
    ("cn_password_assignment", re.compile(r"(?:密码|口令)\s*(?:[:：=]|是|为)\s*\S{4,}"), None),
    ("cn_secret_assignment", re.compile(r"(?:密钥|秘钥|私钥|令牌)\s*(?:[:：=]|是|为)\s*[A-Za-z0-9._\-+/=]{6,}"), None),
    ("china_id_number", re.compile(r"\b[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]\b"), None),
    ("china_mobile_number", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), None),
    ("international_phone_number", re.compile(r"(?<![\w+])\+\d{1,3}[\s-]?\d{6,14}\b"), None),
    ("email_address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), None),
    ("credit_card_number", re.compile(r"\b(?:\d[ -]?){15}\d\b"), _luhn_ok),
    ("verification_code", re.compile(r"(?i)(?:验证码|verification code|otp)\s*[:：]?\s*\d{4,8}\b"), None),
]


def _mask(raw):
    return raw[:4] + "***" if len(raw) > 4 else "***"


def _compile_extra(entries):
    compiled = []
    for entry in entries or []:
        if isinstance(entry, (list, tuple)) and len(entry) == 2:
            kind, pattern = entry
        elif isinstance(entry, dict) and entry.get("pattern"):
            kind, pattern = entry.get("kind", "custom"), entry["pattern"]
        else:
            continue
        if isinstance(pattern, str):
            try:
                pattern = re.compile(pattern)
            except re.error:
                continue
        compiled.append((kind, pattern))
    return compiled


def load_extra_patterns(path=None):
    """Load user-defined privacy patterns.

    Accepts a JSON list of {"kind", "pattern"} or plain text lines with
    ``kind<TAB>regex`` (or just ``regex``). Falls back to the file named by
    the AGENT_PASSPORT_PRIVACY_RULES environment variable.
    """
    if path is None:
        path = os.environ.get("AGENT_PASSPORT_PRIVACY_RULES", "")
    if not path:
        return []
    try:
        content = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    entries = []
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "\t" in line:
                kind, pattern = line.split("\t", 1)
                entries.append({"kind": kind.strip(), "pattern": pattern.strip()})
            else:
                entries.append({"kind": "custom", "pattern": line})
    else:
        if isinstance(parsed, list):
            entries = parsed
    return _compile_extra(entries)


def scan_text(text, extra_patterns=None):
    """Return a list of {'kind', 'preview'} findings. Preview is masked.

    Identical matches are reported once so a repeated secret does not flood
    the report. ``extra_patterns`` adds user-defined rules on top of the
    built-ins (see load_extra_patterns).
    """
    if not text:
        return []
    text = str(text)
    findings = []
    seen = set()
    for kind, pattern, validator in PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0)
            if validator is not None and not validator(raw):
                continue
            key = (kind, raw)
            if key in seen:
                continue
            seen.add(key)
            findings.append({"kind": kind, "preview": _mask(raw)})
    for kind, pattern in _compile_extra(extra_patterns):
        for match in pattern.finditer(text):
            raw = match.group(0)
            key = (kind, raw)
            if key in seen:
                continue
            seen.add(key)
            findings.append({"kind": kind, "preview": _mask(raw)})
    return findings


def scan_obj(obj, extra_patterns=None):
    return scan_text(json.dumps(obj, ensure_ascii=False), extra_patterns)
