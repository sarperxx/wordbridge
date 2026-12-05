"""Local SQLite cache of WaniKani data (subjects, assignments, user, summary).

Each call opens its own short-lived connection, so the cache can be used from
a background thread and the main thread. Subjects are stored trimmed to the
fields the add-on needs (no audio URLs, context sentences, etc.).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterable, Iterator

SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY,
    object TEXT NOT NULL,
    level INTEGER,
    characters TEXT,
    slug TEXT,
    hidden_at TEXT,
    data_updated_at TEXT,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS subjects_characters ON subjects(characters);
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY,
    subject_id INTEGER NOT NULL,
    subject_type TEXT,
    srs_stage INTEGER,
    unlocked_at TEXT,
    started_at TEXT,
    passed_at TEXT,
    burned_at TEXT,
    hidden INTEGER,
    data_updated_at TEXT
);
CREATE INDEX IF NOT EXISTS assignments_subject ON assignments(subject_id);
CREATE TABLE IF NOT EXISTS documents (
    name TEXT PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_state (
    name TEXT PRIMARY KEY,
    last_attempt REAL,
    last_success REAL,
    updated_after TEXT
);
CREATE TABLE IF NOT EXISTS pending (
    profile TEXT NOT NULL,
    note_id INTEGER NOT NULL,
    queued_at REAL NOT NULL,
    PRIMARY KEY (profile, note_id)
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

SUBJECT_FIELDS = ("characters", "slug", "level", "hidden_at", "component_subject_ids")


def trim_subject_data(data: dict) -> dict:
    out = {k: data.get(k) for k in SUBJECT_FIELDS}
    out["readings"] = [
        {k: r.get(k) for k in ("reading", "primary", "accepted_answer", "type")}
        for r in data.get("readings") or []
    ]
    out["meanings"] = [
        {k: m.get(k) for k in ("meaning", "primary", "accepted_answer")}
        for m in data.get("meanings") or []
    ]
    return out


class SubscriptionUnknown(Exception):
    """The cached user data does not say which levels the subscription grants."""


@dataclass(frozen=True)
class SyncState:
    name: str
    last_attempt: float | None
    last_success: float | None
    updated_after: str | None


class Cache:
    def __init__(self, path: str) -> None:
        self.path = path
        with self._connect() as db:
            db.executescript(_SCHEMA)
            db.execute(
                "INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            with db:  # commit on success, rollback on error
                yield db
        finally:
            db.close()

    # --- writes (only WaniKani data, never the Anki collection) ------------
    def upsert_subjects(self, items: Iterable[dict]) -> int:
        rows = []
        for item in items:
            data = item.get("data") or {}
            rows.append((
                item["id"], item.get("object"), data.get("level"), data.get("characters"),
                data.get("slug"), data.get("hidden_at"), item.get("data_updated_at"),
                json.dumps(trim_subject_data(data), ensure_ascii=False),
            ))
        with self._connect() as db:
            db.executemany(
                "INSERT OR REPLACE INTO subjects VALUES (?,?,?,?,?,?,?,?)", rows
            )
        return len(rows)

    def upsert_assignments(self, items: Iterable[dict]) -> int:
        rows = []
        for item in items:
            d = item.get("data") or {}
            rows.append((
                item["id"], d.get("subject_id"), d.get("subject_type"), d.get("srs_stage"),
                d.get("unlocked_at"), d.get("started_at"), d.get("passed_at"),
                d.get("burned_at"), 1 if d.get("hidden") else 0, item.get("data_updated_at"),
            ))
        with self._connect() as db:
            db.executemany(
                "INSERT OR REPLACE INTO assignments VALUES (?,?,?,?,?,?,?,?,?,?)", rows
            )
        return len(rows)

    def put_document(self, name: str, document: dict) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO documents(name, data) VALUES (?, ?)",
                (name, json.dumps(document, ensure_ascii=False)),
            )

    def mark_attempt(self, name: str, when: float) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO sync_state(name, last_attempt) VALUES (?, ?) "
                "ON CONFLICT(name) DO UPDATE SET last_attempt = excluded.last_attempt",
                (name, when),
            )

    def mark_success(self, name: str, when: float, updated_after: str | None) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO sync_state(name, last_attempt, last_success, updated_after) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(name) DO UPDATE SET "
                "last_success = excluded.last_success, "
                "updated_after = COALESCE(excluded.updated_after, sync_state.updated_after)",
                (name, when, when, updated_after),
            )

    def set_last_auto_refresh(self, profile: str, day: str) -> None:
        """Remember the day (YYYY-MM-DD, local) the daily refresh last finished."""
        self.put_document(f"auto_refresh::{profile}", {"day": day})

    # --- reads -------------------------------------------------------------
    def sync_state(self, name: str) -> SyncState:
        with self._connect() as db:
            row = db.execute(
                "SELECT last_attempt, last_success, updated_after FROM sync_state WHERE name = ?",
                (name,),
            ).fetchone()
        return SyncState(name, *(row or (None, None, None)))

    def document(self, name: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT data FROM documents WHERE name = ?", (name,)).fetchone()
        return json.loads(row[0]) if row else None

    def last_auto_refresh(self, profile: str) -> str | None:
        doc = self.document(f"auto_refresh::{profile}")
        return doc.get("day") if doc else None

    def counts(self) -> dict[str, int]:
        with self._connect() as db:
            out = {
                obj: n
                for obj, n in db.execute("SELECT object, COUNT(*) FROM subjects GROUP BY object")
            }
            out["assignments"] = db.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]
        return out

    def subjects_by_characters(self, characters: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, object, data FROM subjects WHERE characters = ?", (characters,)
            ).fetchall()
        return [{"id": i, "object": o, "data": json.loads(d)} for i, o, d in rows]

    def assignment_for_subject(self, subject_id: int) -> dict[str, Any] | None:
        with self._connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM assignments WHERE subject_id = ?", (subject_id,)
            ).fetchone()
        return dict(row) if row else None

    def max_level_granted(self) -> int | None:
        """The subscription's max_level_granted from the cached /v2/user, or None."""
        user = self.document("user") or {}
        value = ((user.get("data") or {}).get("subscription") or {}).get("max_level_granted")
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None

    def load_index(self):
        """Lookup tables for classification; hidden subjects are left out.

        Raises SubscriptionUnknown when the cached user data has no
        max_level_granted: tags are never computed without knowing it."""
        from .classify import VOCAB_TYPES, WkIndex

        max_level = self.max_level_granted()
        if max_level is None:
            from ..i18n import tr

            raise SubscriptionUnknown(tr("wk.no_subscription"))

        vocab: dict[str, list[dict]] = {}
        kanji: dict[str, dict] = {}
        with self._connect() as db:
            for sid, obj, level, chars in db.execute(
                "SELECT id, object, level, characters FROM subjects "
                "WHERE hidden_at IS NULL AND characters IS NOT NULL"
            ):
                if obj in VOCAB_TYPES:
                    vocab.setdefault(chars, []).append({"id": sid, "object": obj, "level": level})
                elif obj == "kanji":
                    kanji[chars] = {"id": sid, "level": level}
            assignments = {
                subject_id: {"srs_stage": stage, "unlocked_at": unlocked,
                             "started_at": started, "passed_at": passed}
                for subject_id, stage, unlocked, started, passed in db.execute(
                    "SELECT subject_id, srs_stage, unlocked_at, started_at, passed_at "
                    "FROM assignments"
                )
            }
        return WkIndex(vocab=vocab, kanji=kanji, assignments=assignments, max_level=max_level)

    # --- queue of notes waiting to be tagged (per Anki profile) -------------
    def add_pending(self, profile: str, note_ids: Iterable[int], when: float) -> None:
        with self._connect() as db:
            db.executemany(
                "INSERT OR IGNORE INTO pending(profile, note_id, queued_at) VALUES (?, ?, ?)",
                [(profile, int(n), when) for n in note_ids],
            )

    def pending(self, profile: str) -> list[int]:
        with self._connect() as db:
            return [
                r[0]
                for r in db.execute(
                    "SELECT note_id FROM pending WHERE profile = ? ORDER BY queued_at, note_id",
                    (profile,),
                )
            ]

    def remove_pending(self, profile: str, note_ids: Iterable[int]) -> None:
        with self._connect() as db:
            db.executemany(
                "DELETE FROM pending WHERE profile = ? AND note_id = ?",
                [(profile, int(n)) for n in note_ids],
            )
