"""Localization helpers for the desktop GUI (15 languages, JSON resources).

UI strings live in ``gui/locales/<code>.json``. Missing keys fall back to
English and finally to the key itself, so a partial translation never breaks
the interface.
"""
import json
from pathlib import Path

from .i18n import SUPPORTED_LANGS, is_rtl, normalize_lang

LOCALES_DIR = Path(__file__).resolve().parent / "gui" / "locales"

_CACHE = {}


def load_gui_catalogs():
    """Load all GUI catalogs once (from disk the first time)."""
    if _CACHE:
        return _CACHE
    loaded = {}
    for code in SUPPORTED_LANGS:
        path = LOCALES_DIR / f"{code}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        loaded[code] = data if isinstance(data, dict) else {}
    _CACHE.update(loaded)
    return _CACHE


def clear_cache():
    _CACHE.clear()


def gui_catalog(lang):
    catalogs = load_gui_catalogs()
    code = normalize_lang(lang)
    if code not in catalogs:
        return dict(catalogs.get("en", {}))
    merged = dict(catalogs.get("en", {}))
    merged.update({k: v for k, v in catalogs.get(code, {}).items() if isinstance(v, str)})
    return merged


def gui_catalogs_all():
    return {code: gui_catalog(code) for code in SUPPORTED_LANGS}


def gui_text(lang, key, /, **kwargs):
    catalog = gui_catalog(lang)
    text = catalog.get(key)
    if text is None:
        text = load_gui_catalogs().get("en", {}).get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def language_info():
    from .i18n import LANGUAGE_NAMES
    return [{"code": code, "name": LANGUAGE_NAMES.get(code, code), "rtl": is_rtl(code)}
            for code in SUPPORTED_LANGS]
