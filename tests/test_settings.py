import json
import os
import unittest

from addon import settings

ADDON = os.path.join(os.path.dirname(__file__), "..", "addon")


class SettingsTests(unittest.TestCase):
    def test_config_json_matches_defaults_and_has_no_token(self):
        with open(os.path.join(ADDON, "config.json"), encoding="utf-8") as f:
            raw = json.load(f)
        parsed, problems = settings.parse(raw)
        self.assertEqual(problems, [])
        self.assertEqual(parsed, settings.Settings())
        # Public defaults: nothing chosen, nothing personal (no Mining Deck/Kiku/Kaishi/is).
        self.assertFalse(parsed.configured)
        self.assertEqual((parsed.deck_name, parsed.note_type, parsed.expression_field), ("", "", ""))
        self.assertEqual(parsed.count_sources, ())
        self.assertEqual(parsed.panel_tags, ())
        self.assertFalse(parsed.auto_refresh_daily)
        text = json.dumps(raw, ensure_ascii=False)
        for personal in ("Mining", "Kiku", "Kaishi", '"is"'):
            self.assertNotIn(personal, text)
        for key in raw:
            self.assertNotIn("token", key.lower())

    def test_config_md_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ADDON, "config.md")))

    def test_token_key_is_ignored_and_reported(self):
        parsed, problems = settings.parse({"wanikani_token": "abc", "deck_name": "X"})
        self.assertEqual(parsed.deck_name, "X")
        self.assertFalse(hasattr(parsed, "wanikani_token"))
        self.assertEqual(len(problems), 1)
        self.assertNotIn("abc", problems[0])

    def test_bad_values_fall_back_to_defaults(self):
        parsed, problems = settings.parse(
            {"deck_name": 3, "note_type": 5, "auto_refresh_daily": "evet", "foo": 1,
             "count_sources": "Kaishi", "panel_tags": {"is": 1}}
        )
        self.assertEqual(parsed, settings.Settings())
        self.assertEqual(len(problems), 6)

    def test_user_settings_round_trip(self):
        raw = {"deck_name": " Mining Deck ", "note_type": "Kiku", "expression_field": "Expression",
               "auto_refresh_daily": True,
               "count_sources": [{"note_type": "Kaishi 1.5k", "field": "Word"},
                                 {"note_type": "Kaishi 1.5k", "field": "Word"}],
               "panel_tags": ["is", " is ", "work"]}
        parsed, problems = settings.parse(raw)
        self.assertEqual(problems, [])
        self.assertTrue(parsed.configured)
        self.assertEqual(parsed.deck_name, "Mining Deck")
        self.assertEqual(parsed.count_sources, (settings.CountSource("Kaishi 1.5k", "Word"),))
        self.assertEqual(parsed.panel_tags, ("is", "work"))
        self.assertEqual(settings.parse(settings.to_raw(parsed)), (parsed, []))
        hash(parsed)  # used as a cache key in main.py

    def test_bad_list_entries_skipped(self):
        parsed, problems = settings.parse({
            "count_sources": [{"note_type": "A"}, "x", {"note_type": "B", "field": "F"}],
            "panel_tags": ["", "iki kelime", 4, "ok"]})
        self.assertEqual(parsed.count_sources, (settings.CountSource("B", "F"),))
        self.assertEqual(parsed.panel_tags, ("ok",))
        self.assertEqual(len(problems), 5)

    def test_none(self):
        self.assertEqual(settings.parse(None), (settings.Settings(), []))


if __name__ == "__main__":
    unittest.main()
