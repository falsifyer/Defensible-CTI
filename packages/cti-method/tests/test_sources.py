"""Independence follows the whole derivation chain, cited or not."""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations, permutations
from random import Random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from cti_method import schema
from cti_method.ach import inconsistency_counts, inconsistency_scores, tied_at_top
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
from cti_method.evidence import Consistency, Evidence, EvidenceType
from cti_method.grading import ceiling, profile
from cti_method.sources import derivation_chain, independent_ids, registry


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


# ------------------------------------------------------------------ the ranking


def _against(source_id: str, reliability: str = "", kind: EvidenceType = EvidenceType.CODE) -> Evidence:
    """One item from ``source_id`` that contradicts ``x`` and supports ``y``."""
    return Evidence(
        f"E-{source_id}", "s", source_id, kind,
        {"x": Consistency.INCONSISTENT, "y": Consistency.CONSISTENT}, source_id, reliability,
    )


@pytest.mark.parametrize(
    ("derived", "cited"),
    [
        pytest.param({"a": [], "b": ["a"]}, ["a", "b"], id="direct-copy"),
        pytest.param({"o": [], "a": ["o"], "b": ["o"]}, ["a", "b"], id="uncited-origin"),
        pytest.param({"c": [], "b": ["c"], "a": ["b"]}, ["a", "c"], id="uncited-middle-link"),
        pytest.param({"a": ["b"], "b": ["a"]}, ["a", "b"], id="cycle"),
    ],
)
def test_a_copy_adds_no_contradiction_to_the_ranking(derived: dict[str, list[str]], cited: list[str]) -> None:
    sources = list(_registry(**derived).values())
    evidence = [_against(source_id, "A") for source_id in cited]
    for order in (evidence, evidence[::-1]):
        assert inconsistency_counts(order, ["x", "y"], sources) == {"x": 1, "y": 0}
        assert inconsistency_scores(order, ["x", "y"], sources) == {"x": 1.0, "y": 0.0}


def test_a_copy_cannot_break_a_tie() -> None:
    sources = list(_registry(a=[], b=["a"], c=[]).values())
    for_x = Evidence(
        "E-c", "s", "c", EvidenceType.CODE,
        {"x": Consistency.CONSISTENT, "y": Consistency.INCONSISTENT}, "c", "A",
    )
    evidence = [_against("a", "A"), _against("b", "A"), for_x]
    assert tied_at_top(evidence, ["x", "y"], sources) == ["x", "y"]


def test_a_voice_weighs_as_much_as_its_most_reliable_item() -> None:
    sources = list(_registry(a=[], b=["a"], c=[]).values())
    evidence = [_against("a", "E"), _against("b", "A"), _against("c", "E")]
    for order in permutations(evidence):
        assert inconsistency_scores(list(order), ["x"], sources) == {"x": 1.2}
        assert inconsistency_counts(list(order), ["x"], sources) == {"x": 2}


def test_an_unregistered_name_and_its_publisher_stay_one_voice() -> None:
    sources = [{"id": "s1", "publisher": "Dragos"}]
    loose = Evidence("E1", "s", "dragos", EvidenceType.CODE, {"x": Consistency.INCONSISTENT})
    assert inconsistency_counts([_against("s1"), loose], ["x"], sources) == {"x": 1}


@pytest.mark.parametrize(
    ("sources", "cited"),
    [
        ([{"id": "text:acme", "publisher": "Other"}], "text:acme"),
        ([], "text:acme"),
        ([{"id": "copy", "derived_from": ["text:acme"]}], "copy"),
    ],
)
def test_loose_text_cannot_replace_an_opaque_source_id(sources: list[dict], cited: str) -> None:
    loose = Evidence("E1", "s", "Acme", EvidenceType.CODE, {"x": Consistency.INCONSISTENT})
    evidence = [_against(cited, "A"), loose, replace(loose, id="E2")]
    for order in (evidence, evidence[::-1]):
        assert inconsistency_counts(order, ["x"], sources) == {"x": 2}
        assert inconsistency_scores(order, ["x"], sources) == {"x": round(1.0 + loose.weight, 4)}


def test_an_id_that_equals_a_publisher_is_not_that_publisher() -> None:
    known = registry(
        [{"id": "acme"}, {"id": "other", "publisher": "acme"}, {"id": "copy", "derived_from": ["acme"]}]
    )
    assert independent_ids(["acme", "other"], known) == ["acme", "other"]
    assert independent_ids(["copy", "other"], known) == ["copy", "other"]


def test_repeating_a_source_does_not_move_a_roundup() -> None:
    entries = [
        {"id": "a", "publisher": "A"},
        {"id": "b", "publisher": "B"},
        {"id": "c", "publisher": "C", "derived_from": ["a", "b"]},
        {"id": "d", "publisher": "D", "derived_from": ["b"]},
        {"id": "bb", "publisher": "D", "derived_from": ["b"]},
    ]
    evidence = [_against("a", "E"), _against("b", "E"), _against("c", "A"), _against("d", "B")]
    once = inconsistency_scores(evidence, ["x"], entries)
    assert inconsistency_scores([*evidence, _against("bb", "B")], ["x"], entries) == once


