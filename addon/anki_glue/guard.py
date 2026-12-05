"""The guard: the only code in the add-on that may write to a note.

Rules enforced here:
- Only tags starting with `wk::` are added, changed or removed.
- Fields, other tags (`is`, `yomitan`, `leech`, ...), the note type, cards and
  decks are never touched. Nothing is deleted.
- Only notes of the configured note type whose cards are *all* in the
  configured deck are written.
- Write lock: writing is allowed only
  for a collection the user has approved from the Tools menu (core/approvals.py),
  and only while the settings still name the deck and note type it was
  approved for.
  The guard reads the collection's own file path, not anything the caller
  says, so a caller cannot talk it into writing to another profile. No
  approval store configured, an unreadable path or an unreadable approval
  file all mean locked (the default is closed). Only main.py's approval dialog
  may grant or revoke approval (checked by tests/test_code_scan.py).

Callers pass note ids, never Note objects: the guard loads a fresh copy of the
note from the collection and changes only its tag list, so an in-memory note
with edited fields can never be saved through here.
"""

from __future__ import annotations

import os
import unicodedata
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Iterable, Mapping

if TYPE_CHECKING:  # pragma: no cover
    from anki.collection import Collection
    from anki.notes import Note

    from ..settings import Settings

from ..core.approvals import ApprovalStore, approval_key
from ..i18n import tr

TAG_PREFIX = "wk::"

# Set once by main.setup() (and by the tests). None = nothing may be written.
_approvals: ApprovalStore | None = None


class GuardError(Exception):
    """A write was refused because it would break the rules."""


class WritesDisabled(GuardError):
    """Writing is locked for this profile."""


def profile_of(col: "Collection") -> str | None:
    """Profile folder name of the collection file, or None if it cannot be read."""
    try:
        path = col.path
    except Exception:
        return None
    if not path or os.path.basename(path) != "collection.anki2":
        return None
    return unicodedata.normalize("NFC", os.path.basename(os.path.dirname(path)))


def configure_approvals(store: ApprovalStore | None) -> None:
    global _approvals
    _approvals = store


def collection_key(col: "Collection") -> str | None:
    """Approval key of the collection, read from its own file path."""
    try:
        path = col.path
    except Exception:
        return None
    return approval_key(path)


def writes_allowed(col: "Collection", settings: "Settings") -> bool:
    """Approved for this collection and for the configured deck + note type."""
    store = _approvals
    if store is None or not settings.configured:
        return False
    key = collection_key(col)
    return key is not None and store.is_approved(key, settings.scope)


def is_wk_tag(tag: str) -> bool:
    # Anki treats tags case-insensitively.
    return tag.lower().startswith(TAG_PREFIX)


def validate_wk_tags(tags: Iterable[str]) -> list[str]:
    """Check that every tag is a well-formed `wk::` tag; return them deduplicated."""
    result: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        if not isinstance(tag, str):
            raise GuardError(f"Tag is not text: {tag!r}")
        if not is_wk_tag(tag):
            raise GuardError(f"Only 'wk::' tags may be written: {tag!r}")
        if len(tag) <= len(TAG_PREFIX) or any(ch.isspace() for ch in tag):
            raise GuardError(f"Invalid tag: {tag!r}")
        if tag.endswith("::") or ":::" in tag:
            raise GuardError(f"Invalid tag: {tag!r}")
        key = tag.lower()
        if key not in seen:
            seen.add(key)
            result.append(tag)
    return result


def plan_tags(current: list[str], new_wk_tags: Iterable[str]) -> list[str] | None:
    """New full tag list for a note, or None when nothing would change.

    Non-`wk::` tags are kept exactly as they are, in the same order.
    """
    wanted = validate_wk_tags(new_wk_tags)
    kept = [t for t in current if not is_wk_tag(t)]
    old_wk = [t for t in current if is_wk_tag(t)]
    if sorted(t.lower() for t in old_wk) == sorted(t.lower() for t in wanted) and (
        len(old_wk) == len(set(t.lower() for t in old_wk))
    ):
        return None
    result = kept + sorted(wanted, key=str.lower)
    # Defensive re-check of the invariant.
    if [t for t in result if not is_wk_tag(t)] != kept:
        raise GuardError("Internal error: tags other than wk:: would have changed.")
    return result


@dataclass(frozen=True)
class ScopeResult:
    ok: bool
    reason: str  # Turkish, shown to the user


def check_scope(col: "Collection", note: "Note", settings: "Settings") -> ScopeResult:
    """Is this note one the add-on may write to?"""
    notetype = note.note_type()
    if notetype is None or notetype.get("name") != settings.note_type:
        name = notetype.get("name") if notetype else "?"
        return ScopeResult(False, tr("scope.note_type", name=name))
    cards = note.cards()
    if not cards:
        return ScopeResult(False, tr("scope.no_cards"))
    for card in cards:
        # A card in a filtered deck still belongs to its home deck (odid).
        home_deck_id = card.odid or card.did
        if col.decks.name(home_deck_id) != settings.deck_name:
            return ScopeResult(False, tr("scope.other_deck"))
    return ScopeResult(True, tr("scope.ok"))


@dataclass
class ApplyResult:
    changed: list[int] = field(default_factory=list)
    unchanged: list[int] = field(default_factory=list)
    skipped: dict[int, str] = field(default_factory=dict)
    # OpChanges for Anki's CollectionOp (None when nothing was saved).
    changes: Any = None


def apply_wk_tags(
    col: "Collection",
    wanted: Mapping[int, Iterable[str]],
    settings: "Settings",
    undo_label: str | None = None,
) -> ApplyResult:
    """Set the `wk::` tags of the given notes (note id -> wanted wk:: tags).

    An empty list removes all `wk::` tags of that note. Notes outside the scope
    are skipped. Unchanged notes are not saved. All changed notes are saved in
    one call, as one undo step named `undo_label` (default: strings "undo.tags").
    """
    if not writes_allowed(col, settings):
        raise WritesDisabled(tr("approval.disabled", profile=profile_of(col) or "?"))
    # Validate everything before touching anything.
    plans_input: dict[int, list[str]] = {}
    for note_id, tags in wanted.items():
        if isinstance(note_id, bool) or not isinstance(note_id, int):
            raise GuardError(
                "The guard accepts note ids only, never Note objects."
            )
        if isinstance(tags, str):
            raise GuardError("Etiketler liste olarak verilmeli.")
        plans_input[note_id] = validate_wk_tags(tags)

    result = ApplyResult()
    to_save: list["Note"] = []
    for note_id, tags in plans_input.items():
        note = col.get_note(note_id)  # fresh copy from the database
        scope = check_scope(col, note, settings)
        if not scope.ok:
            result.skipped[note_id] = scope.reason
            continue
        new_tags = plan_tags(list(note.tags), tags)
        if new_tags is None:
            result.unchanged.append(note_id)
            continue
        note.tags = new_tags
        to_save.append(note)
        result.changed.append(note_id)

    if to_save:
        undo_entry = col.add_custom_undo_entry(undo_label or tr("undo.tags"))
        col.update_notes(to_save)
        result.changes = col.merge_undo_entries(undo_entry)
    else:
        from anki.collection import OpChanges

        result.changes = OpChanges()
    return result
