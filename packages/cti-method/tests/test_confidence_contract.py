"""Confidence, ranking and the public input contract must agree."""

from dataclasses import replace
from itertools import permutations

import pytest

from cti_method import schema
from cti_method.ach import consistent_with_everything, inconsistency_counts
from cti_method.evidence import Consistency, Evidence, EvidenceType
from cti_method.grading import ceiling, check_declared, profile

C, AGAINST, N = Consistency.CONSISTENT, Consistency.INCONSISTENT, Consistency.NEUTRAL
REGISTRY = [{"id": "a", "publisher": "Alpha"}, {"id": "b", "publisher": "Beta"}]
ONE = Evidence("E1", "one", "Alpha", EvidenceType.CODE, {"x": C, "y": AGAINST}, "a", direct=True)
TWO = Evidence("E2", "two", "Beta", EvidenceType.CODE, {"x": AGAINST, "y": C}, "b", direct=True)


@pytest.mark.parametrize("mode", ["ach", "claim"])
def test_source_text_does_not_opt_in_to_a_registry_entry(mode):
    loose = replace(TWO, source=" B ", source_id="")
    for items in ([ONE, loose], [loose, ONE], [replace(ONE, source="a", source_id=""), loose]):
        view = profile(items, REGISTRY, mode=mode)
        assert view.registered_voices == int(ONE in items)
        assert ceiling(items, REGISTRY, mode=mode) == "moderate"
        assert check_declared("high", items, REGISTRY, mode=mode)[0]["code"] == "grade-exceeds-evidence"


def test_loose_publisher_counts_once_but_does_not_register():
    loose = replace(TWO, source=" ALPHA ", source_id="")
    assert profile([ONE, loose], REGISTRY).independent_sources == 1
    assert profile([loose], REGISTRY).registered_voices == 0


@pytest.mark.parametrize("row", [{}, {"x": N}, {"x": N, "y": N}])
def test_silence_cannot_raise_the_grade(row):
    silent = replace(TWO, consistency=row)
    assert ceiling([silent], REGISTRY) == "low"
    assert ceiling([ONE, silent], REGISTRY) == "moderate"
    assert consistent_with_everything([silent]) == []
    assert profile([silent]).consistent_with_everything == ()


def test_replaying_the_same_record_cannot_force_or_hide_a_downgrade():
    for order in permutations([ONE, TWO, TWO]):
        view = profile(list(order), REGISTRY, "x")
        assert view.consistent_weight == view.inconsistent_weight == 0.5
        assert ceiling(list(order), REGISTRY, "x") == "high"
    against = replace(TWO, reliability="A")
    assert ceiling([ONE, ONE, against], REGISTRY, "x") == "moderate"


def test_profile_uses_the_same_maximum_as_the_ranking():
    # The original and each copy overlap. Three other reports have disjoint origins.
    sources = [{"id": str(i), "publisher": str(i), "derived_from": list(parents)}
               for i, parents in enumerate([("a", "b", "c"), ("a",), ("b",), ("c",)])]
    items = [replace(TWO, id=f"E{i}", source_id=str(i)) for i in range(4)]
    for order in permutations(items):
        view = profile(list(order), sources)
        assert view.registered_voices == view.independent_sources == 3
        assert inconsistency_counts(list(order), ["x"], sources)["x"] == 3


def test_input_schema_distinguishes_a_documentary_claim_from_ach():
    js = pytest.importorskip("jsonschema")
    spec = schema.document("assessment")
    js.Draft202012Validator.check_schema(spec)
    valid = js.Draft202012Validator(spec).is_valid
    item = {"id": "E", "statement": "Observed", "type": "open_source", "source": "A", "direct": True}
    doc = {"id": "C", "schema_version": "1.0", "question": "Recorded?", "mode": "claim",
           "hypotheses": ["x"], "claim_type": "documentary", "why_no_alternatives": "Record lookup",
           "evidence": [item], "judgement": {"confidence": "moderate"}}
    assert valid(doc)
    assert not valid({**doc, "hypotheses": ["x", "y"]})
    assert not valid({**doc, "mode": "ach"})
    assert not valid({k: v for k, v in doc.items() if k != "mode"})
    ach = {**doc, "mode": "ach", "hypotheses": ["x", "y"]}
    assert not valid(ach)
    assert valid({**ach, "evidence": [{**item, "consistency": {"x": "C", "y": "I"}}]})
