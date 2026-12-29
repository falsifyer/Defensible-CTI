"""A dossier's source registry: who said it, and who is repeating whom.

The grade ceiling needs to know how many **independent** voices contributed diagnostic
evidence. Counting the `source` string was a proxy: two reports from one vendor with
different titles, or one vendor quoting another, counted as two. This module models the
sources themselves, so independence is structural and not typographic.

`derived_from` is the same relation the external-truth filter already uses, and it is
followed to the end of the chain: two sources that lead back to one origin are one voice,
whether or not the dossier cites that origin.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from typing import Any, TypeVar

Node = TypeVar("Node", bound=Hashable)


@dataclass(frozen=True)
class SourceRef:
    """One source in a dossier's registry."""

    id: str
    publisher: str = ""
    url: str = ""
    derived_from: tuple[str, ...] = ()
    reliability: str = ""  # Admiralty reliability band, A-F

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourceRef:
        return cls(
            id=str(data["id"]),
            publisher=str(data.get("publisher", "")),
            url=str(data.get("url", "")),
            derived_from=tuple(str(item) for item in data.get("derived_from", [])),
            reliability=str(data.get("reliability", "")).upper(),
        )


def registry(source_items: list[Any] | None) -> dict[str, SourceRef]:
    """Build ``{id: Source}`` from the dossier's ``sources`` list."""
    found: dict[str, SourceRef] = {}
    for item in source_items or []:
        if isinstance(item, SourceRef):
            found[item.id] = item
        elif isinstance(item, dict) and item.get("id"):
            found[str(item["id"])] = SourceRef.from_dict(item)
    return found


def derivation_chain(start: Iterable[Node], parents: Mapping[Node, Iterable[Node]]) -> set[Node]:
    """Everything reachable from ``start`` through ``parents``, ``start`` included.

    Each node is visited once, so sources that point at each other do not loop.
    """
    found: set[Node] = set()
    pending = list(start)
    while pending:
        node = pending.pop()
        if node not in found:
            found.add(node)
            pending.extend(parents.get(node, ()))
    return found


def distinct_voices(voices: Sequence[str], origins: Sequence[set[str]]) -> list[int]:
    """Positions of the sources that share neither a voice nor an origin with one another.

    ``voices[i]`` is who speaks in source ``i``; ``origins[i]`` is every voice it derives
    from, directly or not. An original is kept before its copies, and a source that overlaps
    few others before one that overlaps many: a roundup of two independent reports does not
    merge them. That order also makes the count reach two whenever two of the originals are
    disjoint, however the dossier lists them.
    """
    positions = range(len(voices))
    lineages = [{voices[i]} | origins[i] for i in positions]
    # Two sources that derive from each other are peers: neither is the other's copy.
    copies = [
        any(
            voices[j] != voices[i] and voices[j] in origins[i] and voices[i] not in origins[j]
            for j in positions
        )
        for i in positions
    ]
    overlaps = [
        sum(copies[i] == copies[j] and not lineages[i].isdisjoint(lineages[j]) for j in positions)
        for i in positions
    ]
    heard: set[str] = set()
    kept: list[int] = []
    for i in sorted(positions, key=lambda i: (copies[i], overlaps[i], i)):
        if heard.isdisjoint(lineages[i]):
            heard |= lineages[i]
            kept.append(i)
    return sorted(kept)


def _lineage(ids: Sequence[str], sources: Mapping[str, SourceRef]) -> tuple[list[str], list[set[str]]]:
    """The voice of each id and every voice it derives from, through uncited sources."""
    parents = {source.id: source.derived_from for source in sources.values()}

    def voice(source_id: str) -> str:
        source = sources.get(source_id)
        publisher = source.publisher.strip().lower() if source else ""
        # An id is opaque: one that happens to equal a publisher name is not that publisher.
        return f"publisher:{publisher}" if publisher else f"id:{source_id}"

    origins = [
        {voice(origin) for origin in derivation_chain(parents.get(source_id, ()), parents)}
        for source_id in ids
    ]
    return [voice(source_id) for source_id in ids], origins


