"""Bulk refresh preview, with a real Anki 26.9.4 collection. The preview only reads."""

from dataclasses import replace

from addon.i18n import tr

import unittest

import anki.collection  # noqa: F401

from addon.anki_glue.bulk import (
    NotePlan,
    auto_refresh_due,
    pick_samples,
    preview,
    removal_preview,
)
from addon.anki_glue.guard import WritesDisabled, apply_wk_tags
from addon.core.classify import WkIndex
from tests.helpers import SETTINGS, TempCollection


def a(stage, passed=None):
    if passed is None and stage >= 5:
        passed = "2026-02-01"
    return {"srs_stage": stage, "unlocked_at": "2026-01-01", "started_at": None, "passed_at": passed}


INDEX = WkIndex(
    vocab={"食事": [{"id": 100, "object": "vocabulary", "level": 5}],
           "食べる": [{"id": 101, "object": "vocabulary", "level": 3}]},
    kanji={"食": {"id": 1, "level": 4}, "事": {"id": 2, "level": 3}},
    assignments={1: a(6), 2: a(6), 100: a(3), 101: a(9)},
)
SHOKUJI = ("wk::kanji::all-known", "wk::level::05", "wk::vocab::learning")


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.t = TempCollection(profile="test")
        t = self.t
        self.shokuji = t.add(t.kiku, t.mining, "食事", ["yomitan", "is"])
        self.taberu = t.add(t.kiku, t.mining, "食べる", ["yomitan", "leech"])
        self.kana = t.add(t.kiku, t.mining, "はしゃぐ", ["yomitan"])
        # Tagged earlier with the old Turkish names: the refresh replaces them.
        self.old = t.add(t.kiku, t.mining, "食事", ["yomitan", "wk::kelime::ogreniliyor", "wk::seviye-05"])
        self.empty = t.add(t.kiku, t.mining, "", ["yomitan"])
        self.kaishi = t.add(t.kaishi, t.mining, "猫")
        self.elsewhere = t.add(t.kiku, t.kaishi_deck, "犬", ["wk::vocab::locked"])

    def tearDown(self):
        self.t.close()

    def test_preview_writes_nothing(self):
        ids = [self.shokuji, self.taberu, self.kana, self.old, self.empty, self.kaishi, self.elsewhere]
        snaps = {n: self.t.snapshot(n) for n in ids}
        mod, undo = self.t.col.mod, self.t.col.undo_status()
        preview(self.t.col, INDEX, SETTINGS)
        self.assertEqual({n: self.t.snapshot(n) for n in ids}, snaps)
        self.assertEqual(self.t.col.mod, mod)
        self.assertEqual(self.t.col.undo_status(), undo)

    def test_preview_works_in_a_locked_profile(self):
        t = TempCollection(profile="Başka Profil")
        try:
            nid = t.add(t.kiku, t.mining, "食事", ["yomitan"])
            p = preview(t.col, INDEX, SETTINGS)
            self.assertEqual(len(p.will_change), 1)
            self.assertEqual(t.col.get_note(nid).tags, ["yomitan"])
        finally:
            t.close()

    def test_counts(self):
        p = preview(self.t.col, INDEX, SETTINGS)
        self.assertTrue(p.deck_found)
        self.assertEqual(p.notes_in_deck, 6)          # the note in Kaishi deck is not in Mining Deck
        self.assertEqual(sum(p.skipped.values()), 1)  # Kaishi note type
        self.assertEqual(p.empty_word, 1)
        self.assertEqual(p.in_scope, 5)
        self.assertEqual(len(p.plans), 4)
        self.assertEqual(len(p.will_change), 4)
        self.assertEqual(p.already_tagged, 1)
        self.assertEqual(p.wk_outside_scope, 1)       # 犬, in another deck
        self.assertEqual(p.vocab_status, {"learning": 2, "burned": 1, "not-in-wk": 1})
        self.assertEqual(p.tag_counts["wk::vocab::learning"], 2)
        self.assertEqual(p.tag_counts["wk::kanji::none"], 1)
        self.assertEqual(p.removed, {"wk::kelime::ogreniliyor": 1, "wk::seviye-05": 1})

    def test_plan_matches_what_the_guard_writes(self):
        p = preview(self.t.col, INDEX, SETTINGS)
        plan = {x.note_id: x for x in p.plans}
        self.assertEqual(plan[self.old].new_wk, SHOKUJI)
        self.assertEqual(plan[self.old].old_wk, ("wk::kelime::ogreniliyor", "wk::seviye-05"))
        apply_wk_tags(self.t.col, p.wanted(), SETTINGS)
        for x in p.plans:
            tags = self.t.col.get_note(x.note_id).tags
            self.assertEqual(tuple(t for t in tags if t.startswith("wk::")), x.new_wk)
        self.assertEqual(sorted(self.t.col.get_note(self.taberu).tags)[:1], ["leech"])
        # Right after the refresh a second preview finds nothing to change.
        again = preview(self.t.col, INDEX, SETTINGS)
        self.assertEqual(again.will_change, [])
        self.assertEqual(again.wanted(), {})

    def test_refresh_is_one_undo_step(self):
        ids = [self.shokuji, self.taberu, self.kana, self.old, self.empty, self.kaishi, self.elsewhere]
        snaps = {n: self.t.snapshot(n) for n in ids}
        p = preview(self.t.col, INDEX, SETTINGS)
        r = apply_wk_tags(self.t.col, p.wanted(), SETTINGS, undo_label=tr("undo.refresh"))
        self.assertEqual(sorted(r.changed), sorted([self.shokuji, self.taberu, self.kana, self.old]))
        # Untouched: empty word, Kaishi note, note in another deck.
        for n in (self.empty, self.kaishi, self.elsewhere):
            self.assertEqual(self.t.snapshot(n), snaps[n])
        # Fields and cards of the changed notes are the same; only wk:: tags differ.
        for n in r.changed:
            after = self.t.snapshot(n)
            self.assertEqual(after["fields"], snaps[n]["fields"])
            self.assertEqual(after["cards"], snaps[n]["cards"])
            self.assertEqual([t for t in after["tags"] if not t.startswith("wk::")],
                             [t for t in snaps[n]["tags"] if not t.startswith("wk::")])
        self.assertEqual(self.t.col.undo_status().undo, tr("undo.refresh"))
        self.t.col.undo()  # one step brings everything back, old Turkish tags too
        for n in ids:
            self.assertEqual(self.t.snapshot(n)["tags"], snaps[n]["tags"])

    def test_refresh_refused_in_real_profile(self):
        t = TempCollection(profile="Başka Profil")
        try:
            nid = t.add(t.kiku, t.mining, "食事", ["yomitan"])
            p = preview(t.col, INDEX, SETTINGS)
            with self.assertRaises(WritesDisabled):
                apply_wk_tags(t.col, p.wanted(), SETTINGS, undo_label=tr("undo.refresh"))
            self.assertEqual(t.col.find_notes("tag:wk::*"), [])
            self.assertEqual(t.col.get_note(nid).tags, ["yomitan"])
        finally:
            t.close()

    def test_missing_deck(self):
        from addon.settings import Settings

        p = preview(self.t.col, INDEX, replace(SETTINGS, deck_name="Yok Böyle Deste"))
        self.assertFalse(p.deck_found)


