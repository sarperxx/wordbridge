"""Guard against a real Anki 26.9.4 collection in a temp folder."""

from dataclasses import replace

import os
import tempfile
import unittest

import anki.collection  # noqa: F401  (loads anki in the right order)

from addon.anki_glue import guard
from addon.i18n import tr
from addon.anki_glue.guard import GuardError, WritesDisabled, apply_wk_tags, check_scope
from addon.core.approvals import ApprovalStore, approval_key
from tests.helpers import APPROVALS, SETTINGS, TempCollection


class WriteLockTests(unittest.TestCase):
    """Writing needs the user's approval for that collection; the default is closed."""

    def try_write(self, profile, approved=None):
        t = TempCollection(profile=profile, approved=approved)
        try:
            nid = t.add(t.kiku, t.mining, "食べる", ["yomitan"])
            before = t.snapshot(nid)
            allowed = guard.writes_allowed(t.col, SETTINGS)
            try:
                apply_wk_tags(t.col, {nid: ["wk::vocab::not-in-wk"]}, SETTINGS)
                wrote = True
            except WritesDisabled:
                wrote = False
                self.assertEqual(t.snapshot(nid), before)  # nothing changed
            return allowed, wrote
        finally:
            t.close()

    def test_approved_profile_is_writable(self):
        for name in ("test", "Çalışma 1", "Any Profile"):
            self.assertEqual(self.try_write(name, approved=True), (True, True), name)

    def test_profiles_are_locked_until_approved(self):
        # The profile name no longer matters: "test" and the old real profile are locked too.
        for name in ("test", "Çalışma 1", "User 1", "Başka Profil"):
            self.assertEqual(self.try_write(name, approved=False), (False, False), name)

    def test_approval_does_not_carry_over_to_another_profile(self):
        a = TempCollection(profile="A", approved=True)
        b = TempCollection(profile="B", approved=False)
        same_name = TempCollection(profile="A", approved=False)  # same name, other folder
        try:
            self.assertTrue(guard.writes_allowed(a.col, SETTINGS))
            self.assertFalse(guard.writes_allowed(b.col, SETTINGS))
            self.assertFalse(guard.writes_allowed(same_name.col, SETTINGS))
        finally:
            a.close(), b.close(), same_name.close()

    def test_revoking_locks_again(self):
        t = TempCollection(profile="test")
        try:
            nid = t.add(t.kiku, t.mining, "食べる")
            self.assertTrue(guard.writes_allowed(t.col, SETTINGS))
            APPROVALS.revoke(approval_key(t.path))
            self.assertFalse(guard.writes_allowed(t.col, SETTINGS))
            with self.assertRaises(WritesDisabled):
                apply_wk_tags(t.col, {nid: ["wk::a"]}, SETTINGS)
            self.assertEqual(t.col.find_notes("tag:wk::*"), [])
        finally:
            t.close()

    def test_decomposed_unicode_path_is_the_same_profile(self):
        import unicodedata

        t = TempCollection(profile=unicodedata.normalize("NFD", "Çalışma 1"), approved=False)
        try:
            nfc = unicodedata.normalize("NFC", t.path)
            APPROVALS.approve(approval_key(nfc), 0.0, SETTINGS.scope)
            self.assertTrue(guard.writes_allowed(t.col, SETTINGS))
            APPROVALS.revoke(approval_key(nfc))
        finally:
            t.close()

    def test_no_store_means_locked(self):
        t = TempCollection(profile="test")
        try:
            guard.configure_approvals(None)
            self.assertFalse(guard.writes_allowed(t.col, SETTINGS))
        finally:
            guard.configure_approvals(APPROVALS)
            t.close()

    def test_broken_approval_file_means_locked(self):
        t = TempCollection(profile="test", approved=False)
        try:
            for content in ("", "{", "[]", '{"version": 2, "approved": {}}',
                            '{"version": 1, "approved": []}',
                            '{"version": 1, "approved": {"%s": "yes"}}' % approval_key(t.path),
                            # 0.5.0 format (no scope): counts as nothing approved.
                            '{"version": 1, "approved": {"%s": 1.0}}' % approval_key(t.path),
                            '{"version": 2, "approved": {"%s": 1.0}}' % approval_key(t.path),
                            '{"version": 2, "approved": {"%s": {"at": 1.0}}}' % approval_key(t.path),
                            '{"version": 2, "approved": {"%s": {"at": 1.0, "scope": ["", "Kiku"]}}}'
                            % approval_key(t.path)):
                path = os.path.join(t.dir, "bozuk.json")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                guard.configure_approvals(ApprovalStore(path))
                self.assertFalse(guard.writes_allowed(t.col, SETTINGS), content)
        finally:
            guard.configure_approvals(APPROVALS)
            t.close()

    def test_approval_is_bound_to_deck_and_note_type(self):
        t = TempCollection(profile="test")
        try:
            nid = t.add(t.kiku, t.mining, "食事")
            self.assertTrue(guard.writes_allowed(t.col, SETTINGS))
            other_deck = replace(SETTINGS, deck_name="Kaishi 1.5k")
            other_type = replace(SETTINGS, note_type="Kiku iki kart")
            other_field = replace(SETTINGS, expression_field="Glossary")
            self.assertFalse(guard.writes_allowed(t.col, other_deck))
            self.assertFalse(guard.writes_allowed(t.col, other_type))
            self.assertTrue(guard.writes_allowed(t.col, other_field))  # field is not the scope
            before = t.snapshot(nid)
            with self.assertRaises(WritesDisabled):
                apply_wk_tags(t.col, {nid: ["wk::a"]}, other_type)
            self.assertEqual(t.snapshot(nid), before)
            self.assertEqual(APPROVALS.approved_scope(approval_key(t.path)), SETTINGS.scope)
        finally:
            t.close()

    def test_unconfigured_settings_are_locked(self):
        from addon.settings import Settings
        t = TempCollection(profile="test")
        try:
            self.assertFalse(guard.writes_allowed(t.col, Settings()))
            self.assertFalse(Settings().configured)
            with self.assertRaises(ValueError):
                APPROVALS.approve(approval_key(t.path), 0.0, Settings().scope)
        finally:
            t.close()

    def test_unreadable_path_is_locked(self):
        class NoPath:
            @property
            def path(self):
                raise RuntimeError("kapalı")

        class WrongFile:
            path = "/x/test/baska.anki2"

        class EmptyPath:
            path = ""

        for col in (NoPath(), WrongFile(), EmptyPath()):
            self.assertFalse(guard.writes_allowed(col, SETTINGS))

    def test_approval_file_survives_and_keeps_others(self):
        path = os.path.join(tempfile.mkdtemp(prefix="kk-ap-"), "a.json")
        store = ApprovalStore(path)
        k1, k2 = approval_key("/a/P1/collection.anki2"), approval_key("/a/P2/collection.anki2")
        store.approve(k1, 1.0, SETTINGS.scope)
        store.approve(k2, 2.0, SETTINGS.scope)
        store.revoke(k1)
        self.assertFalse(ApprovalStore(path).is_approved(k1, SETTINGS.scope))
        self.assertTrue(ApprovalStore(path).is_approved(k2, SETTINGS.scope))
        self.assertIsNone(approval_key("/a/P1/other.anki2"))
        with self.assertRaises(ValueError):
            store.approve(None, 0.0, SETTINGS.scope)


