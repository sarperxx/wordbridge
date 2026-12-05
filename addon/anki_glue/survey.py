"""Read-only report: which notes in the deck the guard would accept or skip.

Nothing here writes to the collection.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .guard import check_scope, is_wk_tag, writes_allowed

if TYPE_CHECKING:  # pragma: no cover
    from anki.collection import Collection

    from ..settings import Settings


@dataclass
class Survey:
    deck_found: bool
    writable: bool = False
    notes_in_deck: int = 0
    in_scope: int = 0
    skipped: Counter = field(default_factory=Counter)
    notes_with_wk_tags_in_deck: int = 0
    notes_with_wk_tags_anywhere: int = 0


def survey(col: "Collection", settings: "Settings") -> Survey:
    from anki.collection import SearchNode

    # Written by hand: build_search_string would escape the "*" wildcard.
    anywhere = len(col.find_notes("tag:wk::*"))
    if col.decks.id_for_name(settings.deck_name) is None:
        return Survey(deck_found=False, writable=writes_allowed(col, settings),
                      notes_with_wk_tags_anywhere=anywhere)

    result = Survey(deck_found=True, writable=writes_allowed(col, settings),
                    notes_with_wk_tags_anywhere=anywhere)
    # deck:"X" also matches subdecks; check_scope rejects those cards.
    search = col.build_search_string(SearchNode(deck=settings.deck_name))
    for note_id in col.find_notes(search):
        note = col.get_note(note_id)
        result.notes_in_deck += 1
        if any(is_wk_tag(t) for t in note.tags):
            result.notes_with_wk_tags_in_deck += 1
        scope = check_scope(col, note, settings)
        if scope.ok:
            result.in_scope += 1
        else:
            result.skipped[scope.reason] += 1
    return result
