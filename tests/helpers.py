"""Test helpers: a throwaway Anki collection in a temp folder (never a real profile)."""

from __future__ import annotations

import os
import shutil
import tempfile

from anki.collection import Collection

from addon.anki_glue import guard
from addon.core.approvals import ApprovalStore, approval_key
from addon.settings import Settings

SETTINGS = Settings(deck_name="Mining Deck", note_type="Kiku", expression_field="Expression")

# One approval file for the whole test run, in a temp folder (never user_files).
_APPROVAL_DIR = tempfile.mkdtemp(prefix="kk-approvals-")
APPROVALS = ApprovalStore(os.path.join(_APPROVAL_DIR, "write-approvals.json"))
guard.configure_approvals(APPROVALS)


class TempCollection:
    """Throwaway collection at <tmp>/<profile>/collection.anki2.

    Writing is approved for it when `approved` is true; by default only the
    profile named "test" is approved, so most tests read like before. The
    default profile is not approved: the guard refuses it.
    """

    def __init__(self, profile: str = "kilitli-profil", approved: bool | None = None) -> None:
        self.dir = tempfile.mkdtemp(prefix="kk-test-")
        os.makedirs(os.path.join(self.dir, profile))
        self.path = os.path.join(self.dir, profile, "collection.anki2")
        self.col = Collection(self.path)
        if approved if approved is not None else profile == "test":
            APPROVALS.approve(approval_key(self.path), 0.0, SETTINGS.scope)
        self.mining = self.col.decks.id("Mining Deck")
        self.kaishi_deck = self.col.decks.id("Kaishi 1.5k")
        self.kiku = self._notetype("Kiku", ["Expression", "ExpressionReading", "Glossary"])
        self.kiku2 = self._notetype("Kiku", ["Expression"], templates=2, name="Kiku iki kart")
        self.kaishi = self._notetype("Kaishi 1.5k", ["Word", "Meaning"])
        self.migaku = self._notetype("Migaku Japanese CUSTOM STYLING", ["Sentence"])

    def _notetype(self, base: str, fields: list[str], templates: int = 1, name: str | None = None):
        mm = self.col.models
        m = mm.new(name or base)
        for f in fields:
            mm.add_field(m, mm.new_field(f))
        for i in range(templates):
            t = mm.new_template(f"Kart {i + 1}")
            t["qfmt"] = "{{%s}}%s" % (fields[0], "<br>" * i)
            t["afmt"] = "{{FrontSide}}<hr id=answer>%d" % i
            mm.add_template(m, t)
        mm.add(m)
        return mm.by_name(name or base)

    def add(self, notetype, deck_id, first_field: str, tags=()) -> int:
        note = self.col.new_note(notetype)
        note.fields[0] = first_field
        note.tags = list(tags)
        self.col.add_note(note, deck_id)
        return note.id

    def snapshot(self, note_id: int):
        n = self.col.get_note(note_id)
        return {
            "fields": list(n.fields),
            "tags": list(n.tags),
            "mid": n.mid,
            "mod": n.mod,
            "cards": sorted((c.id, c.did, c.odid, c.queue, c.type, c.due, c.ivl) for c in n.cards()),
        }

    def close(self) -> None:
        APPROVALS.revoke(approval_key(self.path))
        self.col.close()
        shutil.rmtree(self.dir, ignore_errors=True)
