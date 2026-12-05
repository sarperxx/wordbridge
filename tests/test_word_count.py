"""Total word count. Each case of the definition has a test."""

import unittest

import anki.collection  # noqa: F401

from addon.anki_glue.guard import apply_wk_tags, check_scope
from addon.anki_glue.studied import anki_studied_words, extra_studied_words
from addon.core.classify import WkIndex
from addon.core.word_count import count_words, is_japanese_word, wk_started_words
from addon.panel_view import render_words
from addon.settings import CountSource, Settings
from tests.helpers import SETTINGS, TempCollection

KAISHI = (CountSource("Kaishi 1.5k", "Word"),)


def kaishi_studied_words(col):
    return extra_studied_words(col, KAISHI)


def asg(stage, started="2026-01-02"):
    return {"srs_stage": stage, "unlocked_at": "2026-01-01", "started_at": started,
            "passed_at": "2026-02-01" if stage >= 5 else None}


class WkSideTests(unittest.TestCase):
    def test_lesson_done_counts_lesson_not_done_and_locked_do_not(self):
        index = WkIndex(
            vocab={
                "食事": [{"id": 1, "object": "vocabulary", "level": 5}],        # apprentice
                "大人": [{"id": 2, "object": "vocabulary", "level": 3}],        # burned
                "ああ": [{"id": 3, "object": "kana_vocabulary", "level": 1}],   # kana vocabulary
                "下がる": [{"id": 4, "object": "vocabulary", "level": 2}],      # fell back to stage 1
                "休む": [{"id": 5, "object": "vocabulary", "level": 4}],        # lesson pending
                "会議": [{"id": 6, "object": "vocabulary", "level": 9}],        # locked
            },
            kanji={"食": {"id": 100, "level": 4}},
            assignments={1: asg(2), 2: asg(9), 3: asg(5), 4: asg(1),
                         5: asg(0, started=None), 100: asg(9)},
        )
        # Kanji (食, id 100) never count: they are not words.
        self.assertEqual(wk_started_words(index), {"食事", "大人", "ああ", "下がる"})

    def test_same_characters_twice_counts_once(self):
        index = WkIndex(
            vocab={"上": [{"id": 1, "object": "vocabulary", "level": 1},
                          {"id": 2, "object": "vocabulary", "level": 2}]},
            kanji={}, assignments={1: asg(3), 2: asg(3)},
        )
        self.assertEqual(wk_started_words(index), {"上"})


class BreakdownTests(unittest.TestCase):
    def test_union_and_breakdown(self):
        c = count_words({"食事", "大人", "ああ"}, {"食事", "はしゃぐ"})
        self.assertEqual(c.total, 4)
        self.assertEqual(c.both, {"食事"})
        self.assertEqual(c.only_wk, {"大人", "ああ"})
        self.assertEqual(c.only_anki, {"はしゃぐ"})
        self.assertEqual(len(c.only_wk) + len(c.only_anki) + len(c.both), c.total)

    def test_exact_spelling_only(self):
        c = count_words({"分かる"}, {"わかる"})  # known limit: no guessing
        self.assertEqual(c.total, 2)
        self.assertEqual(c.both, set())

    def test_render(self):
        out = render_words(count_words({"あ", "い"}, {"い", "う"}, {"う", "え"}),
                           "Mining Deck", "Kaishi 1.5k")
        for text in ("Kelimeler", "Toplam", ">4<", "Yalnızca WaniKani", "Yalnızca Anki", "İkisinde de",
                     "Mining Deck 2", "Kaishi 1.5k 2", "ikisinde birden 1"):
            self.assertIn(text, out)

    def test_render_without_extra_sources(self):
        out = render_words(count_words({"あ"}, {"い"}), "Benim Destem", "")
        self.assertIn("Anki'de çalışılmış: 1.", out)
        self.assertNotIn("Kaishi", out)
        self.assertNotIn("ikisinde birden", out)

    def test_kaishi_source(self):
        c = count_words({"食事", "大人"}, {"食事", "はしゃぐ"}, {"大人", "はしゃぐ", "あいつ"})
        self.assertEqual(c.anki, {"食事", "はしゃぐ", "大人", "あいつ"})
        self.assertEqual(c.main_and_extra, {"はしゃぐ"})       # counted once
        self.assertEqual(c.both, {"食事", "大人"})                # 大人: WaniKani + Kaishi only
        self.assertEqual(c.only_anki, {"はしゃぐ", "あいつ"})
        self.assertEqual(c.only_wk, set())
        self.assertEqual(c.total, 4)
        self.assertEqual(len(c.only_wk) + len(c.only_anki) + len(c.both), c.total)

    def test_non_japanese_entries_do_not_count(self):
        self.assertFalse(is_japanese_word("WelcometoKaishi1.5k!"))
        self.assertTrue(is_japanese_word("“交ぜる"))   # has kana/kanji: kept as it is
        self.assertTrue(is_japanese_word("ドキドキ"))
        c = count_words(set(), set(), {"WelcometoKaishi1.5k!", "あいつ"})
        self.assertEqual(c.extra, {"あいつ"})


