import os
import shutil
import tempfile
import unittest

from addon.anki_glue.guard import validate_wk_tags
from addon.core import classify as c
from addon.core.cache import Cache
from addon.core.classify import WkIndex, classify, extract_kanji, normalize_expression, status_for
from tests.fake_wanikani import assignment, subject


def a(stage, unlocked="2026-01-01", passed=None):
    # Like WaniKani: passed_at is set the first time an item reaches stage 5.
    if passed is None and stage >= 5:
        passed = "2026-02-01"
    return {"srs_stage": stage, "unlocked_at": unlocked, "started_at": None, "passed_at": passed}


# 食 known, 事 learning, 新 lesson waiting, 聞 locked, 鬱 not in WK
INDEX = WkIndex(
    vocab={
        "食事": [{"id": 100, "object": "vocabulary", "level": 5}],
        "新聞": [{"id": 101, "object": "vocabulary", "level": 7}],
        "ああ": [{"id": 102, "object": "kana_vocabulary", "level": 1}],
        "食べる": [{"id": 103, "object": "vocabulary", "level": 4}],
        "二重": [{"id": 104, "object": "vocabulary", "level": 9},
                 {"id": 105, "object": "vocabulary", "level": 9}],
    },
    kanji={"食": {"id": 1, "level": 4}, "事": {"id": 2, "level": 3},
           "新": {"id": 3, "level": 6}, "聞": {"id": 4, "level": 8},
           "人": {"id": 5, "level": 1}},
    assignments={1: a(6), 2: a(3), 3: a(0), 100: a(5), 102: a(9), 103: a(1), 5: a(9)},
)


class StatusTests(unittest.TestCase):
    def test_every_srs_stage(self):
        expected = {0: "lesson-pending", 1: "learning", 2: "learning", 3: "learning",
                    4: "learning", 5: "known", 6: "known", 7: "known",
                    8: "known", 9: "burned"}
        for stage, label in expected.items():
            self.assertEqual(status_for(a(stage)), label, stage)

    def test_once_passed_stays_known_after_dropping(self):
        # Reached Guru once, then a wrong answer dropped it back to Apprentice.
        for stage in (1, 2, 3, 4):
            self.assertEqual(status_for(a(stage, passed="2026-07-15")), "known", stage)

    def test_never_passed_apprentice_is_learning(self):
        for stage in (1, 2, 3, 4):
            self.assertEqual(status_for(a(stage, passed=None)), "learning", stage)

    def test_burned_stays_burned_for_vocab(self):
        self.assertEqual(status_for(a(9)), "burned")

    def test_locked(self):
        self.assertEqual(status_for(None), "locked")
        self.assertEqual(status_for({"srs_stage": 0, "unlocked_at": None}), "locked")

    def test_verified_constants(self):
        # Values read from WaniKani's spaced_repetition_systems endpoint on 2026-12-04.
        self.assertEqual((c.PASSING_STAGE, c.BURNING_STAGE), (5, 9))


class TextTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_expression(" 食べる\n"), "食べる")
        self.assertEqual(normalize_expression("<b>食</b>&nbsp;事"), "食事")
        self.assertEqual(normalize_expression("‎交ぜ\nる​"), "交ぜる")
        self.assertEqual(normalize_expression("“交ぜる"), "“交ぜる")  # visible marks are kept
        self.assertEqual(normalize_expression(""), "")
        self.assertEqual(normalize_expression(None), "")

    def test_extract_kanji(self):
        self.assertEqual(extract_kanji("食べ物"), ["食", "物"])
        self.assertEqual(extract_kanji("人々"), ["人"])          # 々 is not a kanji
        self.assertEqual(extract_kanji("一ヶ月"), ["一", "月"])   # ヶ is not a kanji
        self.assertEqual(extract_kanji("〆切"), ["切"])
        self.assertEqual(extract_kanji("時々時"), ["時"])         # no duplicates
        self.assertEqual(extract_kanji("はしゃぐ"), [])
        self.assertEqual(extract_kanji("ノーマーク"), [])
        self.assertEqual(extract_kanji("𠮟る"), ["𠮟"])          # extension B


