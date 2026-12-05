"""Bulk refresh of the deck. This file only reads: nothing here writes.

`preview()` answers "what would a bulk refresh do?" without changing anything:
how many notes, which wk:: tags how often, which notes would change, and a
small sample of notes with their tags before and after. Writing (after the
user's confirmation) goes through guard.apply_wk_tags, never through here.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..core.classify import WkIndex, classify
from ..i18n import tr
from .guard import check_scope, is_wk_tag, plan_tags

if TYPE_CHECKING:  # pragma: no cover
    from anki.collection import Collection

    from ..settings import Settings

SAMPLE_SIZE = 20


def auto_refresh_due(enabled: bool, last_day: str | None, today: str) -> bool:
    """Daily refresh: only when the setting is on and it has not finished today."""
    return bool(enabled) and last_day != today


@dataclass(frozen=True)
class NotePlan:
    note_id: int
    word: str
    old_wk: tuple[str, ...]
    new_wk: tuple[str, ...]

    @property
    def changes(self) -> bool:
        return sorted(t.lower() for t in self.old_wk) != sorted(t.lower() for t in self.new_wk)


@dataclass
class Preview:
    deck_found: bool
    notes_in_deck: int = 0
    skipped: Counter = field(default_factory=Counter)       # reason -> notes
    empty_word: int = 0
    plans: list[NotePlan] = field(default_factory=list)      # in scope, word not empty
    tag_counts: Counter = field(default_factory=Counter)     # tag -> notes, after refresh
    vocab_status: Counter = field(default_factory=Counter)   # status -> notes
    added: Counter = field(default_factory=Counter)          # tag -> notes gaining it
    removed: Counter = field(default_factory=Counter)        # tag -> notes losing it
    wk_outside_scope: int = 0      # notes with wk:: tags a refresh will not touch
    samples: list[NotePlan] = field(default_factory=list)

    @property
    def in_scope(self) -> int:
        return len(self.plans) + self.empty_word

    @property
    def will_change(self) -> list[NotePlan]:
        return [p for p in self.plans if p.changes]

    @property
    def already_tagged(self) -> int:
        return sum(1 for p in self.plans if p.old_wk)

    def wanted(self) -> dict[int, list[str]]:
        """note id -> wk:: tags, for guard.apply_wk_tags (changed notes only)."""
        return {p.note_id: list(p.new_wk) for p in self.will_change}


def preview(col: "Collection", index: WkIndex, settings: "Settings") -> Preview:
    from anki.collection import SearchNode

    if col.decks.id_for_name(settings.deck_name) is None:
        return Preview(deck_found=False)
    result = Preview(deck_found=True)
    in_deck: set[int] = set()
    search = col.build_search_string(SearchNode(deck=settings.deck_name))
    for note_id in sorted(col.find_notes(search)):
        in_deck.add(note_id)
        note = col.get_note(note_id)
        result.notes_in_deck += 1
        scope = check_scope(col, note, settings)
        if not scope.ok:
            result.skipped[scope.reason] += 1
            if any(is_wk_tag(t) for t in note.tags):
                result.wk_outside_scope += 1
            continue
        if settings.expression_field not in note.keys():
            result.skipped[tr("scope.no_field", field=settings.expression_field)] += 1
            continue
        c = classify(note[settings.expression_field], index)
        old_wk = tuple(t for t in note.tags if is_wk_tag(t))
        if c.empty:
            result.empty_word += 1
            continue
        # Same validation and ordering the guard will use when writing.
        planned = plan_tags(list(note.tags), c.tags)
        new_wk = old_wk if planned is None else tuple(t for t in planned if is_wk_tag(t))
        plan = NotePlan(note_id, c.word, old_wk, new_wk)
        result.plans.append(plan)
        result.vocab_status[c.vocab_status] += 1
        result.tag_counts.update(new_wk)
        old_l = {t.lower() for t in old_wk}
        new_l = {t.lower() for t in new_wk}
        result.added.update(t for t in new_wk if t.lower() not in old_l)
        result.removed.update(t for t in old_wk if t.lower() not in new_l)

    # wk:: tags on notes outside the deck: a refresh leaves them alone.
    for note_id in col.find_notes("tag:wk::*"):
        if note_id not in in_deck:
            result.wk_outside_scope += 1

    result.samples = pick_samples(result.plans, SAMPLE_SIZE)
    return result


def pick_samples(plans: list[NotePlan], size: int) -> list[NotePlan]:
    """A fixed (repeatable) sample: one note for each different tag first, so
    every kind of result is visible, then notes spread evenly over the rest."""
    chosen: dict[int, NotePlan] = {}
    seen_tags: set[str] = set()
    has_old = next((p for p in plans if p.old_wk), None)
    if has_old is not None:
        chosen[has_old.note_id] = has_old
        seen_tags.update(has_old.new_wk)
    for p in plans:
        if len(chosen) >= size:
            break
        new = [t for t in p.new_wk if t not in seen_tags and not t.startswith("wk::level::")]
        if new and p.note_id not in chosen:
            chosen[p.note_id] = p
            seen_tags.update(p.new_wk)
    rest = [p for p in plans if p.note_id not in chosen]
    missing = size - len(chosen)
    if missing > 0 and rest:
        step = len(rest) / missing
        for i in range(min(missing, len(rest))):
            p = rest[int(i * step)]
            chosen[p.note_id] = p
    return sorted(chosen.values(), key=lambda p: p.note_id)


# --- Removing every wk:: tag (the "undo everything" command) ------------------

@dataclass
class RemovalPreview:
    """Which notes carry wk:: tags, collection-wide. Read only."""

    in_scope: list[int] = field(default_factory=list)       # the command removes these
    outside: Counter = field(default_factory=Counter)        # reason -> notes left alone
    tag_counts: Counter = field(default_factory=Counter)     # tag -> notes (all notes)

    @property
    def total(self) -> int:
        return len(self.in_scope) + sum(self.outside.values())

    def wanted(self) -> dict[int, list[str]]:
        """note id -> [] (no wk:: tags), for guard.apply_wk_tags."""
        return {n: [] for n in self.in_scope}


def removal_preview(col: "Collection", settings: "Settings") -> RemovalPreview:
    result = RemovalPreview()
    # Written by hand: build_search_string would escape the "*" wildcard.
    for note_id in sorted(col.find_notes("tag:wk::*")):
        note = col.get_note(note_id)
        tags = [t for t in note.tags if is_wk_tag(t)]
        if not tags:
            continue
        result.tag_counts.update(tags)
        scope = check_scope(col, note, settings)
        if scope.ok:
            result.in_scope.append(note_id)
        else:
            result.outside[scope.reason] += 1
    return result
