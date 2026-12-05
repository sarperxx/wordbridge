import os
import shutil
import tempfile
import unittest

from addon.core import sync as sync_mod
from addon.core.cache import Cache
from addon.core.sync import DAY, FIVE_MINUTES, sync
from addon.core.wanikani_client import Client, Response
from tests.fake_wanikani import FAKE_TOKEN, FakeClock, FakeWaniKani, assignment, subject

T1 = "2026-01-01T00:00:00.000000Z"
T2 = "2026-02-01T00:00:00.000000Z"


class CacheSyncTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="kk-cache-")
        self.cache = Cache(os.path.join(self.dir, "wanikani.sqlite"))
        self.server = FakeWaniKani(per_page=2)
        self.server.subjects = [
            subject(1, "kanji", "食", 5, T1),
            subject(2, "kanji", "事", 3, T1),
            subject(3, "vocabulary", "食事", 5, T1, components=[1, 2]),
            subject(4, "kana_vocabulary", "ああ", 1, T1),
            subject(5, "radical", None, 1, T1),
        ]
        self.server.assignments = [
            assignment(10, 1, 5, T1), assignment(11, 2, 2, T1),
            assignment(12, 3, 0, T1, stype="vocabulary"),
        ]
        self.wall = FakeClock(start=2_000_000.0)
        self.mono = FakeClock()
        self.client = Client(FAKE_TOKEN, transport=self.server, clock=self.mono, sleep=self.mono.sleep)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_sync(self, **kw):
        return sync(self.cache, self.client, now=self.wall, **kw)

    def test_first_sync_downloads_everything_except_radicals(self):
        r = self.run_sync()
        self.assertEqual(r.errors, {})
        self.assertEqual(r.fetched, {"subjects": 4, "assignments": 3, "user": 1, "summary": 1})
        # subjects: 4 items / 2 per page = 2 requests; assignments: 3 -> 2; user 1; summary 1
        self.assertEqual(r.requests, 6)
        self.assertEqual(self.cache.counts(),
                         {"kanji": 2, "vocabulary": 1, "kana_vocabulary": 1, "assignments": 3})
        self.assertEqual(self.cache.document("user")["data"]["level"], 7)
        q = [q for p, q, _ in self.server.requests if p == "subjects"][0]
        self.assertEqual(q["types"], "kanji,vocabulary,kana_vocabulary")
        self.assertNotIn("updated_after", q)

    def test_subjects_are_trimmed(self):
        self.run_sync()
        s = self.cache.subjects_by_characters("食事")[0]
        self.assertEqual(s["data"]["component_subject_ids"], [1, 2])
        self.assertEqual(s["data"]["level"], 5)
        self.assertNotIn("context_sentences", s["data"])
        self.assertNotIn("pronunciation_audios", s["data"])

    def test_second_run_within_limits_sends_no_request(self):
        self.run_sync()
        before = len(self.server.requests)
        self.wall.t += 60
        r = self.run_sync()
        self.assertEqual(len(self.server.requests), before)
        self.assertEqual(r.requests, 0)
        self.assertEqual(set(r.skipped), {"subjects", "assignments", "user", "summary"})

    def test_after_5_minutes_only_changed_assignments_are_requested(self):
        self.run_sync()
        self.server.assignments.append(assignment(13, 4, 1, T2, stype="kana_vocabulary"))
        self.server.assignments[1] = assignment(11, 2, 5, T2)
        self.server.requests.clear()
        self.wall.t += FIVE_MINUTES + 1
        r = self.run_sync()
        self.assertEqual(sorted(self.server.paths()), ["assignments", "summary", "user"])
        q = [q for p, q, _ in self.server.requests if p == "assignments"][0]
        self.assertEqual(q["updated_after"], T1)
        self.assertEqual(r.fetched["assignments"], 2)  # only the two changed ones came back
        self.assertEqual(r.requests, 3)
        self.assertEqual(self.cache.assignment_for_subject(2)["srs_stage"], 5)
        self.assertEqual(self.cache.counts()["assignments"], 4)

    def test_subjects_at_most_once_a_day(self):
        self.run_sync()
        self.wall.t += DAY - 10
        self.assertIn("subjects", self.run_sync(resources=("subjects",)).skipped)
        self.server.subjects.append(subject(6, "kanji", "新", 7, T2))
        self.server.requests.clear()
        self.wall.t += 20
        r = self.run_sync(resources=("subjects",))
        self.assertEqual(r.fetched["subjects"], 1)
        self.assertEqual(self.server.requests[0][1]["updated_after"], T1)

    def test_nothing_changed_keeps_updated_after(self):
        self.run_sync()
        self.wall.t += DAY + 1
        self.run_sync(resources=("subjects",))  # empty result: data_updated_at is None
        self.assertEqual(self.cache.sync_state("subjects").updated_after, T1)

    def test_failure_blocks_retry_for_5_minutes_and_others_continue(self):
        self.server.script = [Response(404, {}, b"")]  # first request (subjects) fails
        r = self.run_sync()
        self.assertIn("subjects", r.errors)
        self.assertEqual(set(r.fetched), {"assignments", "user", "summary"})
        self.wall.t += 60
        self.assertIn("subjects", self.run_sync(resources=("subjects",)).skipped)
        self.wall.t += FIVE_MINUTES
        r = self.run_sync(resources=("subjects",))
        self.assertEqual(r.fetched, {"subjects": 4})
        self.assertEqual(self.cache.sync_state("subjects").updated_after, T1)

    def test_rejected_token_stops_everything(self):
        client = Client("yanlis", transport=self.server, clock=self.mono, sleep=self.mono.sleep)
        r = sync(self.cache, client, now=self.wall)
        self.assertEqual(list(r.errors), ["subjects"])
        self.assertEqual(len(self.server.requests), 1)

    def test_force_ignores_limits(self):
        self.run_sync()
        r = self.run_sync(force=True, resources=("user",))
        self.assertEqual(r.fetched, {"user": 1})

    def test_cache_survives_reopen(self):
        self.run_sync()
        again = Cache(self.cache.path)
        self.assertEqual(again.counts()["assignments"], 3)
        self.assertEqual(sync_mod.due_in(again, "subjects", self.wall()) > 0, True)


if __name__ == "__main__":
    unittest.main()


class AuthFlagTests(CacheSyncTests):
    def test_rejected_token_sets_auth_failed(self):
        bad = Client("yanlis-token", transport=self.server, clock=self.mono, sleep=self.mono.sleep)
        r = sync(self.cache, bad, resources=("user", "summary"), now=self.wall)
        self.assertTrue(r.auth_failed)
        self.assertEqual(list(r.errors), ["user"])  # stops after the first 401

    def test_good_token_does_not(self):
        self.assertFalse(self.run_sync(resources=("user",)).auth_failed)
