"""Interface language. Every text comes from strings.py in English and
Turkish; Turkish is shown only when Anki itself is in Turkish."""

import ast
import datetime as dt
import os
import re
import string
import sys
import types
import unittest
from unittest import mock

from addon import i18n
from addon.strings import STRINGS

ADDON = os.path.join(os.path.dirname(__file__), "..", "addon")
TURKISH_LETTERS = re.compile(r"[ğüşıöçĞÜŞİÖÇ]")
# Common Turkish words without special letters, to catch what the letter check misses.
TURKISH_WORDS = re.compile(r"\b(ve|yok|deste|destesi|notlar|etiketi|etiketleri|kaydet|ekle|sil|"
                           r"Deste|Ayarlar|Durum|Kelime|Kelimeler|Yeni|Tekrar|Toplam)\b")
# Calls whose first argument is a strings.py key.
KEY_CALLS = {"tr", "tr_en", "shielded", "report", "_warn_once", "failed", "add",
             "_with_fresh_preview"}


def placeholders(text: str) -> set[str]:
    return {name for _lit, name, _spec, _conv in string.Formatter().parse(text) if name}


def addon_files():
    for folder, _dirs, files in os.walk(ADDON):
        if "__pycache__" in folder or "user_files" in folder:
            continue
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(folder, name)
                yield os.path.relpath(path, ADDON), path


def docstring_nodes(tree) -> set[int]:
    found = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


class StringTableTests(unittest.TestCase):
    def test_every_key_has_both_languages_with_same_placeholders(self):
        for key, entry in STRINGS.items():
            self.assertEqual(set(entry), {"en", "tr"}, key)
            self.assertTrue(entry["en"].strip() and entry["tr"].strip(), key)
            self.assertEqual(placeholders(entry["en"]), placeholders(entry["tr"]), key)

    def test_english_has_no_turkish_letters(self):
        for key, entry in STRINGS.items():
            self.assertIsNone(TURKISH_LETTERS.search(entry["en"]), key)

    def test_every_key_used_in_code_exists(self):
        used = set()
        for rel, path in addon_files():
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
                arg = node.args[0]
                if name in KEY_CALLS and isinstance(arg, ast.Constant) and isinstance(arg.value, str) \
                        and re.fullmatch(r"[a-z_]+\.[a-z_]+", arg.value):
                    used.add(arg.value)
                    self.assertIn(arg.value, STRINGS, f"{rel}: {arg.value}")
                if name == "tr" and isinstance(arg, ast.IfExp):  # tr("a" if x else "b", ...)
                    for side in (arg.body, arg.orelse):
                        self.assertIn(side.value, STRINGS, rel)
                        used.add(side.value)
        self.assertGreater(len(used), 150)

    def test_every_key_is_used(self):
        code = ""
        for _rel, path in addon_files():
            if not path.endswith("strings.py"):
                with open(path, encoding="utf-8") as f:
                    code += f.read()
        for key in STRINGS:
            if key.startswith("res."):  # built as f"res.{key}" in main.py
                continue
            self.assertTrue(f'"{key}"' in code or f"'{key}'" in code, f"kullanılmayan metin: {key}")


class NoTextOutsideTheTableTests(unittest.TestCase):
    def test_no_turkish_in_code_outside_strings_py(self):
        problems = []
        for rel, path in addon_files():
            if rel == "strings.py":
                continue
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            docs = docstring_nodes(tree)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                    if TURKISH_LETTERS.search(node.value) or TURKISH_WORDS.search(node.value):
                        problems.append(f"{rel}:{node.lineno}: {node.value[:60]!r}")
        self.assertEqual(problems, [])

    def test_scanner_catches_turkish(self):
        for text in ("x = 'Önce bir profil aç.'", "x = 'Deste bulunamadi'", "x = f'{n} not ve etiketi'"):
            tree = ast.parse(text)
            hits = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and (TURKISH_LETTERS.search(n.value) or TURKISH_WORDS.search(n.value))]
            self.assertTrue(hits, text)


class LanguageChoiceTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("tr")

    def follow_anki(self, lang):
        i18n.set_language(None)
        fake = types.ModuleType("anki.lang")
        fake.current_lang = lang
        return mock.patch.dict(sys.modules, {"anki.lang": fake})

    def test_follows_anki(self):
        for lang, expected in (("tr_TR", "tr"), ("tr", "tr"), ("en_US", "en"), ("de", "en"),
                               ("ja_JP", "en"), ("", "en"), (None, "en")):
            with self.follow_anki(lang):
                self.assertEqual(i18n.language(), expected, lang)

    def test_menu_texts_by_language(self):
        with self.follow_anki("tr_TR"):
            self.assertEqual(i18n.tr("menu.settings"), "Ayarlar…")
        with self.follow_anki("en_US"):
            self.assertEqual(i18n.tr("menu.settings"), "Settings…")

    def test_placeholders_filled(self):
        i18n.set_language("en")
        self.assertEqual(i18n.tr("age.minutes", n=5), "5 min ago")
        i18n.set_language("tr")
        self.assertEqual(i18n.tr("age.minutes", n=5), "5 dk önce")


class EnglishOutputTests(unittest.TestCase):
    """What an English-speaking user sees: no Turkish anywhere."""

    def setUp(self):
        i18n.set_language("en")

    def tearDown(self):
        i18n.set_language("tr")

    def assert_english(self, text):
        self.assertIsNone(TURKISH_LETTERS.search(text), text)

    def test_panel(self):
        from addon.anki_glue.today import Counts, Today
        from addon.core.panel_data import build_panel
        from addon.core.word_count import count_words
        from addon.panel_view import render_panel, render_today, render_words

        now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
        user = {"data": {"level": 7, "current_vacation_started_at": "x"}}
        summary = {"data": {"lessons": [], "reviews": [], "next_reviews_at": None}}
        today = Today(total=Counts(1, 2, 3), deck=None, tagged=(("work", Counts(0, 0, 1)),))
        words = render_words(count_words({"あ"}, {"い"}, {"う"}), "My Deck", "Core 2k")
        out = render_panel(build_panel(user, summary, now), "3 h ago", now,
                           words + render_today(today, "My Deck"), problem="token-missing")
        self.assert_english(out)
        for text in ("Level", "Reviews waiting", "Words", "Anki today", "tagged 'work'",
                     "deck not found", "Save WaniKani token", "vacation", "Core 2k"):
            self.assertIn(text, out)
        for problem in ("offline", "token-rejected", "token-error"):
            self.assert_english(render_panel(None, None, now, problem=problem))

    def test_messages_from_core(self):
        from addon import settings
        from addon.core import keychain, service
        from addon.core.scope_change import scope_change_problem

        _parsed, problems = settings.parse({"api_token": "x", "foo": 1, "deck_name": 3,
                                            "panel_tags": "is", "count_sources": [1]})
        self.assertEqual(len(problems), 5)
        for p in problems:
            self.assert_english(p)
        with self.assertRaises(keychain.InvalidToken) as ctx:
            keychain.normalize_token("x")
        self.assertIn("does not look like", str(ctx.exception))
        old = settings.Settings("Mining Deck", "Kiku", "Expression")
        msg = scope_change_problem(old, settings.Settings(), 3)
        self.assert_english(msg)
        self.assertIn("3 notes have wk:: tags", msg)
        for seconds in (None, 10, 600, 7200, 3 * 86400):
            self.assert_english(service.describe_age(seconds))

    def test_undo_labels_and_scope_reasons(self):
        for key in ("undo.tags", "undo.refresh", "undo.daily", "undo.remove",
                    "scope.ok", "scope.no_cards", "scope.other_deck"):
            self.assert_english(i18n.tr(key))
            self.assertTrue(i18n.tr(key))


if __name__ == "__main__":
    unittest.main()
