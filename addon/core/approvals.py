"""Per-profile write approval.

The user turns writing on for one collection from the Tools menu, after an
explanation; it is off everywhere until then and can be turned off again.
Approvals are kept in a small JSON file in the add-on's own `user_files`
folder: not in the collection, so they never sync to other devices.

The key is the collection file's absolute path (Unicode NFC), so an approval
belongs to exactly one profile on this computer. A missing, unreadable or
malformed file means "nothing approved" (the default is closed). Pure logic:
no Anki imports.

Since 0.7.0 (format 2) an approval is bound to the scope it was given for
(deck name, note type): the approval dialog names them. If the settings later
point at another deck or note type, the approval no longer counts and the user
is asked again. Format-1 files (no scope) count as nothing approved.
"""

from __future__ import annotations

import json
import os
import tempfile
import unicodedata

FILE_NAME = "write-approvals.json"
FORMAT_VERSION = 2


def approval_key(collection_path: str | None) -> str | None:
    """Key for a collection file, or None when the path is not usable."""
    if not collection_path or not isinstance(collection_path, str):
        return None
    if os.path.basename(collection_path) != "collection.anki2":
        return None
    return unicodedata.normalize("NFC", os.path.abspath(collection_path))


class ApprovalStore:
    def __init__(self, path: str) -> None:
        self.path = path

    def _read(self) -> dict[str, dict]:
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict) or data.get("version") != FORMAT_VERSION:
            return {}
        approved = data.get("approved")
        if not isinstance(approved, dict):
            return {}
        return {k: v for k, v in approved.items() if isinstance(k, str) and _valid_entry(v)}

    def _write(self, approved: dict[str, dict]) -> None:
        folder = os.path.dirname(self.path) or "."
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".approvals-", dir=folder)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"version": FORMAT_VERSION, "approved": approved}, f,
                          ensure_ascii=False, indent=1, sort_keys=True)
            os.replace(tmp, self.path)  # atomic: never a half-written file
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def is_approved(self, key: str | None, scope: tuple[str, str]) -> bool:
        """Approved for this collection *and* this (deck, note type)."""
        if key is None or not _valid_scope(scope):
            return False
        entry = self._read().get(key)
        return entry is not None and tuple(entry["scope"]) == tuple(scope)

    def approved_scope(self, key: str | None) -> tuple[str, str] | None:
        entry = self._read().get(key) if key is not None else None
        return tuple(entry["scope"]) if entry else None

    def approve(self, key: str, when: float, scope: tuple[str, str]) -> None:
        if key is None:
            raise ValueError("A valid collection path is needed for an approval.")
        if not _valid_scope(scope):
            raise ValueError("A deck and a note type must be chosen for an approval.")
        approved = self._read()
        approved[key] = {"at": float(when), "scope": [scope[0], scope[1]]}
        self._write(approved)

    def revoke(self, key: str | None) -> None:
        approved = self._read()
        if key in approved:
            del approved[key]
            self._write(approved)


def _valid_scope(scope) -> bool:
    return (isinstance(scope, (tuple, list)) and len(scope) == 2
            and all(isinstance(x, str) and x for x in scope))


def _valid_entry(v) -> bool:
    if not isinstance(v, dict) or not _valid_scope(v.get("scope")):
        return False
    at = v.get("at")
    return isinstance(at, (int, float)) and not isinstance(at, bool)