@given(
    st.fixed_dictionaries({node: st.lists(st.sampled_from(NODES), max_size=2) for node in NODES}),
    st.dictionaries(st.sampled_from(NODES), st.sampled_from("ABCDE"), min_size=1),
)
def test_the_score_is_the_heaviest_set_of_sources_that_share_no_origin(
    derived: dict[str, list[str]], bands: dict[str, str]
) -> None:
    known = _registry(**derived)
    evidence = [_against(source_id, band) for source_id, band in bands.items()]
    lineage = {node: derivation_chain([node], derived) for node in NODES}
    disjoint = [
        subset
        for size in range(1, len(evidence) + 1)
        for subset in combinations(evidence, size)
        if all(lineage[one.source_id].isdisjoint(lineage[two.source_id]) for one, two in combinations(subset, 2))
    ]
    sources = list(known.values())
    heaviest = max(sum(item.weight for item in subset) for subset in disjoint)
    assert inconsistency_scores(evidence, ["x"], sources)["x"] == round(heaviest, 4)
    assert inconsistency_counts(evidence, ["x"], sources)["x"] == max(map(len, disjoint))


@given(
    st.fixed_dictionaries({node: st.lists(st.sampled_from(NODES), max_size=2) for node in NODES}),
    st.lists(st.tuples(st.sampled_from(NODES), st.sampled_from("ABCDE")), min_size=1, max_size=6),
    st.randoms(use_true_random=False),
)
def test_the_ranking_ignores_the_order_of_the_evidence(
    derived: dict[str, list[str]], items: list[tuple[str, str]], random: Random
) -> None:
    sources = list(_registry(**derived).values())
    evidence = [
        replace(_against(source_id, band), id=f"E{number}") for number, (source_id, band) in enumerate(items)
    ]
    shuffled = random.sample(evidence, len(evidence))
    assert inconsistency_scores(evidence, ["x"], sources) == inconsistency_scores(shuffled, ["x"], sources)
    assert inconsistency_counts(evidence, ["x"], sources) == inconsistency_counts(shuffled, ["x"], sources)


# ------------------------------------------------------------------ the contradiction step


def _for(source_id: str, reliability: str = "") -> Evidence:
    """One item from ``source_id`` that supports ``x`` and contradicts ``y``."""
    return replace(
        _against(source_id, reliability),
        id=f"F-{source_id}",
        consistency={"x": Consistency.CONSISTENT, "y": Consistency.INCONSISTENT},
    )


def test_a_copied_contradiction_does_not_lower_the_ceiling() -> None:
    sources = list(_registry(a=[], b=[], c=[], c1=["c"], c2=["c1"]).values())
    evidence = [_for("a"), _for("b"), _against("c"), _against("c1"), _against("c2")]
    described = profile(evidence, sources, "x")
    assert (described.inconsistent_weight, described.consistent_weight) == (0.5, 1.0)
    assert ceiling(evidence, sources, "x") == "high"


def test_copied_support_does_not_hide_a_contradiction() -> None:
    sources = list(_registry(origin=[], a=["origin"], b=["origin"], c=[], d=[]).values())
    evidence = [_for("a"), _for("b"), _against("c"), _against("d")]
    described = profile(evidence, sources, "x")
    assert (described.inconsistent_weight, described.consistent_weight) == (1.0, 0.5)
    assert ceiling(evidence, sources, "x") == "moderate"


def test_the_findings_of_one_publisher_still_add_up() -> None:
    entries = [{"id": "a", "publisher": "A"}, {"id": "b", "publisher": "B"}, {"id": "b2", "publisher": "B"}]
    one_report = [_for("a"), _against("b"), replace(_against("b"), id="E-other")]
    two_reports = [_for("a"), _against("b"), _against("b2")]
    for evidence in (one_report, two_reports):
        assert profile(evidence, entries, "x").inconsistent_weight == 1.0
        assert ceiling(evidence, entries, "x") == "moderate"


def test_a_publisher_repeating_itself_does_not_add_up() -> None:
    entries = [
        {"id": "a", "publisher": "A"},
        {"id": "b", "publisher": "B"},
        {"id": "b2", "publisher": "B", "derived_from": ["b"]},
        {"id": "b3", "publisher": "B", "derived_from": ["b"]},
    ]
    evidence = [_for("a"), _against("b"), _against("b2"), _against("b3")]
    assert profile(evidence, entries, "x").inconsistent_weight == 0.5
    assert ceiling(evidence, entries, "x") == "high"


def test_two_sources_that_copy_each_other_do_not_add_up() -> None:
    sources = list(_registry(a=[], b=["c"], c=["b"]).values())
    evidence = [_for("a"), _against("b"), _against("c")]
    assert profile(evidence, sources, "x").inconsistent_weight == 0.5
    assert ceiling(evidence, sources, "x") == "high"


# ------------------------------------------------------------------ the schema


@pytest.mark.parametrize(
    ("change", "valid"),
    [
        ({"sources": [{"id": "s1", "publisher": "A", "derived_from": ["s2"], "title": "extra is allowed"}]}, True),
        ({"sources": [{"publisher": "A"}]}, False),
        ({"sources": [{"id": "s1", "derived_from": "s2"}]}, False),
        ({"sources": {"s1": {"publisher": "A"}}}, False),
        ({}, True),
    ],
)
def test_the_assessment_schema_describes_the_registry(change: dict, valid: bool) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    document = {
        "schema_version": "1.0",
        "id": "a-1",
        "question": "?",
        "hypotheses": ["x", "y"],
        "evidence": [
            {
                "id": "E1", "statement": "s", "source": "A", "source_id": "s1",
                "type": "code", "consistency": {"x": "C"},
            }
        ],
        "judgement": {"confidence": "low"},
        **change,
    }
    validator = jsonschema.Draft202012Validator(schema.document("assessment"))
    assert validator.is_valid(document) is valid
