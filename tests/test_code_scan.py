"""Code scan: the add-on contains no call that deletes notes/cards, writes fields,
changes note types, decks or scheduling, or touches the database directly.
Only guard.py may save a note (update_note/update_notes) or assign note.tags.

The scanner reads the source as a syntax tree, so comments and strings do not count.
"""

from __future__ import annotations

import ast
import os
import unittest

ADDON_DIR = os.path.join(os.path.dirname(__file__), "..", "addon")
GUARD_FILE = os.path.join("anki_glue", "guard.py")

# Methods the add-on must never call (deleting, editing fields/notetypes/decks,
# scheduling, raw writes). Matched by method name, whatever the object is.
FORBIDDEN_CALLS = {
    # deleting
    "remove_notes", "remove_notes_by_card", "remove_cards_and_orphaned_notes",
    "remove_cards", "remove", "rem", "remove_field", "rem_field",
    "remove_template", "rem_template", "clear_unused_tags", "clear_unused",
    # adding/moving
    "add_note", "add_notes", "set_deck", "update_card", "update_cards", "flush",
    # note types / fields
    "change", "change_notetype", "change_notetype_of_notes", "update_notetype",
    "update_notetype_legacy", "add_field", "rename_field", "reposition_field",
    "set_sort_index", "add_template", "save", "update_dict", "set_sort_field",
    "mod_schema", "modSchema",
    # tags outside the guard / bulk edits
    "add_tags", "remove_tags", "bulk_add", "bulk_remove", "bulk_update",
    "rename", "reparent", "find_and_replace", "set_user_flag_for_cards",
    # decks, config, scheduling
    "update_deck", "update_deck_dict", "update_config", "update_deck_config",
    "set_config", "set_config_bool", "remove_config", "forget_cards",
    "schedule_cards_as_new", "reschedule_cards_as_new", "set_due_date",
    "suspend_cards", "unsuspend_cards", "bury_cards", "unbury_cards",
    "set_flag", "set_user_flag",
    # whole-collection operations
    "import_anki_package", "fix_integrity", "check_database", "after_note_updates",
}
GUARD_ONLY_CALLS = {"update_note", "update_notes"}
# Attributes that no add-on code may access at all.
FORBIDDEN_ATTRS = {"db", "_backend"}
# Note/card attributes that must never be assigned.
FORBIDDEN_ASSIGN_ATTRS = {
    "fields", "mid", "did", "odid", "queue", "type", "due", "odue", "ivl",
    "factor", "reps", "lapses", "left", "flags", "guid",
}
GUARD_ONLY_ASSIGN_ATTRS = {"tags"}
MUTATING_LIST_METHODS = {"append", "extend", "insert", "remove", "pop", "clear", "sort", "reverse"}


def _targets(node: ast.AST) -> list[ast.AST]:
    if isinstance(node, ast.Assign):
        return list(node.targets)
    if isinstance(node, (ast.AugAssign, ast.AnnAssign)):
        return [node.target]
    if isinstance(node, ast.Delete):
        return list(node.targets)
    return []


def _flatten(target: ast.AST) -> list[ast.AST]:
    if isinstance(target, (ast.Tuple, ast.List)):
        out: list[ast.AST] = []
        for elt in target.elts:
            out += _flatten(elt)
        return out
    if isinstance(target, ast.Starred):
        return _flatten(target.value)
    return [target]


def _looks_like_note(expr: ast.AST) -> bool:
    text = ast.unparse(expr).lower()
    return "note" in text or "card" in text or text.endswith(".fields")


def scan_source(source: str, rel_path: str) -> list[str]:
    """Return a list of violations (empty when the file is clean)."""
    in_guard = os.path.normpath(rel_path) == os.path.normpath(GUARD_FILE)
    problems: list[str] = []
    tree = ast.parse(source, filename=rel_path)
    for node in ast.walk(tree):
        where = f"{rel_path}:{getattr(node, 'lineno', '?')}"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            name = node.func.attr
            if name in FORBIDDEN_CALLS:
                problems.append(f"{where}: yasak çağrı .{name}()")
            if name in GUARD_ONLY_CALLS and not in_guard:
                problems.append(f"{where}: .{name}() yalnızca guard.py'de olabilir")
            if name in MUTATING_LIST_METHODS and isinstance(node.func.value, ast.Attribute):
                if node.func.value.attr in FORBIDDEN_ASSIGN_ATTRS | GUARD_ONLY_ASSIGN_ATTRS:
                    problems.append(f"{where}: .{node.func.value.attr}.{name}() yasak")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"setattr", "exec", "eval", "__import__"}:
                problems.append(f"{where}: {node.func.id}() kullanılmaz")
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            problems.append(f"{where}: .{node.attr} erişimi yasak (doğrudan veritabanı)")
        for target in _targets(node):
            for t in _flatten(target):
                if isinstance(t, ast.Attribute):
                    if t.attr in FORBIDDEN_ASSIGN_ATTRS:
                        problems.append(f"{where}: .{t.attr} değiştirilemez")
                    if t.attr in GUARD_ONLY_ASSIGN_ATTRS and not in_guard:
                        problems.append(f"{where}: .{t.attr} yalnızca guard.py'de değiştirilebilir")
                if isinstance(t, ast.Subscript) and _looks_like_note(t.value):
                    problems.append(f"{where}: not/kart alanına yazma ({ast.unparse(t)})")
    return problems


def addon_sources() -> list[tuple[str, str]]:
    out = []
    for root, dirs, files in os.walk(ADDON_DIR):
        dirs[:] = [d for d in dirs if d not in {"__pycache__", "user_files"}]
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(root, name)
                with open(path, encoding="utf-8") as f:
                    out.append((os.path.relpath(path, ADDON_DIR), f.read()))
    return out


