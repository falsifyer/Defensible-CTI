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

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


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


def derivation_chain(start: Iterable[str], parents: Mapping[str, Iterable[str]]) -> set[str]:
    """Everything reachable from ``start`` through ``parents``, ``start`` included.

    Each node is visited once, so sources that point at each other do not loop.
    """
    found: set[str] = set()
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
        return publisher or source_id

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


def voice_weights(weights: Mapping[str, float], sources: Mapping[str, SourceRef]) -> list[float]:
    """One weight per independent voice, given the weight of each source.

    A copy adds no voice, but it can carry its origin's claim with a stronger reliability
    band: a voice weighs as much as its strongest source. Sources are taken in name order, so
    the order of the evidence cannot change the result.
    """
    ids = sorted(weights)
    voices, origins = _lineage(ids, sources)
    kept = distinct_voices(voices, origins)
    strongest = {i: weights[ids[i]] for i in kept}
    for i in range(len(ids)):
        if i not in strongest:
            lineage = {voices[i]} | origins[i]
            overlapping = [j for j in kept if not lineage.isdisjoint({voices[j]} | origins[j])]
            nearest = max(overlapping, key=lambda j: strongest[j])
            strongest[nearest] = max(strongest[nearest], weights[ids[i]])
    return list(strongest.values())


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