class SampleTests(unittest.TestCase):
    def plans(self, n):
        out = []
        for i in range(n):
            status = ["known", "learning", "not-in-wk", "locked"][i % 4] if i < 8 else "known"
            out.append(NotePlan(i, f"w{i}", (), (f"wk::vocab::{status}", "wk::kanji::none")))
        return out

    def test_twenty_repeatable_and_every_status_shown(self):
        plans = self.plans(200)
        s = pick_samples(plans, 20)
        self.assertEqual(len(s), 20)
        self.assertEqual(s, pick_samples(plans, 20))
        self.assertEqual([x.note_id for x in s], sorted(x.note_id for x in s))
        shown = {t for x in s for t in x.new_wk}
        self.assertTrue({f"wk::vocab::{k}" for k in ("known", "learning", "not-in-wk", "locked")} <= shown)

    def test_fewer_notes_than_sample(self):
        self.assertEqual(len(pick_samples(self.plans(5), 20)), 5)
        self.assertEqual(pick_samples([], 20), [])


if __name__ == "__main__":
    unittest.main()


class RemovalTests(unittest.TestCase):
    def setUp(self):
        self.t = TempCollection(profile="test")
        t = self.t
        self.a = t.add(t.kiku, t.mining, "食事", ["yomitan", "is", "wk::vocab::learning", "wk::level::05"])
        self.b = t.add(t.kiku, t.mining, "犬", ["leech", "WK::Vocab::Locked", "wk::kelime::yok"])
        self.plain = t.add(t.kiku, t.mining, "猫", ["yomitan"])
        self.kaishi = t.add(t.kaishi, t.mining, "鳥", ["wk::vocab::known"])        # not Kiku
        self.elsewhere = t.add(t.kiku, t.kaishi_deck, "魚", ["wk::vocab::locked"])  # other deck
        self.ids = [self.a, self.b, self.plain, self.kaishi, self.elsewhere]

    def tearDown(self):
        self.t.close()

    def test_counts_are_read_only(self):
        snaps = {n: self.t.snapshot(n) for n in self.ids}
        mod = self.t.col.mod
        r = removal_preview(self.t.col, SETTINGS)
        self.assertEqual(r.in_scope, sorted([self.a, self.b]))
        self.assertEqual(r.total, 4)
        self.assertEqual(sum(r.outside.values()), 2)
        self.assertEqual(r.tag_counts["wk::kelime::yok"], 1)
        self.assertEqual({n: self.t.snapshot(n) for n in self.ids}, snaps)
        self.assertEqual(self.t.col.mod, mod)

    def test_removes_only_wk_tags_in_one_undo_step(self):
        snaps = {n: self.t.snapshot(n) for n in self.ids}
        r = removal_preview(self.t.col, SETTINGS)
        res = apply_wk_tags(self.t.col, r.wanted(), SETTINGS, undo_label=tr("undo.remove"))
        self.assertEqual(sorted(res.changed), sorted([self.a, self.b]))
        self.assertEqual(sorted(self.t.col.get_note(self.a).tags), ["is", "yomitan"])
        self.assertEqual(self.t.col.get_note(self.b).tags, ["leech"])
        for n in (self.a, self.b):
            after = self.t.snapshot(n)
            self.assertEqual(after["fields"], snaps[n]["fields"])
            self.assertEqual(after["cards"], snaps[n]["cards"])
        for n in (self.plain, self.kaishi, self.elsewhere):  # not ours to touch
            self.assertEqual(self.t.snapshot(n), snaps[n])
        # Only the out-of-scope notes still carry wk:: tags.
        self.assertEqual(sorted(self.t.col.find_notes("tag:wk::*")), sorted([self.kaishi, self.elsewhere]))
        self.assertEqual(removal_preview(self.t.col, SETTINGS).in_scope, [])
        self.assertEqual(self.t.col.undo_status().undo, tr("undo.remove"))
        self.t.col.undo()
        for n in self.ids:
            self.assertEqual(self.t.snapshot(n)["tags"], snaps[n]["tags"])

    def test_refresh_then_remove_leaves_no_wk_tag(self):
        t = TempCollection(profile="test")
        try:
            ids = [t.add(t.kiku, t.mining, w, ["yomitan"]) for w in ("食事", "食べる", "はしゃぐ")]
            apply_wk_tags(t.col, preview(t.col, INDEX, SETTINGS).wanted(), SETTINGS)
            self.assertEqual(len(t.col.find_notes("tag:wk::*")), 3)
            apply_wk_tags(t.col, removal_preview(t.col, SETTINGS).wanted(), SETTINGS)
            self.assertEqual(t.col.find_notes("tag:wk::*"), [])
            self.assertEqual([t.col.get_note(n).tags for n in ids], [["yomitan"]] * 3)
        finally:
            t.close()

    def test_refused_in_real_profile(self):
        t = TempCollection(profile="Başka Profil")
        try:
            nid = t.add(t.kiku, t.mining, "食事", ["yomitan", "wk::vocab::known"])
            r = removal_preview(t.col, SETTINGS)
            self.assertEqual(r.in_scope, [nid])  # counting works everywhere
            with self.assertRaises(WritesDisabled):
                apply_wk_tags(t.col, r.wanted(), SETTINGS, undo_label=tr("undo.remove"))
            self.assertEqual(sorted(t.col.get_note(nid).tags), ["wk::vocab::known", "yomitan"])
        finally:
            t.close()


