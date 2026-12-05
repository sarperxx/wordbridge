"""Anki side of the total word count. Read only: nothing
here writes, and the guard's write limits do not change.

Sources:
- Main: notes the guard's scope accepts (note type and all cards in the
  configured deck).
- Extra counting sources (setting `count_sources`, empty by default; counting
  only): notes of a given note type, in any deck, the word read from a given
  field. The add-on never writes to these notes: the guard only accepts the
  configured note type and deck.

A note counts when at least one of its cards is no longer new (learning,
review or relearning) and its word is not empty. A card reset to new counts
as new again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..core.classify import normalize_expression
from .guard import check_scope

if TYPE_CHECKING:  # pragma: no cover
    from anki.collection import Collection

    from typing import Iterable

    from ..settings import CountSource, Settings

CARD_TYPE_NEW = 0


def _studied(note) -> bool:
    return any(card.type != CARD_TYPE_NEW for card in note.cards())


def anki_studied_words(col: "Collection", settings: "Settings") -> set[str]:
    """Main source. Empty until deck, note type and word field are chosen."""
    from anki.collection import SearchNode

    if not settings.configured:
        return set()
    # Narrow down with Anki's search first (notes with a non-new card in the
    # deck), then apply the exact rules below.
    search = col.build_search_string(
        SearchNode(deck=settings.deck_name), SearchNode(note=settings.note_type), "-is:new"
    )
    words: set[str] = set()
    for note_id in col.find_notes(search):
        note = col.get_note(note_id)
        if not check_scope(col, note, settings).ok:
            continue
        if settings.expression_field not in note.keys() or not _studied(note):
            continue
        word = normalize_expression(note[settings.expression_field])
        if word:
            words.add(word)
    return words


def extra_studied_words(col: "Collection", sources: "Iterable[CountSource]") -> set[str]:
    """Extra counting sources. A source whose note type or field does not exist
    adds nothing (no other field is guessed)."""
    words: set[str] = set()
    for source in sources:
        words |= _source_words(col, source)
    return words


def _source_words(col: "Collection", source: "CountSource") -> set[str]:
    from anki.collection import SearchNode

    notetype = col.models.by_name(source.note_type)
    if notetype is None or source.field not in [f["name"] for f in notetype["flds"]]:
        return set()
    search = col.build_search_string(SearchNode(note=source.note_type), "-is:new")
    words: set[str] = set()
    for note_id in col.find_notes(search):
        note = col.get_note(note_id)
        if note.mid != notetype["id"] or not _studied(note):
            continue
        word = normalize_expression(note[source.field])
        if word:
            words.add(word)
    return words