def independent_ids(ids: list[str], sources: dict[str, SourceRef]) -> list[str]:
    """Keep one id per independent voice, following derivation through uncited sources.

    Mirrors :func:`cti_method.adjudication.independent_sources`, one level down: here the
    question is how many independent voices contributed evidence, not how many asserted a
    truth. An id missing from the registry has no declared derivation, so it stands on its
    own unless a registered source derives from it.
    """
    return [ids[i] for i in distinct_voices(*_lineage(ids, sources))]


def voice_score(
    weights: Mapping[str, float],
    sources: Mapping[str, SourceRef],
    combine: Callable[[Iterable[float]], float] = max,
) -> float:
    """The most weight that sources sharing no voice and no origin can add up to.

    With every weight at 1 it is the number of independent voices. Being a maximum, it does
    not depend on the order or the names of the sources, repeating one changes nothing, and
    a new source can only raise it by what it does not share with the others.

    ``combine`` joins the reports of one publisher. ``max`` hears the publisher once; ``sum``
    adds its findings up. Copies never add up.
    """
    ids = list(weights)
    # Only reports that declare no origin can add up: the others repeat something.
    spoken: dict[tuple[str, frozenset[str]], float] = {}
    for source_id, voice, origin in zip(ids, *_lineage(ids, sources), strict=True):
        key = (source_id if origin else voice, frozenset({voice} | origin))
        spoken[key] = combine((spoken.get(key, 0.0), weights[source_id]))
    heaviest: dict[frozenset[str], float] = {}
    for (_, lineage), weight in spoken.items():
        heaviest[lineage] = max(heaviest.get(lineage, 0.0), weight)

    # Build edges only for lineages that actually meet. Separate isolated voices
    # before the component search, especially for large flat source registries.
    by_origin: dict[str, set[frozenset[str]]] = {}
    for lineage in heaviest:
        for ancestor in lineage:
            by_origin.setdefault(ancestor, set()).add(lineage)
    overlaps = {
        lineage: {other for origin in lineage for other in by_origin[origin]}
        for lineage in heaviest
    }

    @cache
    def best(remaining: frozenset[frozenset[str]]) -> float:
        # Leave out a source when a neighbour weighs as much and overlaps nothing else.
        left = set(remaining)
        for one in remaining:
            near = overlaps[one] & left
            if any(
                heaviest[two] >= heaviest[one] and overlaps[two] & left <= near
                for two in near - {one}
            ):
                left.discard(one)
        isolated = {one for one in left if len(overlaps[one] & left) == 1}
        total = sum((heaviest[one] for one in isolated), 0.0)
        left -= isolated
        while left:
            # Sources that no overlap connects do not affect each other: solve them apart.
            group = derivation_chain([next(iter(left))], {one: overlaps[one] & left for one in left})
            left -= group
            busiest = max(group, key=lambda one: len(overlaps[one] & group))
            rest = frozenset(group - overlaps[busiest])
            taken = heaviest[busiest] + (best(rest) if rest else 0.0)
            total += max(taken, best(frozenset(group - {busiest}))) if len(group) > 1 else taken
        return total

    return best(frozenset(heaviest))


@dataclass(frozen=True)
class SourceKey:
    """How one evidence item is attributed: by registry id when present, by text otherwise."""

    key: str
    registered: bool
    derived_from: tuple[str, ...] = field(default_factory=tuple)


def attribute(source: str, source_id: str, sources: dict[str, SourceRef]) -> SourceKey:
    """Resolve an evidence item to the voice it represents."""
    if source_id and source_id in sources:
        entry = sources[source_id]
        return SourceKey(key=source_id, registered=True, derived_from=entry.derived_from)
    if source_id:
        return SourceKey(key=source_id, registered=False)
    return SourceKey(key=" ".join((source or "").lower().split()), registered=False)
