"""Pure tag-planning rules of the guard (no Anki needed)."""

import unittest

from addon.anki_glue import guard
from addon.anki_glue.guard import GuardError, plan_tags, validate_wk_tags


class PlanTagsTests(unittest.TestCase):
    def test_other_tags_are_kept_in_order(self):
        current = ["yomitan", "is", "leech"]
        result = plan_tags(current, ["wk::vocab::not-in-wk"])
        self.assertEqual(result, ["yomitan", "is", "leech", "wk::vocab::not-in-wk"])

    def test_old_wk_tags_are_replaced(self):
        current = ["leech", "wk::kelime::kilitli", "yomitan", "wk::level::03"]
        result = plan_tags(current, ["wk::vocab::known", "wk::level::03"])
        self.assertEqual(
            result, ["leech", "yomitan", "wk::level::03", "wk::vocab::known"]
        )

    def test_same_result_means_no_write(self):
        current = ["yomitan", "wk::level::03", "wk::vocab::not-in-wk"]
        self.assertIsNone(plan_tags(current, ["wk::vocab::not-in-wk", "wk::level::03"]))

    def test_empty_list_removes_only_wk(self):
        current = ["is", "wk::vocab::not-in-wk", "leech", "WK::eski", "yomitan"]
        self.assertEqual(plan_tags(current, []), ["is", "leech", "yomitan"])

    def test_nothing_to_remove(self):
        self.assertIsNone(plan_tags(["is", "leech"], []))

    def test_wk_prefix_is_case_insensitive(self):
        self.assertTrue(guard.is_wk_tag("WK::x"))
        self.assertFalse(guard.is_wk_tag("wkx"))
        self.assertFalse(guard.is_wk_tag("leech"))
        self.assertFalse(guard.is_wk_tag("is::wk::x"))

    def test_non_wk_tags_are_refused(self):
        for bad in (["leech"], ["is"], ["yomitan"], ["wk::ok", "baska"], ["wk::"]):
            with self.assertRaises(GuardError, msg=bad):
                plan_tags(["yomitan"], bad)

    def test_malformed_tags_are_refused(self):
        for bad in ("wk::a b", "wk::a::", "wk:::a", "wk::\tx", 5, None):
            with self.assertRaises(GuardError, msg=repr(bad)):
                validate_wk_tags([bad])

    def test_duplicates_collapse(self):
        self.assertEqual(validate_wk_tags(["wk::a", "WK::A", "wk::a"]), ["wk::a"])

    def test_profile_name_list_is_gone(self):
        # The profile-name allow list was replaced by the user's approval.
        self.assertFalse(hasattr(guard, "WRITE_PROFILES"))


if __name__ == "__main__":
    unittest.main()
