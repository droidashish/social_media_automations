import re
from dataclasses import dataclass
from itertools import combinations


STOP_WORDS = {"a", "an", "and", "are", "for", "from", "in", "into", "is", "of", "on", "or", "the", "to", "with"}


@dataclass(frozen=True)
class ClusterGroup:
    category: str
    item_ids: tuple[str, ...]
    title: str


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.casefold())
            if len(token) > 1 and token not in STOP_WORDS}


def _similarity(left: set[str], right: set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def cluster_items(items: list[dict[str, str]], threshold: float = 0.42) -> list[ClusterGroup]:
    """Group title-near-matches in the same category; no cluster for singleton items."""
    parents = list(range(len(items)))

    def root(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for left_index, right_index in combinations(range(len(items)), 2):
        left, right = items[left_index], items[right_index]
        if left.get("category") != right.get("category"):
            continue
        if _similarity(_tokens(left.get("title", "")), _tokens(right.get("title", ""))) >= threshold:
            parents[root(right_index)] = root(left_index)

    groups: dict[tuple[int, str], list[dict[str, str]]] = {}
    for index, item in enumerate(items):
        groups.setdefault((root(index), item.get("category", "uncategorized")), []).append(item)
    return [ClusterGroup(category=category, item_ids=tuple(item["id"] for item in members),
                         title=members[0].get("title", "Related story"))
            for (_, category), members in groups.items() if len(members) > 1]
