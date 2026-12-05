"""May the settings move to another deck / note type? Pure logic, no Anki.

Rule: every wk:: tag the add-on wrote must be removable with one
command, and that command only reaches the configured deck + note type. So the
scope may not move away while notes in the old scope still carry wk:: tags in
the open profile: the user removes them first. Changing only the word field,
the counting sources, the panel tags or the daily refresh is always fine.
"""

from __future__ import annotations

from ..i18n import tr
from ..settings import Settings


def scope_changed(old: Settings, new: Settings) -> bool:
    return old.scope != new.scope


def scope_change_problem(old: Settings, new: Settings, tagged_in_old_scope: int) -> str | None:
    """None if saving is fine; otherwise the reason to show the user."""
    if not scope_changed(old, new) or not old.configured or tagged_in_old_scope <= 0:
        return None
    return tr("settings.scope_blocked", deck=old.deck_name, note_type=old.note_type,
              n=tagged_in_old_scope)