class ClassifyTests(unittest.TestCase):
    def tags(self, word):
        return list(classify(word, INDEX).tags)

    def test_known_word_with_mixed_kanji(self):
        self.assertEqual(self.tags("食事"),
                         ["wk::kanji::some-unknown", "wk::level::05", "wk::vocab::known"])

    def test_word_with_locked_and_lesson_kanji(self):
        r = classify("新聞", INDEX)
        self.assertEqual(r.vocab_status, "locked")  # no assignment
        self.assertEqual([(k.character, k.status) for k in r.kanji],
                         [("新", "lesson-pending"), ("聞", "locked")])
        self.assertIn("wk::kanji::some-unknown", r.tags)
        self.assertIn("wk::level::07", r.tags)

    def test_kana_word(self):
        self.assertEqual(self.tags("ああ"),
                         ["wk::kanji::none", "wk::level::01", "wk::vocab::burned"])

    def test_word_not_in_wk(self):
        self.assertEqual(self.tags("鬱"), ["wk::kanji::some-not-in-wk", "wk::vocab::not-in-wk"])
        self.assertEqual(self.tags("はしゃぐ"), ["wk::kanji::none", "wk::vocab::not-in-wk"])

    def test_all_kanji_known_word_not_in_wk(self):
        # 食 Guru, 人 Burned: both count as known for the kanji tag.
        self.assertEqual(self.tags("食人"), ["wk::kanji::all-known", "wk::vocab::not-in-wk"])

    def test_missing_and_unknown_kanji_together(self):
        self.assertEqual(self.tags("鬱事"),
                         ["wk::kanji::some-not-in-wk", "wk::kanji::some-unknown", "wk::vocab::not-in-wk"])

    def test_yasumu_case(self):
        """休 was passed in July, dropped to Apprentice 4 in December; 休む is Enlightened."""
        index = WkIndex(
            vocab={"休む": [{"id": 200, "object": "vocabulary", "level": 4}]},
            kanji={"休": {"id": 20, "level": 4}},
            assignments={20: a(4, passed="2026-07-15"), 200: a(8, passed="2026-07-20")},
        )
        r = classify("休む", index)
        self.assertEqual([(k.character, k.status) for k in r.kanji], [("休", "known")])
        self.assertEqual(list(r.tags),
                         ["wk::kanji::all-known", "wk::level::04", "wk::vocab::known"])

    def test_burned_kanji_counts_as_known(self):
        index = WkIndex(vocab={}, kanji={"人": {"id": 5, "level": 1}, "入": {"id": 6, "level": 1}},
                        assignments={5: a(9), 6: a(9)})
        self.assertIn("wk::kanji::all-known", classify("人入", index).tags)
        self.assertEqual({k.status for k in classify("人入", index).kanji}, {"burned"})

    def test_not_in_wk_is_decided_before_lock(self):
        # A word/kanji missing from WaniKani is "not-in-wk", never "locked" (locked).
        r = classify("鬱", INDEX)
        self.assertEqual(r.vocab_status, "not-in-wk")
        self.assertEqual(r.kanji[0].status, "not-in-wk")

    def test_ambiguous_match_is_not_guessed(self):
        r = classify("二重", INDEX)
        self.assertEqual(r.vocab_status, "ambiguous")
        self.assertIsNone(r.vocab_level)
        self.assertFalse(any(t.startswith("wk::level") for t in r.tags))

    def test_empty_expression_gets_no_tags(self):
        for raw in ("", "  \n", "<br>"):
            r = classify(raw, INDEX)
            self.assertTrue(r.empty)
            self.assertEqual(r.tags, ())

    def test_same_input_same_tags(self):
        for word in ("食事", "新聞", "ああ", "鬱事", "食べる"):
            self.assertEqual(classify(word, INDEX), classify(word, INDEX))

    def test_every_tag_passes_the_guard(self):
        for word in ("食事", "新聞", "ああ", "鬱事", "食べる", "二重", "はしゃぐ", "食人"):
            tags = classify(word, INDEX).tags
            self.assertEqual(validate_wk_tags(tags), list(tags))
            self.assertTrue(all(t == t.lower() and t.isascii() for t in tags), tags)


class ApprovedTagNamesTests(unittest.TestCase):
    """The tag table."""

    def test_vocab_status_tags(self):
        self.assertEqual(
            sorted(c.VOCAB_TAG.format(status=s) for s in
                   (c.NOT_IN_WK, c.AMBIGUOUS, c.LOCKED, c.LESSON, c.LEARNING, c.KNOWN, c.BURNED)),
            sorted(["wk::vocab::not-in-wk", "wk::vocab::ambiguous", "wk::vocab::locked",
                    "wk::vocab::lesson-pending", "wk::vocab::learning", "wk::vocab::known",
                    "wk::vocab::burned"]))

    def test_kanji_tags(self):
        self.assertEqual(
            (c.KANJI_ALL_KNOWN, c.KANJI_SOME_UNKNOWN, c.KANJI_SOME_NOT_IN_WK, c.KANJI_NONE),
            ("wk::kanji::all-known", "wk::kanji::some-unknown",
             "wk::kanji::some-not-in-wk", "wk::kanji::none"))

    def test_level_tag_is_zero_padded(self):
        self.assertEqual(c.LEVEL_TAG.format(level=4), "wk::level::04")
        self.assertEqual(c.LEVEL_TAG.format(level=15), "wk::level::15")
        self.assertEqual(c.LEVEL_TAG.format(level=60), "wk::level::60")

    def test_lesson_pending_word(self):
        index = WkIndex(vocab={"新": [{"id": 300, "object": "vocabulary", "level": 6}]},
                        kanji={}, assignments={300: a(0)})
        self.assertIn("wk::vocab::lesson-pending", classify("新", index).tags)


def user_doc(max_level):
    return {"object": "user", "data": {"level": 2, "subscription": {"max_level_granted": max_level}}}


