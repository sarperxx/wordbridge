"""Anki's cards for today, compared with Anki's own numbers (real collection)."""

from dataclasses import replace

import unittest

import anki.collection  # noqa: F401

from addon.anki_glue.today import Counts, tag_search, today_counts
from addon.panel_view import render_today
from addon.settings import Settings
from tests.helpers import SETTINGS, TempCollection

WITH_IS = replace(SETTINGS, panel_tags=("is",))


class TodayTests(unittest.TestCase):
    def setUp(self):
        t = self.t = TempCollection(profile="test")
        self.m_new = [t.add(t.kiku, t.mining, f"m{i}", ["is"] if i < 2 else []) for i in range(5)]
        self.m_rev = [t.add(t.kiku, t.mining, f"r{i}", ["is"] if i == 0 else []) for i in range(3)]
        self.m_learn = t.add(t.kiku, t.mining, "l", ["is"])
        self.m_susp = t.add(t.kiku, t.mining, "s", ["is"])
        self.k = [t.add(t.kaishi, t.kaishi_deck, f"k{i}") for i in range(4)]
        col = t.col
        cid = lambda nid: col.get_note(nid).cards()[0].id  # noqa: E731
        # Test setup only (the add-on never calls these): make review, learning
        # and suspended cards.
        col.sched.set_due_date([cid(n) for n in self.m_rev] + [cid(self.k[0])], "0")
        col.sched.suspend_cards([cid(self.m_susp)])
        card = col.get_card(cid(self.m_learn))
        card.start_timer()
        col.sched.answerCard(card, 1)  # "Again" on a new card -> learning

    def tearDown(self):
        self.t.close()

    def test_total_and_deck_match_anki_deck_list(self):
        tree = self.t.col.sched.deck_due_tree()
        mining = next(c for c in tree.children if c.name == "Mining Deck")
        r = today_counts(self.t.col, SETTINGS)
        self.assertEqual(r.total, Counts(tree.new_count, tree.learn_count, tree.review_count))
        self.assertEqual(r.deck, Counts(mining.new_count, mining.learn_count, mining.review_count))
        self.assertEqual(r.deck.review, 3)
        self.assertEqual(r.deck.learn, 1)
        self.assertEqual(r.total.review, 4)  # + one Kaishi card

    def test_tagged_counts(self):
        r = today_counts(self.t.col, WITH_IS)
        # 2 new with "is"; the suspended one does not count. 1 learning, 1 review.
        self.assertEqual(r.tagged, (("is", Counts(2, 1, 1)),))

    def test_no_tag_rows_by_default(self):
        r = today_counts(self.t.col, SETTINGS)
        self.assertEqual(r.tagged, ())
        out = render_today(r, "Mining Deck")
        self.assertNotIn("etiketli", out)
        self.assertNotIn("günlük sınır", out)

    def test_tag_search_texts(self):
        col = self.t.col
        self.assertEqual(tag_search(col, "new", "is"), "tag:is is:new -is:suspended -is:buried")
        self.assertEqual(tag_search(col, "learn", "is"), "tag:is is:due is:learn")
        self.assertEqual(tag_search(col, "review", "is"), "tag:is is:due is:review -is:learn")
        # Anki's wildcards in a tag name are taken literally.
        self.assertEqual(tag_search(col, "learn", "a_b"), "tag:a\\_b is:due is:learn")

    def test_unconfigured_deck_row_hidden(self):
        from addon.settings import Settings
        r = today_counts(self.t.col, Settings())
        self.assertIsNone(r.deck)
        out = render_today(r, "")
        self.assertIn("Toplam", out)
        self.assertNotIn("deste bulunamadı", out)

    def test_reading_changes_nothing(self):
        mod = self.t.col.mod
        today_counts(self.t.col, SETTINGS)
        self.assertEqual(self.t.col.mod, mod)

    def test_missing_deck(self):
        r = today_counts(self.t.col, replace(SETTINGS, deck_name="Yok Böyle Deste"))
        self.assertIsNone(r.deck)
        self.assertIn("deste bulunamadı", render_today(r, "Yok Böyle Deste"))

    def test_render(self):
        out = render_today(today_counts(self.t.col, WITH_IS), "Mining Deck")
        for text in ("Anki bugün", "Toplam", "Mining Deck", "'is' etiketli", "günlük sınır"):
            self.assertIn(text, out)


if __name__ == "__main__":
    unittest.main()
