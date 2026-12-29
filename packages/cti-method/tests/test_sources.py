"""Independence follows the whole derivation chain, cited or not."""

from __future__ import annotations

from itertools import combinations, permutations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from cti_method.adjudication import (
    Adjudication,
    Source,
    SourceCategory,
    SourceKind,
    Standard,
    Truth,
    filter_adjudication,
    independent_sources,
)
from cti_method.sources import independent_ids, registry


def _registry(**derived: list[str]):
    """One publisher per id, so only derivation can join two voices."""
    return registry(
        [{"id": key, "publisher": f"Publisher {key}", "derived_from": value} for key, value in derived.items()]
    )


# ------------------------------------------------------------------ registered sources


def test_two_copies_of_an_uncited_source_are_one_voice() -> None:
    sources = _registry(origin=[], a=["origin"], b=["origin"])
    assert independent_ids(["a", "b"], sources) == ["a"]


def test_two_copies_of_an_origin_missing_from_the_registry_are_one_voice() -> None:
    assert independent_ids(["a", "b"], _registry(a=["origin"], b=["origin"])) == ["a"]


def test_a_copy_of_a_copy_is_one_voice_when_the_middle_link_is_not_cited() -> None:
    sources = _registry(c=[], b=["c"], a=["b"])
    assert independent_ids(["a", "c"], sources) == ["c"]
    assert independent_ids(["c", "a"], sources) == ["c"]


def test_two_sources_that_point_at_each_other_are_one_voice() -> None:
    sources = _registry(a=["b"], b=["a"], other=[])
    assert independent_ids(["a", "b"], sources) == ["a"]
    assert independent_ids(["a", "b", "other"], sources) == ["a", "other"]


def test_a_longer_cycle_and_a_self_reference_end() -> None:
    sources = _registry(a=["b"], b=["c"], c=["a"], copy=["a"], own=["own"])
    assert independent_ids(["a", "b", "c", "copy"], sources) == ["a"]
    assert independent_ids(["a", "own"], sources) == ["a", "own"]


def test_a_copy_of_an_uncited_report_does_not_corroborate_its_publisher() -> None:
    sources = registry(
        [
            {"id": "v1", "publisher": "Vendor"},
            {"id": "v2", "publisher": "vendor "},
            {"id": "blog", "publisher": "Blog", "derived_from": ["v2"]},
        ]
    )
    assert independent_ids(["blog", "v1"], sources) == ["v1"]


def test_a_roundup_of_independent_origins_does_not_merge_them() -> None:
    cited = _registry(a=[], b=[], roundup=["a", "b"])
    uncited = _registry(u=[], w=[], a=["u"], b=["w"], roundup=["u", "w"])
    for sources in (cited, uncited):
        for order in permutations(["a", "b", "roundup"]):
            assert sorted(independent_ids(list(order), sources)) == ["a", "b"]


NODES = ["n0", "n1", "n2", "n3", "n4", "n5"]


@given(
    st.fixed_dictionaries({node: st.lists(st.sampled_from(NODES), max_size=2) for node in NODES}),
    st.lists(st.sampled_from(NODES), min_size=1, unique=True),
)
def test_two_voices_exactly_when_two_cited_sources_share_no_origin(
    derived: dict[str, list[str]], cited: list[str]
) -> None:
    """The bar for ``high`` is two voices, whatever the graph and the citation order."""
    lineage = {node: {node} for node in NODES}
    for _ in NODES:
        for node in NODES:
            lineage[node] = lineage[node].union(*(lineage[parent] for parent in derived[node]))
    expected = any(lineage[one].isdisjoint(lineage[two]) for one, two in combinations(cited, 2))
    for order in (cited, cited[::-1]):
        kept = independent_ids(order, _registry(**derived))
        assert kept
        assert (len(kept) >= 2) is expected
        assert all(lineage[one].isdisjoint(lineage[two]) for one, two in combinations(kept, 2))


# ------------------------------------------------------------------ adjudication


def _source(publisher: str, *derived: str, kind: SourceKind = SourceKind.ASSERTS_SAME) -> Source:
    return Source(publisher, "https://example.org/x", SourceCategory.VENDOR, kind, derived)


def _publishers(*sources: Source) -> list[str]:
    return [source.publisher for source in independent_sources(sources)]


def test_adjudication_two_copies_of_an_unlisted_publisher_are_one_voice() -> None:
    copies = (_source("A", "Origin"), _source("B", "origin"))
    assert _publishers(*copies) == ["A"]
    verdict = filter_adjudication(Adjudication(Truth.SAME_ACTOR, Standard.VENDOR_CONSENSUS, copies))
    assert verdict.admissible is False
    assert verdict.effective_truth is Truth.UNADJUDICATED


def test_adjudication_follows_a_chain_back_to_an_unlisted_origin() -> None:
    assert _publishers(_source("A", "B"), _source("B", "Origin"), _source("C", "Origin")) == ["B"]


@pytest.mark.parametrize("extra", [(), (_source("Other"),)])
def test_adjudication_survives_a_cycle(extra: tuple[Source, ...]) -> None:
    assert _publishers(_source("A", "B"), _source("B", "A"), *extra) == ["A", *(s.publisher for s in extra)]
