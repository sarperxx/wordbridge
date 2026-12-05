"""Anki's cards for today, for the home-screen panel. Read only.

- Total and the configured deck: Anki's own deck-list numbers
  (`sched.deck_due_tree()`), daily limits included. The root of the tree is
  the sum of the top-level decks.
- Cards with each tag of the setting `panel_tags` (empty by default): Anki has
  no per-tag "today" numbers (daily limits belong to decks), so they are
  counted with Anki's own searches, without daily limits. The same searches
  give the same numbers in the Browse window, e.g. for tag `work`:
      new       tag:work is:new -is:suspended -is:buried
      learning  tag:work is:due is:learn
      review    tag:work is:due is:review -is:learn
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from anki.collection import Collection

    from ..settings import Settings

TAG_SEARCHES = {
    "new": "{tag} is:new -is:suspended -is:buried",
    "learn": "{tag} is:due is:learn",
    "review": "{tag} is:due is:review -is:learn",
}


@dataclass(frozen=True)
class Counts:
    new: int
    learn: int
    review: int


@dataclass(frozen=True)
class Today:
    total: Counts
    deck: Counts | None      # None: the configured deck does not exist (or none is set)
    tagged: tuple[tuple[str, Counts], ...] = ()


def _find_node(node, deck_id: int):
    if node.deck_id == deck_id:
        return node
    for child in node.children:
        found = _find_node(child, deck_id)
        if found is not None:
            return found
    return None


def _counts(node) -> Counts:
    return Counts(node.new_count, node.learn_count, node.review_count)


def tag_search(col: "Collection", kind: str, tag: str) -> str:
    """Anki search text for one row. The tag goes through Anki's own escaping
    (build_search_string), so `_`, `*` and quotes in it are taken literally."""
    from anki.collection import SearchNode

    return TAG_SEARCHES[kind].format(tag=col.build_search_string(SearchNode(tag=tag)))


def today_counts(col: "Collection", settings: "Settings") -> Today:
    tree = col.sched.deck_due_tree()
    deck_id = col.decks.id_for_name(settings.deck_name) if settings.deck_name else None
    node = _find_node(tree, deck_id) if deck_id is not None else None
    tagged = tuple(
        (tag, Counts(*(len(col.find_cards(tag_search(col, k, tag))) for k in ("new", "learn", "review"))))
        for tag in settings.panel_tags
    )
    return Today(total=_counts(tree), deck=_counts(node) if node is not None else None, tagged=tagged)
