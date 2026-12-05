"""Total word count for the panel. Pure logic.

Total = (WaniKani words whose lesson is done) ∪ (Anki words studied at least
once). The Anki side has the main source (configured deck + note type) and
optional extra counting sources (setting `count_sources`). A word in several places is counted once. Words are compared by
their exact characters (the Anki side is normalized like in classify, nothing
else): no readings, no guessing. Known limit: わかる in Anki and 分かる in
WaniKani count as two words.

Only entries with at least one kana or kanji count as words; this leaves out
e.g. a deck's English "Welcome to ..." note.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .classify import WkIndex, is_kanji


def is_japanese_word(word: str) -> bool:
    return any(0x3040 <= ord(ch) <= 0x30FF or is_kanji(ch) for ch in word)


def wk_started_words(index: WkIndex) -> set[str]:
    """vocabulary + kana_vocabulary (hidden ones are already left out of the
    index) whose lesson is done: the assignment has `started_at`. Subjects
    above the subscription's levels are not used (classify.py)."""
    words: set[str] = set()
    for characters, subjects in index.vocab.items():
        for subject in subjects:
            if not index.accessible(subject):
                continue
            assignment = index.assignments.get(subject["id"])
            if assignment and assignment.get("started_at"):
                words.add(characters)
                break
    return words


@dataclass(frozen=True)
class WordCount:
    wk: frozenset[str]
    main: frozenset[str]
    extra: frozenset[str]

    @property
    def anki(self) -> frozenset[str]:
        return self.main | self.extra

    @property
    def both(self) -> frozenset[str]:
        return self.wk & self.anki

    @property
    def only_wk(self) -> frozenset[str]:
        return self.wk - self.anki

    @property
    def only_anki(self) -> frozenset[str]:
        return self.anki - self.wk

    @property
    def main_and_extra(self) -> frozenset[str]:
        return self.main & self.extra

    @property
    def total(self) -> int:
        return len(self.wk | self.anki)


def count_words(
    wk_words: Iterable[str], main_words: Iterable[str], extra_words: Iterable[str] = ()
) -> WordCount:
    keep = lambda words: frozenset(w for w in words if is_japanese_word(w))  # noqa: E731
    return WordCount(keep(wk_words), keep(main_words), keep(extra_words))