class SubscriptionTests(unittest.TestCase):
    """Subjects above max_level_granted are never used (free account: 3)."""

    def index(self, max_level):
        return WkIndex(
            vocab={"一つ": [{"id": 1, "object": "vocabulary", "level": 1}],
                   "会議": [{"id": 2, "object": "vocabulary", "level": 9}],
                   "上下": [{"id": 3, "object": "vocabulary", "level": 3}],
                   "大人": [{"id": 4, "object": "vocabulary", "level": 3},
                            {"id": 5, "object": "vocabulary", "level": 20}]},
            kanji={"一": {"id": 10, "level": 1}, "会": {"id": 11, "level": 5},
                   "議": {"id": 12, "level": 9}, "上": {"id": 13, "level": 1},
                   "下": {"id": 14, "level": 3}},
            # Progress on 会議/会/議 left over from an old paid period: must not be used.
            assignments={1: a(9), 2: a(9), 3: a(5), 10: a(9), 11: a(9), 12: a(9), 13: a(9), 14: a(9)},
            max_level=max_level,
        )

    def test_free_account_word_above_level(self):
        r = classify("会議", self.index(3))
        self.assertEqual(r.vocab_status, "above-subscription")
        self.assertIsNone(r.vocab_level)
        self.assertEqual(r.tags, ("wk::kanji::some-unknown", "wk::vocab::above-subscription"))
        self.assertEqual([k.status for k in r.kanji], ["above-subscription", "above-subscription"])
        self.assertEqual([k.level for k in r.kanji], [None, None])

    def test_free_account_up_to_level_3_is_normal(self):
        self.assertEqual(classify("一つ", self.index(3)).tags,
                         ("wk::kanji::all-known", "wk::level::01", "wk::vocab::burned"))
        self.assertEqual(classify("上下", self.index(3)).tags,
                         ("wk::kanji::all-known", "wk::level::03", "wk::vocab::known"))

    def test_kanji_above_level_in_a_word_not_in_wanikani(self):
        r = classify("会う", self.index(3))
        self.assertEqual(r.tags, ("wk::kanji::some-unknown", "wk::vocab::not-in-wk"))

    def test_ambiguous_stays_ambiguous(self):
        self.assertEqual(classify("大人", self.index(3)).vocab_status, "ambiguous")

    def test_full_subscription_uses_everything(self):
        r = classify("会議", self.index(60))
        self.assertEqual(r.tags, ("wk::kanji::all-known", "wk::level::09", "wk::vocab::burned"))

    def test_word_count_skips_words_above_level(self):
        from addon.core.word_count import wk_started_words

        for max_level, expected in ((3, {"一つ", "上下"}), (60, {"一つ", "上下", "会議"})):
            index = self.index(max_level)
            for asg in index.assignments.values():
                asg["started_at"] = "2026-01-02"  # lesson done
            self.assertEqual(wk_started_words(index), expected, max_level)

    def test_cache_without_subscription_refuses_to_build_an_index(self):
        from addon.core.cache import SubscriptionUnknown

        d = tempfile.mkdtemp()
        try:
            cache = Cache(os.path.join(d, "c.sqlite"))
            cache.upsert_subjects([subject(1, "kanji", "食", 4)])
            for doc in (None, {"data": {}}, {"data": {"subscription": {}}}, user_doc(None),
                        user_doc("3"), user_doc(True), user_doc(0)):
                if doc is not None:
                    cache.put_document("user", doc)
                with self.assertRaises(SubscriptionUnknown, msg=repr(doc)):
                    cache.load_index()
            cache.put_document("user", user_doc(3))
            self.assertEqual(cache.load_index().max_level, 3)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class IndexFromCacheTests(unittest.TestCase):
    def test_hidden_subjects_are_left_out(self):
        d = tempfile.mkdtemp()
        try:
            cache = Cache(os.path.join(d, "c.sqlite"))
            cache.upsert_subjects([
                subject(1, "kanji", "食", 4),
                subject(2, "vocabulary", "食事", 5),
                subject(3, "vocabulary", "古語", 9, hidden_at="2025-01-01T00:00:00Z"),
                subject(4, "kana_vocabulary", "ああ", 1),
                subject(5, "radical", None, 1),
            ])
            dropped = assignment(12, 4, 3, stype="kana_vocabulary")
            dropped["data"]["passed_at"] = "2026-07-15T00:00:00Z"  # passed once, now Apprentice 3
            cache.upsert_assignments([assignment(10, 1, 6), assignment(11, 2, 0, stype="vocabulary"), dropped])
            cache.put_document("user", user_doc(60))
            index = cache.load_index()
            self.assertEqual(index.max_level, 60)
            self.assertEqual(set(index.vocab), {"食事", "ああ"})
            self.assertEqual(set(index.kanji), {"食"})
            self.assertEqual(classify("古語", index).vocab_status, "not-in-wk")
            self.assertEqual(classify("食事", index).vocab_status, "lesson-pending")
            self.assertEqual(classify("食", index).kanji[0].status, "known")
            self.assertEqual(classify("ああ", index).vocab_status, "known")  # passed_at read from cache
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
