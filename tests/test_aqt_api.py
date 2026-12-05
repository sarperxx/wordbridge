"""Calls on Anki's QueryOp/CollectionOp use only methods that exist in Anki 26.9.4.

aqt is not installed in the test environment, so this reads the add-on's source.
The allowed lists come from aqt/operations/__init__.pyc of Anki 26.9.4
(2026-12-04): CollectionOp has no with_progress() (it shows its own progress
window); QueryOp does.
"""

from __future__ import annotations

import ast
import os
import unittest

ADDON_DIR = os.path.join(os.path.dirname(__file__), "..", "addon")

ALLOWED = {
    "CollectionOp": {"success", "failure", "with_backend_progress", "run_in_background"},
    "QueryOp": {"failure", "without_collection", "with_progress",
                "with_backend_progress", "run_in_background"},
}


def _root_call(node: ast.AST) -> str | None:
    """Name of the Op class a method chain starts from, e.g. CollectionOp(...).a().b()."""
    while True:
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                return node.func.id
            node = node.func
        elif isinstance(node, ast.Attribute):
            node = node.value
        else:
            return None


class AqtApiTests(unittest.TestCase):
    def test_op_methods_exist(self):
        problems, found = [], 0
        for folder, _dirs, files in os.walk(ADDON_DIR):
            for name in files:
                if not name.endswith(".py"):
                    continue
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Call):
                        root = _root_call(node.value)
                        if root in ALLOWED:
                            found += 1
                            if node.attr not in ALLOWED[root]:
                                problems.append(f"{name}:{node.lineno} {root}.{node.attr}")
        self.assertGreater(found, 0)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