class AnkiSideTests(unittest.TestCase):
    def setUp(self):
        t = self.t = TempCollection(profile="test")
        col = t.col
        self.cid = lambda nid: col.get_note(nid).cards()[0].id  # noqa: E731
        self.new = t.add(t.kiku, t.mining, "新しい")
        self.review = t.add(t.kiku, t.mining, "食事")
        self.dup = t.add(t.kiku, t.mining, "<b>食事</b>")        # same word, another note
        self.learn = t.add(t.kiku, t.mining, "休む")
        self.suspended = t.add(t.kiku, t.mining, "大人")
        self.reset = t.add(t.kiku, t.mining, "会議")
        self.empty = t.add(t.kiku, t.mining, "")
        self.kaishi = t.add(t.kaishi, t.mining, "猫")               # Kaishi note in Mining Deck
        self.other_deck = t.add(t.kiku, t.kaishi_deck, "犬")
        self.k_deck = t.add(t.kaishi, t.kaishi_deck, "あいつ")      # Kaishi note in Kaishi deck
        self.k_same = t.add(t.kaishi, t.kaishi_deck, "食事")        # same word as a Mining note
        self.k_new = t.add(t.kaishi, t.kaishi_deck, "あそこ")       # never studied
        self.k_welcome = t.add(t.kaishi, t.kaishi_deck, "Welcome to Kaishi 1.5k!<br>")
        # Test setup only (the add-on never calls these).
        studied = [self.review, self.dup, self.suspended, self.reset, self.empty, self.kaishi, self.other_deck,
                   self.k_deck, self.k_same, self.k_welcome]
        col.sched.set_due_date([self.cid(n) for n in studied], "0")
        card = col.get_card(self.cid(self.learn))
        card.start_timer()
        col.sched.answerCard(card, 1)                              # new -> learning
        col.sched.suspend_cards([self.cid(self.suspended)])       # studied, then suspended
        col.sched.schedule_cards_as_new([self.cid(self.reset)])   # reset to new: new again

    def tearDown(self):
        self.t.close()

    def test_studied_words(self):
        # Counted: review (once, despite two notes), learning, suspended review.
        # Not counted: new, reset to new, empty word, Kaishi note, other deck.
        self.assertEqual(anki_studied_words(self.t.col, SETTINGS), {"食事", "休む", "大人"})

    def test_kaishi_studied_words(self):
        # Both decks count; never-studied does not; the welcome note is read here
        # and left out later by count_words.
        words = kaishi_studied_words(self.t.col)
        self.assertEqual(words, {"猫", "あいつ", "食事", "WelcometoKaishi1.5k!"})
        c = count_words(set(), anki_studied_words(self.t.col, SETTINGS), words)
        self.assertEqual(c.extra, {"猫", "あいつ", "食事"})
        self.assertEqual(c.anki, {"食事", "休む", "大人", "猫", "あいつ"})  # 食事 once

    def test_kaishi_word_field_missing(self):
        t = TempCollection(profile="test")
        try:
            mm = t.col.models
            m = mm.by_name("Kaishi 1.5k")
            mm.rename_field(m, m["flds"][0], "Kelime")  # test setup only
            mm.update_dict(m)
            nid = t.add(t.kaishi, t.kaishi_deck, "あいつ")
            t.col.sched.set_due_date([t.col.get_note(nid).cards()[0].id], "0")
            self.assertEqual(kaishi_studied_words(t.col), set())   # no guessing of another field
        finally:
            t.close()

    def test_no_extra_sources_by_default(self):
        self.assertEqual(extra_studied_words(self.t.col, Settings().count_sources), set())

    def test_several_sources_and_missing_note_type(self):
        sources = KAISHI + (CountSource("Kiku", "Expression"), CountSource("Yok", "Word"))
        words = extra_studied_words(self.t.col, sources)
        self.assertTrue({"猫", "あいつ", "食事", "休む", "犬"} <= words)

    def test_unconfigured_main_source_is_empty(self):
        self.assertEqual(anki_studied_words(self.t.col, Settings()), set())

    def test_kaishi_notes_are_never_written(self):
        for nid in (self.kaishi, self.k_deck):
            self.assertFalse(check_scope(self.t.col, self.t.col.get_note(nid), SETTINGS).ok)
        before = {n: self.t.snapshot(n) for n in (self.kaishi, self.k_deck)}
        r = apply_wk_tags(self.t.col, {self.kaishi: ["wk::vocab::known"],
                                       self.k_deck: ["wk::vocab::known"]}, SETTINGS)
        self.assertEqual(r.changed, [])
        self.assertEqual(set(r.skipped), {self.kaishi, self.k_deck})
        self.assertEqual({n: self.t.snapshot(n) for n in before}, before)

    def test_reading_changes_nothing(self):
        mod = self.t.col.mod
        anki_studied_words(self.t.col, SETTINGS)
        kaishi_studied_words(self.t.col)
        self.assertEqual(self.t.col.mod, mod)


if __name__ == "__main__":
    unittest.main()
