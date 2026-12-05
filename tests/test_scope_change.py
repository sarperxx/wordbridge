"""The deck / note type cannot move away while the old scope has wk:: tags."""

import ast
import os
import unittest
from dataclasses import replace

from addon.core.scope_change import scope_change_problem, scope_changed
from addon.settings import CountSource, Settings

OLD = Settings(deck_name="Mining Deck", note_type="Kiku", expression_field="Expression")
ADDON = os.path.join(os.path.dirname(__file__), "..", "addon")


class ScopeChangeTests(unittest.TestCase):
    def test_moving_deck_or_note_type_with_tags_is_refused(self):
        for new in (replace(OLD, deck_name="Başka"), replace(OLD, note_type="Lapis"), Settings()):
            problem = scope_change_problem(OLD, new, 3)
            self.assertIsNotNone(problem, new)
            self.assertIn("3 notta", problem)
            self.assertIn("kaldır", problem)

    def test_without_tags_moving_is_fine(self):
        self.assertIsNone(scope_change_problem(OLD, replace(OLD, deck_name="Başka"), 0))

    def test_other_settings_always_fine(self):
        new = replace(OLD, expression_field="Word", auto_refresh_daily=True, panel_tags=("is",),
                      count_sources=(CountSource("Kaishi 1.5k", "Word"),))
        self.assertFalse(scope_changed(OLD, new))
        self.assertIsNone(scope_change_problem(OLD, new, 500))

    def test_first_setup_is_fine(self):
        self.assertIsNone(scope_change_problem(Settings(), OLD, 0))
        self.assertIsNone(scope_change_problem(Settings(), OLD, 7))  # nothing could be in an empty scope


class NoPersonalDefaultsTests(unittest.TestCase):
    """Public release: the user's own deck, note types and tags are settings, not code."""

    PERSONAL = ("Mining Deck", "Kiku", "Kaishi", "Migaku")

    def test_no_personal_names_in_code_strings(self):
        for folder, _dirs, files in os.walk(ADDON):
            if "__pycache__" in folder or "user_files" in folder:
                continue
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        for word in self.PERSONAL:
                            self.assertNotIn(word, node.value, f"{name}: {node.value[:60]!r}")
                        self.assertNotEqual(node.value, "is", f"{name}: sabit 'is' etiketi")

    def test_shipped_files_have_no_personal_names(self):
        for name in ("config.json", "config.md", "manifest.json"):
            with open(os.path.join(ADDON, name), encoding="utf-8") as f:
                text = f.read()
            for word in self.PERSONAL:
                self.assertNotIn(word, text, name)


if __name__ == "__main__":
    unittest.main()
