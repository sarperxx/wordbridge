"""AnkiWeb installs the add-on in a numbered folder (e.g. addons21/1234567890),
and the public name is Word Bridge everywhere the user can see."""

import ast
import importlib
import json
import os
import shutil
import sys
import tempfile
import unittest

ADDON = os.path.join(os.path.dirname(__file__), "..", "addon")
NEEDS_AQT = {"main", "settings_dialog"}  # import aqt at the top; loaded only inside Anki


def addon_modules():
    for folder, _dirs, files in os.walk(ADDON):
        if "__pycache__" in folder or "user_files" in folder:
            continue
        for name in files:
            if name.endswith(".py"):
                rel = os.path.relpath(os.path.join(folder, name), ADDON)
                yield rel, rel[:-3].replace(os.sep, ".").removesuffix(".__init__").removesuffix("__init__")


class NumberedFolderTests(unittest.TestCase):
    def test_imports_from_a_numbered_folder(self):
        tmp = tempfile.mkdtemp(prefix="kk-ankiweb-")
        package = "1234567890"
        shutil.copytree(ADDON, os.path.join(tmp, package),
                        ignore=shutil.ignore_patterns("__pycache__", "user_files", "meta.json"))
        sys.path.insert(0, tmp)
        try:
            root = importlib.import_module(package)  # __init__: no aqt here, wires nothing
            self.assertIsNone(root.mw)
            loaded = 0
            for _rel, dotted in addon_modules():
                if not dotted or dotted.split(".")[-1] in NEEDS_AQT:
                    continue
                mod = importlib.import_module(f"{package}.{dotted}")
                self.assertTrue(mod.__name__.startswith(package))
                loaded += 1
            self.assertGreater(loaded, 10)
            from importlib import import_module
            svc = import_module(f"{package}.core.service")
            self.assertTrue(svc.cache_path(os.path.join(tmp, "uf")).startswith(tmp))
        finally:
            sys.path.remove(tmp)
            for name in [m for m in sys.modules if m == package or m.startswith(package + ".")]:
                del sys.modules[name]
            shutil.rmtree(tmp, ignore_errors=True)

    def test_no_absolute_imports_of_the_package(self):
        for rel, _dotted in addon_modules():
            with open(os.path.join(ADDON, rel), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    self.assertNotIn(node.module.split(".")[0], {"word_bridge", "kelime_koprusu", "addon"},
                                     rel)
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotIn("addons21", node.value, rel)


class PublicNameTests(unittest.TestCase):
    def test_manifest(self):
        with open(os.path.join(ADDON, "manifest.json"), encoding="utf-8") as f:
            m = json.load(f)
        from addon.version import VERSION
        self.assertEqual(m["package"], "word_bridge")
        self.assertEqual(m["name"], "Word Bridge")
        self.assertEqual(m["human_version"], VERSION)
        self.assertNotIn("WaniKani", m["name"])  # WaniKani rule: not in the product name

    def test_old_name_not_visible_anywhere(self):
        for rel, _dotted in addon_modules():
            with open(os.path.join(ADDON, rel), encoding="utf-8") as f:
                text = f.read()
            self.assertNotIn("Kelime Köprüsü", text, rel)

    def test_menu_title(self):
        with open(os.path.join(ADDON, "main.py"), encoding="utf-8") as f:
            self.assertIn('MENU_TITLE = "Word Bridge"', f.read())

    def test_developer_menu_item_removed(self):
        with open(os.path.join(ADDON, "main.py"), encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("Hata kalkanını dene", text)
        self.assertNotIn("on_test_shield", text)


if __name__ == "__main__":
    unittest.main()
