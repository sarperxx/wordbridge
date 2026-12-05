"""Tagging newly added notes, with a real Anki 26.9.4 collection."""

import os
import shutil
import tempfile
import unittest

import anki.collection  # noqa: F401
from anki import hooks

from addon.anki_glue import guard
from addon.i18n import tr
from addon.anki_glue.on_add import tag_notes
from addon.core.cache import Cache
from addon.core.classify import WkIndex
from addon.core.sync import (
    TAGGING_RESOURCES,
    is_fresh,
    ready_for_tagging,
    seconds_until_retry,
    sync,
)
from addon.core.wanikani_client import Client, NetworkError
from tests.fake_wanikani import FAKE_TOKEN, FakeClock, FakeWaniKani, assignment, subject
from tests.helpers import SETTINGS, TempCollection


def a(stage, passed=None):
    if passed is None and stage >= 5:
        passed = "2026-02-01"
    return {"srs_stage": stage, "unlocked_at": "2026-01-01", "started_at": None, "passed_at": passed}


INDEX = WkIndex(
    vocab={"食事": [{"id": 100, "object": "vocabulary", "level": 5}]},
    kanji={"食": {"id": 1, "level": 4}, "事": {"id": 2, "level": 3}},
    assignments={1: a(6), 2: a(6), 100: a(3)},
)
EXPECTED = ["wk::kanji::all-known", "wk::vocab::learning", "wk::level::05"]


class HookTests(unittest.TestCase):
    """The hook used by main.py sees notes from col.add_note (Add window and
    AnkiConnect/Yomitan) and col.add_notes, and the id is set after the add."""

    def setUp(self):
        self.t = TempCollection(profile="test")
        self.seen = []
        self.hook = lambda col, note, deck_id: self.seen.append((note, deck_id))
        hooks.note_will_be_added.append(self.hook)

    def tearDown(self):
        hooks.note_will_be_added.remove(self.hook)
        self.t.close()

    def test_add_note_path(self):
        nid = self.t.add(self.t.kiku, self.t.mining, "食事")
        self.assertEqual(len(self.seen), 1)
        note, deck_id = self.seen[0]
        self.assertEqual(note.id, nid)  # id is filled in after the add
        self.assertEqual(deck_id, self.t.mining)

    def test_add_notes_path(self):
        from anki.collection import AddNoteRequest

        notes = []
        for w in ("一", "二"):
            n = self.t.col.new_note(self.t.kiku)
            n.fields[0] = w
            notes.append(n)
        self.t.col.add_notes([AddNoteRequest(n, self.t.mining) for n in notes])
        self.assertEqual(len(self.seen), 2)
        self.assertTrue(all(n.id for n, _ in self.seen))


