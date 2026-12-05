"""Add-on settings (config.json). The WaniKani token is never part of them.

Deck, note type and word field have no built-in
default: until the user picks them in the settings window nothing is tagged
(`Settings.configured`). The extra counting sources and the panel's tag rows
are empty by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .i18n import tr


@dataclass(frozen=True)
class CountSource:
    """Extra notes counted in the panel's word total only; never written to."""

    note_type: str
    field: str


@dataclass(frozen=True)
class Settings:
    deck_name: str = ""
    note_type: str = ""
    expression_field: str = ""
    auto_refresh_daily: bool = False
    count_sources: tuple[CountSource, ...] = ()
    panel_tags: tuple[str, ...] = ()

    @property
    def configured(self) -> bool:
        """Deck, note type and word field are all chosen."""
        return bool(self.deck_name and self.note_type and self.expression_field)

    @property
    def scope(self) -> tuple[str, str]:
        """What a write approval is bound to (core/approvals.py)."""
        return (self.deck_name, self.note_type)


_TEXT_KEYS = ("deck_name", "note_type", "expression_field")


def _parse_sources(value: Any, problems: list[str]) -> tuple[CountSource, ...]:
    if not isinstance(value, list):
        problems.append(tr("settings.bad_list", key="count_sources"))
        return ()
    result: list[CountSource] = []
    for item in value:
        note_type = item.get("note_type") if isinstance(item, dict) else None
        field = item.get("field") if isinstance(item, dict) else None
        if (not isinstance(note_type, str) or not note_type.strip()
                or not isinstance(field, str) or not field.strip()):
            problems.append(tr("settings.bad_source"))
            continue
        source = CountSource(note_type.strip(), field.strip())
        if source not in result:
            result.append(source)
    return tuple(result)


def _parse_tags(value: Any, problems: list[str]) -> tuple[str, ...]:
    if not isinstance(value, list):
        problems.append(tr("settings.bad_list", key="panel_tags"))
        return ()
    result: list[str] = []
    for tag in value:
        if not isinstance(tag, str) or not tag.strip() or any(c.isspace() for c in tag.strip()):
            problems.append(tr("settings.bad_tag"))
            continue
        if tag.strip() not in result:
            result.append(tag.strip())
    return tuple(result)


def parse(raw: dict[str, Any] | None) -> tuple[Settings, list[str]]:
    """Return settings plus a list of problems (in the interface language) for the user.

    Unknown keys and wrong types are ignored (the default is kept). A key that
    looks like a token is reported, never read.
    """
    problems: list[str] = []
    values: dict[str, Any] = {}
    for key, value in (raw or {}).items():
        if "token" in key.lower() or "secret" in key.lower():
            problems.append(tr("settings.token_key", key=key))
            continue
        if key in _TEXT_KEYS:
            if not isinstance(value, str):
                problems.append(tr("settings.bad_value", key=key))
                continue
            values[key] = value.strip()
        elif key == "auto_refresh_daily":
            if not isinstance(value, bool):
                problems.append(tr("settings.bad_value", key=key))
                continue
            values[key] = value
        elif key == "count_sources":
            values[key] = _parse_sources(value, problems)
        elif key == "panel_tags":
            values[key] = _parse_tags(value, problems)
        else:
            problems.append(tr("settings.unknown", key=key))
    return Settings(**values), problems


def to_raw(s: Settings) -> dict[str, Any]:
    """The config.json form of the settings (what the settings window saves)."""
    return {
        "deck_name": s.deck_name,
        "note_type": s.note_type,
        "expression_field": s.expression_field,
        "auto_refresh_daily": s.auto_refresh_daily,
        "count_sources": [{"note_type": c.note_type, "field": c.field} for c in s.count_sources],
        "panel_tags": list(s.panel_tags),
    }
