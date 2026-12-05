"""The read-only status report counts what it should and writes nothing."""

from dataclasses import replace

import unittest

import anki.collection  # noqa: F401

from addon.anki_glue.survey import survey
from addon.settings import Settings
from tests.helpers import SETTINGS, TempCollection


class SurveyTests(unittest.TestCase):
    def setUp(self):
        self.t = TempCollection()
        t = self.t
        self.ids = [t.add(t.kiku, t.mining, w, ["yomitan"]) for w in ("一", "二", "三")]
        t.add(t.kaishi, t.mining, "猫")
        t.add(t.kaishi, t.mining, "犬")
        t.add(t.migaku, t.mining, "文")
        t.add(t.kiku, t.kaishi_deck, "外")  # Kiku, but another deck: not in the deck search
        t.add(t.kaishi, t.kaishi_deck, "本")

    def tearDown(self):
        self.t.close()

    def test_counts(self):
        s = survey(self.t.col, SETTINGS)
        self.assertTrue(s.deck_found)
        self.assertEqual(s.notes_in_deck, 6)
        self.assertEqual(s.in_scope, 3)
        self.assertEqual(sum(s.skipped.values()), 3)
        self.assertEqual(s.skipped["not tipi 'Kaishi 1.5k'"], 2)
        self.assertEqual(s.skipped["not tipi 'Migaku Japanese CUSTOM STYLING'"], 1)
        self.assertEqual(s.notes_with_wk_tags_anywhere, 0)

    def test_counts_existing_wk_tags(self):
        n = self.t.col.get_note(self.ids[0])
        n.tags.append("wk::eski")  # test setup only, done directly on the temp collection
        self.t.col.update_note(n)
        s = survey(self.t.col, SETTINGS)
        self.assertEqual(s.notes_with_wk_tags_in_deck, 1)
        self.assertEqual(s.notes_with_wk_tags_anywhere, 1)

    def test_missing_deck(self):
        s = survey(self.t.col, replace(SETTINGS, deck_name="Olmayan Deste"))
        self.assertFalse(s.deck_found)

    def test_survey_writes_nothing(self):
        col = self.t.col
        before = col.db.all("select id, mod, usn, tags, flds, mid from notes order by id")
        cards_before = col.db.all("select * from cards order by id")
        undo_before = col.undo_status()
        survey(col, SETTINGS)
        self.assertEqual(col.db.all("select id, mod, usn, tags, flds, mid from notes order by id"), before)
        self.assertEqual(col.db.all("select * from cards order by id"), cards_before)
        self.assertEqual(col.undo_status(), undo_before)  # no undoable change was recorded


if __name__ == "__main__":
    unittest.main()
