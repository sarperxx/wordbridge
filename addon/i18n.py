"""Interface language: English, or Turkish when Anki itself is in Turkish.

Every text the user can see (menus, windows, warnings, reports, the panel)
comes from strings.py through tr(). Log lines are always English, so bug
reports are readable by anyone. tests/test_i18n.py checks that every key has
both languages with the same {placeholders}, and that no Turkish text is left
in the code outside strings.py.
"""

from __future__ import annotations

from .strings import STRINGS

LANGUAGES = ("en", "tr")
_forced: str | None = None  # tests only


def set_language(code: str | None) -> None:
    """Force a language (tests). None = follow Anki again."""
    global _forced
    _forced = code


def language() -> str:
    if _forced in LANGUAGES:
        return _forced
    try:
        from anki.lang import current_lang
    except Exception:
        return "en"
    return "tr" if (current_lang or "").lower().startswith("tr") else "en"


def tr_en(key: str) -> str:
    """The English text of a key, for log lines; a non-key is returned as it is."""
    entry = STRINGS.get(key)
    return entry["en"] if entry else key


def tr(key: str, /, **values) -> str:
    entry = STRINGS[key]
    text = entry.get(language()) or entry["en"]
    return text.format(**values) if values else text