class TagNotesTests(unittest.TestCase):
    def setUp(self):
        self.t = TempCollection(profile="test")

    def tearDown(self):
        self.t.close()

    def test_new_note_gets_tags_others_kept(self):
        nid = self.t.add(self.t.kiku, self.t.mining, "食事", ["yomitan", "is"])
        before = self.t.snapshot(nid)
        run = tag_notes(self.t.col, INDEX, [nid], SETTINGS)
        self.assertEqual(run.result.changed, [nid])
        after = self.t.snapshot(nid)
        self.assertEqual(sorted(after["tags"]), sorted(["yomitan", "is"] + EXPECTED))
        self.assertEqual(after["fields"], before["fields"])
        self.assertEqual(after["cards"], before["cards"])
        self.assertEqual(run.done_ids(), [nid])

    def test_processing_twice_changes_nothing(self):
        nid = self.t.add(self.t.kiku, self.t.mining, "食事", ["yomitan"])
        tag_notes(self.t.col, INDEX, [nid], SETTINGS)
        snap = self.t.snapshot(nid)
        undo = self.t.col.undo_status()
        run = tag_notes(self.t.col, INDEX, [nid, nid], SETTINGS)
        self.assertEqual(run.result.changed, [])
        self.assertEqual(run.result.unchanged, [nid])
        self.assertEqual(self.t.snapshot(nid), snap)       # mod time too: not saved
        self.assertEqual(self.t.col.undo_status(), undo)   # no new undo step

    def test_undo_removes_only_our_tags(self):
        nid = self.t.add(self.t.kiku, self.t.mining, "食事", ["yomitan"])
        tag_notes(self.t.col, INDEX, [nid], SETTINGS)
        self.assertEqual(self.t.col.undo_status().undo, tr("undo.tags"))
        self.t.col.undo()
        self.assertEqual(self.t.col.get_note(nid).tags, ["yomitan"])  # note still exists

    def test_skipped_cases_are_finished_without_writing(self):
        kaishi = self.t.add(self.t.kaishi, self.t.mining, "猫")
        other_deck = self.t.add(self.t.kiku, self.t.kaishi_deck, "犬")
        empty = self.t.add(self.t.kiku, self.t.mining, "")
        gone = self.t.add(self.t.kiku, self.t.mining, "消")
        self.t.col.remove_notes([gone])  # test setup only: simulates a deleted note
        snaps = {n: self.t.snapshot(n) for n in (kaishi, other_deck, empty)}
        run = tag_notes(self.t.col, INDEX, [kaishi, other_deck, empty, gone], SETTINGS)
        self.assertEqual(run.missing, [gone])
        self.assertEqual(run.empty_word, [empty])
        self.assertEqual(sorted(run.out_of_scope), sorted([kaishi, other_deck]))
        self.assertEqual(sorted(run.done_ids()), sorted([kaishi, other_deck, empty, gone]))
        for n, snap in snaps.items():
            self.assertEqual(self.t.snapshot(n), snap)

    def test_word_not_in_wanikani_gets_not_in_wk(self):
        nid = self.t.add(self.t.kiku, self.t.mining, "はしゃぐ")
        tag_notes(self.t.col, INDEX, [nid], SETTINGS)
        self.assertEqual(sorted(self.t.col.get_note(nid).tags), ["wk::kanji::none", "wk::vocab::not-in-wk"])


class LockedProfileTests(unittest.TestCase):
    def test_real_profile_is_never_written(self):
        t = TempCollection(profile="Başka Profil")
        try:
            nid = t.add(t.kiku, t.mining, "食事", ["yomitan"])
            snap = t.snapshot(nid)
            with self.assertRaises(guard.WritesDisabled):
                tag_notes(t.col, INDEX, [nid], SETTINGS)
            self.assertEqual(t.snapshot(nid), snap)
            self.assertEqual(t.col.find_notes("tag:wk::*"), [])
        finally:
            t.close()


class QueueAndOfflineTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="kk-q-")
        self.cache = Cache(os.path.join(self.dir, "c.sqlite"))
        self.server = FakeWaniKani(per_page=10)
        self.server.subjects = [subject(1, "kanji", "食", 4), subject(2, "kanji", "事", 3),
                                subject(100, "vocabulary", "食事", 5, components=[1, 2])]
        self.server.assignments = [assignment(10, 1, 6), assignment(11, 2, 6),
                                   assignment(12, 100, 3, stype="vocabulary")]
        self.wall = FakeClock(2_000_000.0)
        self.mono = FakeClock()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def client(self, transport):
        return Client(FAKE_TOKEN, transport=transport, clock=self.mono, sleep=self.mono.sleep)

    def offline(self, url, headers, timeout):
        raise NetworkError("İnternet yok")

    def test_queue_is_per_profile(self):
        self.cache.add_pending("test", [5, 6, 5], 1.0)
        self.cache.add_pending("Çalışma 1", [5], 1.0)
        self.assertEqual(self.cache.pending("test"), [5, 6])
        self.cache.remove_pending("test", [5])
        self.assertEqual(self.cache.pending("test"), [6])
        self.assertEqual(self.cache.pending("Çalışma 1"), [5])

    def test_offline_keeps_notes_queued_then_tags_when_online(self):
        t = TempCollection(profile="test")
        try:
            nid = t.add(t.kiku, t.mining, "食事", ["yomitan"])
            self.cache.add_pending("test", [nid], self.wall())
            # 1) No internet: nothing downloaded, not ready, note stays queued, nothing written.
            report = sync(self.cache, self.client(self.offline), TAGGING_RESOURCES, now=self.wall)
            self.assertEqual(set(report.errors), {"subjects", "assignments", "user"})
            self.assertFalse(ready_for_tagging(self.cache))
            self.assertEqual(self.cache.pending("test"), [nid])
            self.assertEqual(t.col.get_note(nid).tags, ["yomitan"])
            # 2) Connection back after the 5-minute pause: data arrives, note is tagged.
            self.wall.t += 5 * 60 + 1
            sync(self.cache, self.client(self.server), TAGGING_RESOURCES, now=self.wall)
            self.assertTrue(ready_for_tagging(self.cache))
            run = tag_notes(t.col, self.cache.load_index(), self.cache.pending("test"), SETTINGS)
            self.cache.remove_pending("test", run.done_ids())
            self.assertEqual(self.cache.pending("test"), [])
            self.assertEqual(sorted(t.col.get_note(nid).tags), sorted(["yomitan"] + EXPECTED))
        finally:
            t.close()

    def test_failed_refresh_after_earlier_success_is_not_ready(self):
        sync(self.cache, self.client(self.server), TAGGING_RESOURCES, now=self.wall)
        self.assertTrue(ready_for_tagging(self.cache))
        self.wall.t += 5 * 60 + 1
        sync(self.cache, self.client(self.offline), ("assignments",), now=self.wall)
        self.assertFalse(ready_for_tagging(self.cache))  # stale progress is not used

    def test_seconds_until_retry_after_failure(self):
        sync(self.cache, self.client(self.server), TAGGING_RESOURCES, now=self.wall)
        self.assertEqual(seconds_until_retry(self.cache, self.wall()), 0.0)  # ready
        self.wall.t += 5 * 60 + 1
        sync(self.cache, self.client(self.offline), ("assignments",), now=self.wall)
        self.assertAlmostEqual(seconds_until_retry(self.cache, self.wall()), 5 * 60, delta=1)
        self.wall.t += 4 * 60
        self.assertAlmostEqual(seconds_until_retry(self.cache, self.wall()), 60, delta=1)
        # During the wait an automatic attempt does not ask for the failed data again
        # (only "user" may be fetched, on its own 5-minute clock) and stays not ready...
        self.server.requests.clear()
        r = sync(self.cache, self.client(self.server), TAGGING_RESOURCES, now=self.wall)
        self.assertNotIn("assignments", self.server.paths())
        self.assertNotIn("subjects", self.server.paths())
        self.assertFalse(ready_for_tagging(self.cache))
        self.assertIn("assignments", r.skipped)
        # ...a manual "process now" asks only for the stale data (one request) and is ready.
        stale = tuple(n for n in TAGGING_RESOURCES if not is_fresh(self.cache, n))
        self.assertEqual(stale, ("assignments",))
        self.server.requests.clear()
        sync(self.cache, self.client(self.server), stale, now=self.wall, force=True)
        self.assertEqual(self.server.paths(), ["assignments"])
        self.assertTrue(ready_for_tagging(self.cache))

    def test_recent_data_within_limits_is_ready_without_requests(self):
        sync(self.cache, self.client(self.server), TAGGING_RESOURCES, now=self.wall)
        self.server.requests.clear()
        self.wall.t += 60
        r = sync(self.cache, self.client(self.server), TAGGING_RESOURCES, now=self.wall)
        self.assertEqual(self.server.requests, [])
        self.assertEqual(set(r.skipped), {"subjects", "assignments", "user"})
        self.assertTrue(ready_for_tagging(self.cache))


if __name__ == "__main__":
    unittest.main()
