"""Word -> kanji -> WaniKani status -> wk:: tags. Pure logic, no Anki, no network.

SRS stages (verified 2026-12-04 against the WaniKani API `spaced_repetition_systems`
endpoint and docs.api.wanikani.com / knowledge.wanikani.com):
    0      unlocking stage: lesson available, not done yet
    1-4    Apprentice
    5-6    Guru (5 = passing stage)
    7      Master
    8      Enlightened
    9      Burned (burning stage)
Both WaniKani SRS systems (normal and accelerated) use these positions.
A subject without an assignment (or with `unlocked_at` empty) is locked.

Status labels (user decisions 2026-12-04), checked in this order:
    not in WaniKani (or hidden)     -> not-in-wk       (checked first, in classify())
    more than one vocabulary match  -> ambiguous       (vocabulary only)
    above the subscription's
      max_level_granted             -> above-subscription (its progress and
                                       level are not used, see below)
    locked                          -> locked
    stage 9 (Burned)                -> burned          (counts as known for the kanji tags)
    passed_at set (reached Guru at
      least once, even if it has
      dropped back since), or 5-8   -> known
    stage 0                         -> lesson-pending
    stages 1-4, never passed        -> learning

Subscription rule (docs.api.wanikani.com "Respecting Subscription
Restrictions": "The user shouldn't be able to access subjects above those
levels"): a subject above `max_level_granted` (3 on a free account) is never
used. A word gets `wk::vocab::above-subscription` and no level tag; a kanji
counts as not known (`wk::kanji::some-unknown`), even if an old paid period
left progress on it. Only the fact that a subject exists is used.

All tag names the add-on writes are defined in the "Tags" block below and
nowhere else.
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass, field

PASSING_STAGE = 5
BURNING_STAGE = 9

# Status labels (also the last part of the wk::vocab:: tag).
NOT_IN_WK = "not-in-wk"
AMBIGUOUS = "ambiguous"
LOCKED = "locked"
LESSON = "lesson-pending"
LEARNING = "learning"
KNOWN = "known"
BURNED = "burned"
ABOVE_SUBSCRIPTION = "above-subscription"

# --- Tags: the only place where tag names are defined -----------------------
VOCAB_TAG = "wk::vocab::{status}"
LEVEL_TAG = "wk::level::{level:02d}"          # 04, 15: sorts correctly in Anki
KANJI_ALL_KNOWN = "wk::kanji::all-known"
KANJI_SOME_UNKNOWN = "wk::kanji::some-unknown"
KANJI_SOME_NOT_IN_WK = "wk::kanji::some-not-in-wk"
KANJI_NONE = "wk::kanji::none"

VOCAB_TYPES = ("vocabulary", "kana_vocabulary")

_TAG_RE = re.compile(r"<[^>]*>")


def normalize_expression(text: str) -> str:
    """Remove HTML, whitespace and invisible format characters. Nothing else changes."""
    text = html.unescape(_TAG_RE.sub("", text or ""))
    return "".join(
        ch for ch in text
        if not ch.isspace() and unicodedata.category(ch) != "Cf"
    )


def is_kanji(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x4E00 <= cp <= 0x9FFF      # CJK Unified Ideographs
        or 0x3400 <= cp <= 0x4DBF   # Extension A
        or 0xF900 <= cp <= 0xFAFF   # Compatibility Ideographs
        or 0x20000 <= cp <= 0x3FFFF  # Extensions B and later
    )
    # 々 (U+3005), 〆 (U+3006), 〇 (U+3007) and ヶ are outside these ranges.


def extract_kanji(word: str) -> list[str]:
    seen: list[str] = []
    for ch in word:
        if is_kanji(ch) and ch not in seen:
            seen.append(ch)
    return seen


def status_for(assignment: dict | None) -> str:
    if not assignment or not assignment.get("unlocked_at"):
        return LOCKED
    stage = assignment.get("srs_stage")
    if stage is not None and stage >= BURNING_STAGE:
        return BURNED
    if assignment.get("passed_at") or (stage is not None and stage >= PASSING_STAGE):
        return KNOWN
    if stage is None or stage <= 0:
        return LESSON
    return LEARNING


@dataclass(frozen=True)
class WkIndex:
    """Lookup tables built from the cache (hidden subjects already removed)."""

    vocab: dict[str, list[dict]]       # characters -> [{"id", "object", "level"}]
    kanji: dict[str, dict]             # character -> {"id", "level"}
    assignments: dict[int, dict]       # subject_id -> {"srs_stage", "unlocked_at", ...}
    # The subscription's max_level_granted. Cache.load_index() always sets it
    # (or refuses to build an index); None (no limit) is only for tests.
    max_level: int | None = None

    def accessible(self, subject: dict) -> bool:
        if self.max_level is None:
            return True
        level = subject.get("level")
        return isinstance(level, int) and level <= self.max_level


@dataclass(frozen=True)
class KanjiInfo:
    character: str
    status: str            # one of the labels, or NOT_IN_WK
    level: int | None


@dataclass(frozen=True)
class Classification:
    word: str
    empty: bool
    vocab_status: str | None
    vocab_level: int | None
    kanji: tuple[KanjiInfo, ...] = field(default_factory=tuple)
    tags: tuple[str, ...] = field(default_factory=tuple)


def classify(raw_expression: str, index: WkIndex) -> Classification:
    word = normalize_expression(raw_expression)
    if not word:
        return Classification(word, True, None, None)

    tags: list[str] = []
    matches = index.vocab.get(word, [])
    vocab_status: str
    vocab_level: int | None = None
    if not matches:
        vocab_status = NOT_IN_WK
    elif len(matches) > 1:
        vocab_status = AMBIGUOUS  # never pick one by guessing
    else:
        subject = matches[0]
        if index.accessible(subject):
            vocab_status = status_for(index.assignments.get(subject["id"]))
            vocab_level = subject.get("level")
        else:
            vocab_status = ABOVE_SUBSCRIPTION
    tags.append(VOCAB_TAG.format(status=vocab_status))
    if vocab_level is not None:
        tags.append(LEVEL_TAG.format(level=vocab_level))

    infos: list[KanjiInfo] = []
    for ch in extract_kanji(word):
        subject = index.kanji.get(ch)
        if subject is None:
            infos.append(KanjiInfo(ch, NOT_IN_WK, None))
        elif not index.accessible(subject):
            infos.append(KanjiInfo(ch, ABOVE_SUBSCRIPTION, None))
        else:
            infos.append(KanjiInfo(
                ch, status_for(index.assignments.get(subject["id"])), subject.get("level")
            ))

    if not infos:
        tags.append(KANJI_NONE)
    else:
        missing = any(k.status == NOT_IN_WK for k in infos)
        not_known = any(k.status not in (NOT_IN_WK, KNOWN, BURNED) for k in infos)
        if missing:
            tags.append(KANJI_SOME_NOT_IN_WK)
        if not_known:
            tags.append(KANJI_SOME_UNKNOWN)
        if not missing and not not_known:
            tags.append(KANJI_ALL_KNOWN)

    return Classification(word, False, vocab_status, vocab_level, tuple(infos), tuple(sorted(tags)))