class GuardWithAnkiTests(unittest.TestCase):
    def setUp(self):
        self.t = TempCollection(profile="test")
        self.col = self.t.col
        self.kiku = self.t.add(self.t.kiku, self.t.mining, "食べる", ["yomitan", "is", "leech"])

    def tearDown(self):
        self.t.close()

    # --- only wk:: tags change -------------------------------------------
    def test_adds_wk_and_keeps_is_yomitan_leech(self):
        before = self.t.snapshot(self.kiku)
        res = apply_wk_tags(self.col, {self.kiku: ["wk::vocab::not-in-wk", "wk::kanji::none"]}, SETTINGS)
        self.assertEqual(res.changed, [self.kiku])
        after = self.t.snapshot(self.kiku)
        self.assertEqual(
            sorted(after["tags"]),
            sorted(["yomitan", "is", "leech", "wk::vocab::not-in-wk", "wk::kanji::none"]),
        )
        self.assertEqual(after["fields"], before["fields"])
        self.assertEqual(after["mid"], before["mid"])
        self.assertEqual(after["cards"], before["cards"])

    def test_field_change_attempt_is_refused(self):
        # A caller holding a Note with an edited field cannot pass it to the guard...
        note = self.col.get_note(self.kiku)
        note.fields[0] = "değiştirildi"
        with self.assertRaises(GuardError):
            apply_wk_tags(self.col, {note: ["wk::vocab::not-in-wk"]}, SETTINGS)
        # ...and writing by id saves a fresh copy: the edited field never lands.
        apply_wk_tags(self.col, {self.kiku: ["wk::vocab::not-in-wk"]}, SETTINGS)
        self.assertEqual(self.col.get_note(self.kiku).fields[0], "食べる")

    def test_other_tags_cannot_be_added_or_removed(self):
        for bad in (["leech"], ["wk::ok", "is"], ["-leech"], ["yomitan"]):
            before = self.t.snapshot(self.kiku)
            with self.assertRaises(GuardError, msg=bad):
                apply_wk_tags(self.col, {self.kiku: bad}, SETTINGS)
            self.assertEqual(self.t.snapshot(self.kiku), before)

    def test_bad_input_in_batch_writes_nothing(self):
        other = self.t.add(self.t.kiku, self.t.mining, "飲む")
        before = (self.t.snapshot(self.kiku), self.t.snapshot(other))
        with self.assertRaises(GuardError):
            apply_wk_tags(self.col, {self.kiku: ["wk::a"], other: ["leech"]}, SETTINGS)
        self.assertEqual((self.t.snapshot(self.kiku), self.t.snapshot(other)), before)

    def test_tags_as_string_refused(self):
        with self.assertRaises(GuardError):
            apply_wk_tags(self.col, {self.kiku: "wk::a"}, SETTINGS)

    def test_idempotent_second_run_saves_nothing(self):
        apply_wk_tags(self.col, {self.kiku: ["wk::vocab::not-in-wk"]}, SETTINGS)
        mod = self.t.snapshot(self.kiku)["mod"]
        res = apply_wk_tags(self.col, {self.kiku: ["wk::vocab::not-in-wk"]}, SETTINGS)
        self.assertEqual(res.changed, [])
        self.assertEqual(res.unchanged, [self.kiku])
        self.assertEqual(self.t.snapshot(self.kiku)["mod"], mod)

    def test_remove_all_wk_leaves_everything_else(self):
        apply_wk_tags(self.col, {self.kiku: ["wk::vocab::not-in-wk", "wk::level::05"]}, SETTINGS)
        apply_wk_tags(self.col, {self.kiku: []}, SETTINGS)
        self.assertEqual(sorted(self.col.get_note(self.kiku).tags), ["is", "leech", "yomitan"])
        self.assertEqual(self.col.find_notes("tag:wk::*"), [])

    def test_one_undo_step_restores(self):
        a = self.t.add(self.t.kiku, self.t.mining, "飲む", ["yomitan"])
        res = apply_wk_tags(self.col, {self.kiku: ["wk::x"], a: ["wk::y"]}, SETTINGS)
        self.assertIsNotNone(res.changes)
        self.assertEqual(self.col.undo_status().undo, tr("undo.tags"))
        self.col.undo()
        self.assertEqual(self.col.find_notes("tag:wk::*"), [])
        # The note additions themselves are still there (only our step was undone).
        self.assertEqual(len(self.col.find_notes("")), 2)

    # --- deck and note type scope -----------------------------------------
    def test_kaishi_and_migaku_in_mining_deck_are_skipped(self):
        kaishi = self.t.add(self.t.kaishi, self.t.mining, "猫", ["x"])
        migaku = self.t.add(self.t.migaku, self.t.mining, "文")
        before = (self.t.snapshot(kaishi), self.t.snapshot(migaku))
        res = apply_wk_tags(self.col, {kaishi: ["wk::a"], migaku: ["wk::a"]}, SETTINGS)
        self.assertEqual(set(res.skipped), {kaishi, migaku})
        self.assertIn("not tipi", res.skipped[kaishi])
        self.assertEqual((self.t.snapshot(kaishi), self.t.snapshot(migaku)), before)

    def test_kiku_in_other_deck_is_skipped(self):
        other = self.t.add(self.t.kiku, self.t.kaishi_deck, "犬")
        before = self.t.snapshot(other)
        res = apply_wk_tags(self.col, {other: ["wk::a"]}, SETTINGS)
        self.assertIn(other, res.skipped)
        self.assertEqual(self.t.snapshot(other), before)

    def test_kiku_in_subdeck_is_skipped(self):
        sub = self.col.decks.id("Mining Deck::Alt")
        other = self.t.add(self.t.kiku, sub, "犬")
        self.assertFalse(check_scope(self.col, self.col.get_note(other), SETTINGS).ok)

    def test_note_with_one_card_elsewhere_is_skipped(self):
        cfg = replace(SETTINGS, note_type="Kiku iki kart")
        APPROVALS.approve(approval_key(self.t.path), 0.0, cfg.scope)  # test setup only
        two = self.t.add(self.t.kiku2, self.t.mining, "走る")
        self.assertTrue(check_scope(self.col, self.col.get_note(two), cfg).ok)
        cards = self.col.get_note(two).cards()
        self.assertEqual(len(cards), 2)
        self.col.set_deck([cards[1].id], self.t.kaishi_deck)
        before = self.t.snapshot(two)
        res = apply_wk_tags(self.col, {two: ["wk::a"]}, cfg)
        self.assertEqual(res.skipped, {two: "kartlarından biri başka destede"})
        self.assertEqual(self.t.snapshot(two), before)

    def test_card_in_filtered_deck_counts_as_home_deck(self):
        did = self.col.decks.new_filtered("Filtre")
        deck = self.col.decks.get(did)
        deck["terms"] = [['deck:"Mining Deck"', 100, 0]]
        self.col.decks.save(deck)
        self.col.sched.rebuild_filtered_deck(did)
        card = self.col.get_note(self.kiku).cards()[0]
        self.assertEqual(card.did, did)  # really moved to the filtered deck
        self.assertTrue(check_scope(self.col, self.col.get_note(self.kiku), SETTINGS).ok)

    def test_scope_follows_settings(self):
        cfg_kaishi_deck = replace(SETTINGS, deck_name="Kaishi 1.5k")
        self.assertFalse(check_scope(self.col, self.col.get_note(self.kiku), cfg_kaishi_deck).ok)


if __name__ == "__main__":
    unittest.main()