class DailyRefreshTests(unittest.TestCase):
    def test_due_only_when_on_and_not_yet_today(self):
        self.assertFalse(auto_refresh_due(False, None, "2026-12-04"))          # setting off (default)
        self.assertFalse(auto_refresh_due(False, "2026-12-01", "2026-12-04"))
        self.assertTrue(auto_refresh_due(True, None, "2026-12-04"))            # never ran
        self.assertTrue(auto_refresh_due(True, "2026-12-03", "2026-12-04"))    # new day
        self.assertFalse(auto_refresh_due(True, "2026-12-04", "2026-12-04"))   # already today

    def test_default_setting_is_off(self):
        self.assertFalse(SETTINGS.auto_refresh_daily)

    def test_last_day_is_kept_per_profile(self):
        import os
        import shutil
        import tempfile

        from addon.core.cache import Cache

        d = tempfile.mkdtemp(prefix="kk-auto-")
        try:
            c = Cache(os.path.join(d, "c.sqlite"))
            self.assertIsNone(c.last_auto_refresh("test"))
            c.set_last_auto_refresh("test", "2026-12-04")
            self.assertEqual(Cache(os.path.join(d, "c.sqlite")).last_auto_refresh("test"), "2026-12-04")
            self.assertIsNone(c.last_auto_refresh("Çalışma 1"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_only_changed_notes_are_saved(self):
        t = TempCollection(profile="test")
        try:
            ids = [t.add(t.kiku, t.mining, w, ["yomitan"]) for w in ("食事", "食べる", "はしゃぐ")]
            apply_wk_tags(t.col, preview(t.col, INDEX, SETTINGS).wanted(), SETTINGS)
            snaps = {n: t.snapshot(n) for n in ids}
            # WaniKani changed for one word only: 食事 became Guru.
            changed_index = WkIndex(INDEX.vocab, INDEX.kanji, {**INDEX.assignments, 100: a(5)})
            p = preview(t.col, changed_index, SETTINGS)
            self.assertEqual(list(p.wanted()), [ids[0]])
            r = apply_wk_tags(t.col, p.wanted(), SETTINGS, undo_label=tr("undo.daily"))
            self.assertEqual(r.changed, [ids[0]])
            self.assertIn("wk::vocab::known", t.col.get_note(ids[0]).tags)
            for n in ids[1:]:
                self.assertEqual(t.snapshot(n), snaps[n])  # mod time too: not saved
            self.assertEqual(t.col.undo_status().undo, tr("undo.daily"))
        finally:
            t.close()
