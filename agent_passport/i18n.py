"""Multi-language support (stdlib only, catalogs live in locales/*.json).

Languages: English, Simplified Chinese, Traditional Chinese, Japanese, Korean,
Spanish, French, German, Russian, Portuguese, Italian, Vietnamese, Thai,
Arabic (RTL) and Hebrew (RTL).

Language resolution:
  * ``--lang`` flag wins.
  * else ``AGENT_PASSPORT_LANG`` environment variable.
  * UI messages fall back to the operating system locale (English if unknown).
  * Generated content (exported prompt packs, acceptance quizzes, init template)
    follows the passport's ``owner.language`` when no explicit language is given.
"""
import json
import os
import sys
from pathlib import Path

SUPPORTED_LANGS = ["en", "zh-CN", "zh-TW", "ja", "ko", "es", "fr", "de", "ru",
                   "pt", "it", "vi", "th", "ar", "he"]

RTL_LANGS = {"ar", "he"}

LANGUAGE_NAMES = {
    "en": "English",
    "zh-CN": "简体中文",
    "zh-TW": "繁體中文",
    "ja": "日本語",
    "ko": "한국어",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "ru": "Русский",
    "pt": "Português",
    "it": "Italiano",
    "vi": "Tiếng Việt",
    "th": "ไทย",
    "ar": "العربية",
    "he": "עברית",
}

_ALIASES = {
    "en": "en", "en-us": "en", "en-gb": "en", "english": "en",
    "zh": "zh-CN", "zh-cn": "zh-CN", "zh-hans": "zh-CN", "zh-sg": "zh-CN",
    "zh-tw": "zh-TW", "zh-hk": "zh-TW", "zh-mo": "zh-TW", "zh-hant": "zh-TW",
    "ja": "ja", "ja-jp": "ja", "japanese": "ja",
    "ko": "ko", "ko-kr": "ko", "korean": "ko",
    "es": "es", "es-es": "es", "es-mx": "es", "spanish": "es",
    "fr": "fr", "fr-fr": "fr", "french": "fr",
    "de": "de", "de-de": "de", "german": "de",
    "ru": "ru", "ru-ru": "ru", "russian": "ru",
    "pt": "pt", "pt-br": "pt", "pt-pt": "pt", "portuguese": "pt",
    "it": "it", "it-it": "it", "italian": "it",
    "vi": "vi", "vi-vn": "vi", "vietnamese": "vi",
    "th": "th", "th-th": "th", "thai": "th",
    "ar": "ar", "ar-sa": "ar", "ar-eg": "ar", "arabic": "ar",
    "he": "he", "he-il": "he", "iw": "he", "hebrew": "he",
}

_LANGUAGE_WORDS = (
    ("chinese", None), ("japanese", "ja"), ("korean", "ko"),
    ("spanish", "es"), ("french", "fr"), ("german", "de"),
    ("russian", "ru"), ("portuguese", "pt"), ("italian", "it"),
    ("vietnamese", "vi"), ("thai", "th"), ("arabic", "ar"),
    ("hebrew", "he"),
)


def normalize_lang(tag):
    """Map a BCP-47 / locale / human tag to a supported code, or '' if unknown."""
    if not tag:
        return ""
    s = str(tag).strip().lower().replace("_", "-")
    if not s:
        return ""
    if s in _ALIASES:
        return _ALIASES[s]
    if s.startswith(("zh-hant", "zh-tw", "zh-hk", "zh-mo")):
        return "zh-TW"
    if s.startswith("zh"):
        if any(k in s for k in ("traditional", "taiwan", "hong kong", "hongkong")):
            return "zh-TW"
        return "zh-CN"
    for word, code in _LANGUAGE_WORDS:
        if word in s:
            if code:
                return code
            if any(k in s for k in ("traditional", "taiwan", "hong kong", "hongkong")):
                return "zh-TW"
            return "zh-CN"
    base = s.split("-")[0]
    return _ALIASES.get(base, "")


def detect_system_lang():
    """Best-effort OS/terminal language without touching the AGENT_PASSPORT_LANG var."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        lang = normalize_lang(os.environ.get(var, ""))
        if lang:
            return lang
    if sys.platform == "win32":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
                lang = normalize_lang(buf.value)
                if lang:
                    return lang
        except Exception:
            pass
    try:
        import locale
        loc = locale.getlocale()[0]
        if loc:
            lang = normalize_lang(loc)
            if lang:
                return lang
    except Exception:
        pass
    return "en"


def resolve_ui_lang(explicit=None):
    forced = normalize_lang(explicit) or normalize_lang(os.environ.get("AGENT_PASSPORT_LANG", ""))
    return forced or detect_system_lang()


def resolve_content_lang(explicit=None, owner_language=None):
    return (normalize_lang(explicit)
            or normalize_lang(owner_language)
            or normalize_lang(os.environ.get("AGENT_PASSPORT_LANG", ""))
            or detect_system_lang())


def is_rtl(lang):
    return normalize_lang(lang) in RTL_LANGS


_LOCALES_DIR = Path(__file__).resolve().parent / "locales"


def _load_catalogs():
    loaded = {}
    for code in SUPPORTED_LANGS:
        path = _LOCALES_DIR / f"{code}.json"
        loaded[code] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


CATALOGS = _load_catalogs()


def t(lang, message_key, /, **kwargs):
    """Translate ``message_key`` into ``lang`` with English fallback and ``str.format``.

    ``lang`` and ``message_key`` are positional-only so message placeholders
    named ``lang`` or ``key`` do not collide with them.
    """
    catalog = CATALOGS.get(lang) or CATALOGS["en"]
    text = catalog.get(message_key)
    if text is None:
        text = CATALOGS["en"].get(message_key, message_key)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return text


def unit(lang, name, count):
    """Localized pluralized unit word.

    Catalog values use ``one|other`` (or ``one|few|many`` for Russian).
    """
    raw = t(lang, "unit." + name)
    parts = raw.split("|")
    if len(parts) == 1:
        return raw
    try:
        n = abs(int(count))
    except (TypeError, ValueError):
        return parts[-1]
    if len(parts) >= 3 and lang == "ru":
        mod10, mod100 = n % 10, n % 100
        if mod10 == 1 and mod100 != 11:
            return parts[0]
        if 2 <= mod10 <= 4 and not 12 <= mod100 <= 14:
            return parts[1]
        return parts[2]
    return parts[0] if n == 1 else parts[-1]


def privacy_label(lang, kind):
    key = "privacy." + kind
    value = t(lang, key)
    return kind if value == key else value