class CodeScanTests(unittest.TestCase):
    def test_addon_has_no_forbidden_calls(self):
        sources = addon_sources()
        self.assertIn(GUARD_FILE, [p for p, _ in sources])
        problems = []
        for rel, src in sources:
            problems += scan_source(src, rel)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_only_guard_saves_notes(self):
        savers = [
            rel
            for rel, src in addon_sources()
            if any(
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr in GUARD_ONLY_CALLS
                for n in ast.walk(ast.parse(src))
            )
        ]
        self.assertEqual(savers, [GUARD_FILE])

    def test_write_lock_is_only_defined_in_guard(self):
        """The lock's state and functions are assigned only in guard.py."""
        lock_names = {"_approvals", "writes_allowed", "profile_of", "collection_key", "configure_approvals"}
        for rel, src in addon_sources():
            for node in ast.walk(ast.parse(src)):
                for t in _targets(node):
                    for x in _flatten(t):
                        name = x.attr if isinstance(x, ast.Attribute) else getattr(x, "id", None)
                        if name in lock_names:
                            self.assertEqual(rel, GUARD_FILE, f"{rel} yazma kilidini değiştiriyor")
                            self.assertIsInstance(x, ast.Name)

    def test_only_the_approval_dialog_grants_or_revokes(self):
        """approve()/revoke() are called only in main.on_toggle_writes, the approval
        store is created only in main.py, and only main.setup configures the guard."""
        main = "main.py"
        seen = {"approve": [], "revoke": [], "configure_approvals": [], "ApprovalStore": []}
        for rel, src in addon_sources():
            tree = ast.parse(src)
            for func in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.Module))]:
                body_nodes = ast.walk(func) if isinstance(func, ast.FunctionDef) else (
                    n for stmt in func.body if not isinstance(stmt, (ast.FunctionDef, ast.ClassDef))
                    for n in ast.walk(stmt))
                owner = func.name if isinstance(func, ast.FunctionDef) else "<module>"
                for n in body_nodes:
                    if not isinstance(n, ast.Call):
                        continue
                    name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", None)
                    if name in seen:
                        seen[name].append((rel, owner))
        self.assertEqual(set(seen["approve"]), {(main, "on_toggle_writes")})
        self.assertEqual(set(seen["revoke"]), {(main, "on_toggle_writes")})
        self.assertEqual(set(seen["configure_approvals"]), {(main, "setup")})
        self.assertEqual(set(seen["ApprovalStore"]), {(main, "<module>")})

    def test_network_and_keychain_access_are_confined(self):
        """Only the WaniKani client talks to the network, only keychain.py runs a program
        or uses ctypes,
        and the client only ever sends GET requests."""
        network = {"urllib", "urllib.request", "http", "http.client", "socket", "requests", "ssl"}
        allowed = {
            "network": os.path.join("core", "wanikani_client.py"),
            "subprocess": os.path.join("core", "keychain.py"),
        }
        for rel, src in addon_sources():
            tree = ast.parse(src)
            for node in ast.walk(tree):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    mods = [node.module]
                for m in mods:
                    if m in network or m.split(".")[0] in {"urllib", "http", "socket", "requests"}:
                        self.assertEqual(rel, allowed["network"], f"{rel} ağ modülü kullanıyor: {m}")
                    if m.split(".")[0] in {"subprocess", "os.system"}:
                        self.assertEqual(rel, allowed["subprocess"], f"{rel} program çalıştırıyor")
                    if m.split(".")[0] == "ctypes":
                        # Only the Windows Credential Manager code calls native functions.
                        self.assertEqual(rel, allowed["subprocess"], f"{rel} ctypes kullanıyor")
                if isinstance(node, ast.keyword) and node.arg == "method":
                    self.assertEqual(ast.literal_eval(node.value), "GET", f"{rel}: yalnızca GET")
                if isinstance(node, ast.Attribute) and node.attr in {"system", "popen", "Popen"}:
                    self.fail(f"{rel}: .{node.attr} kullanılmaz")

    # The scanner itself must catch bad code, otherwise a green test means nothing.
    def test_scanner_catches_bad_code(self):
        bad = {
            "col.remove_notes([1])": "remove_notes",
            "mw.col.remove_cards_and_orphaned_notes([1])": "remove_cards_and_orphaned_notes",
            "note['Expression'] = 'x'": "alanına yazma",
            "note.fields[0] = 'x'": "alanına yazma",
            "n.fields = ['x']": ".fields",
            "note.tags = ['leech']": "yalnızca guard.py",
            "note.tags.append('x')": ".tags.append",
            "col.update_note(note)": "yalnızca guard.py",
            "col.models.change(m, [1], m2, None, None)": ".change",
            "col.set_deck([1], 2)": "set_deck",
            "col.db.execute('update notes set flds=1')": ".db",
            "col.tags.bulk_add([1], 'x')": "bulk_add",
            "card.did = 5": ".did",
            "col.sched.forget_cards([1])": "forget_cards",
            "setattr(note, 'tags', [])": "setattr",
        }
        for code, expected in bad.items():
            problems = scan_source(code, "ornek.py")
            self.assertTrue(problems, f"yakalanmadı: {code}")
            self.assertTrue(any(expected in p for p in problems), f"{code}: {problems}")

    def test_scanner_allows_guard_writes_only_in_guard(self):
        code = "note.tags = new_tags\ncol.update_notes(to_save)"
        self.assertEqual(scan_source(code, GUARD_FILE), [])
        self.assertEqual(len(scan_source(code, "main.py")), 2)

    def test_scanner_ignores_strings_and_comments(self):
        self.assertEqual(scan_source("# col.remove_notes()\nx = 'col.db.execute'", "a.py"), [])


if __name__ == "__main__":
    unittest.main()
