"""Tagging newly added notes.

Flow (wired up in main.py):
1. `note_will_be_added` hook: if this profile may be written (guard), remember
   the Note object. Nothing else happens inside the hook.
2. Shortly after, on the main thread: the ids of the added notes go into a
   persistent queue (per profile, in the add-on's cache file).
3. Background, no collection: update WaniKani data (subjects/assignments,
   respecting the frequency limits).
4. If the data is there and fresh: classify the queued notes and write their
   wk:: tags through the guard (one undo step). Otherwise the notes stay in the
   queue and are retried later (e.g. no internet).

Everything here except the hook wiring works without aqt and is tested with a
real Anki collection.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterable

from ..core.classify import WkIndex, classify
from .guard import ApplyResult, apply_wk_tags, check_scope

if TYPE_CHECKING:  # pragma: no cover
    from anki.collection import Collection

    from ..settings import Settings


@dataclass
class TagRun:
    result: ApplyResult
    missing: list[int] = field(default_factory=list)       # note deleted meanwhile
    empty_word: list[int] = field(default_factory=list)    # expression field empty
    out_of_scope: list[int] = field(default_factory=list)

    @property
    def changes(self):  # for Anki's CollectionOp
        return self.result.changes

    def done_ids(self) -> list[int]:
        """Notes that need no further attempt."""
        r = self.result
        return (r.changed + r.unchanged + list(r.skipped) + self.missing
                + self.empty_word + self.out_of_scope)


def tag_notes(
    col: "Collection", index: WkIndex, note_ids: Iterable[int], settings: "Settings"
) -> TagRun:
    wanted: dict[int, list[str]] = {}
    run = TagRun(result=ApplyResult())
    for note_id in dict.fromkeys(int(n) for n in note_ids):
        try:
            note = col.get_note(note_id)
        except Exception:  # NotFoundError: deleted before we got to it
            run.missing.append(note_id)
            continue
        if not check_scope(col, note, settings).ok:
            run.out_of_scope.append(note_id)
            continue
        if settings.expression_field not in note.keys():
            run.out_of_scope.append(note_id)
            continue
        c = classify(note[settings.expression_field], index)
        if c.empty:
            run.empty_word.append(note_id)
            continue
        wanted[note_id] = list(c.tags)
    if wanted:
        run.result = apply_wk_tags(col, wanted, settings)
    else:
        from anki.collection import OpChanges

        run.result.changes = OpChanges()
    return run
