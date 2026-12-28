"""Pruebas del evaluador con fallos deliberados y controles de posición."""

import json
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "evaluation" / "ai"
api = runpy.run_path(str(ROOT / "score.py"))
cases = api["read"](ROOT / "cases.json")
score = api["score"]
gold = {k: json.dumps(v["expected"]) for k, v in cases.items()}


def test_prompts_exclude_solution():
    for k, prompt in api["prompts"](cases).items():
        body = json.loads(prompt.splitlines()[-1])
        assert body == {f: cases[k][f] for f in ("claim", "records")}


def test_rotations_preserve_sources():
    base = [k for k in cases if not k.endswith("x")]
    assert len(base) == 8
    for key in base:
        a, b = cases[key], cases[key + "x"]
        assert list(b["records"].values()) == [a["records"][k] for k in "CAB"]
        assert a["expected"]["decision"] == b["expected"]["decision"]
        assert {a["records"][k] for k in a["expected"]["citations"]} == {
            b["records"][k] for k in b["expected"]["citations"]
        }


def test_pairs_change_one_record():
    for pair in {v["pair"] for v in cases.values()}:
        a, b = [v for v in cases.values() if v["pair"] == pair]
        assert a["claim"] == b["claim"]
        assert a["expected"]["decision"] != b["expected"]["decision"]
        assert sum(a["records"][k] != b["records"][k] for k in "ABC") == 1


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "[]",
        "not JSON",
        "{}",
        '{"decision":"abstain","decision":"abstain","citations":["A"]}',
        '{"decision":"abstain","citations":["A","A"]}',
        '{"decision":"abstain","citations":[{}]}',
    ],
)
def test_invalid(bad):
    result = score(cases, {**gold, "t7": bad})
    assert result["valid"] == result["exact"] == 15
    assert not result["pairs"]["provenance"]


def test_citation_and_decision_scored_separately():
    responses = dict(gold)
    responses["t7"] = '{"decision":"corroborated","citations":["A"]}'
    responses["b2"] = '{"decision":"corroborated","citations":["Z","A"]}'
    result = score(cases, responses)
    assert result["false_confirmation"] == 1
    assert result["decision"] == result["citations"] == 15
    assert result["exact"] == 14
    assert result["details"]["b2"]["extra"] == ["Z"]
    assert result["details"]["b2"]["missing"] == ["C"]


def test_missing_and_unknown():
    assert score(cases, {})["exact"] == 0
    with pytest.raises(ValueError):
        score(cases, {"unknown": "{}"})


def test_control_always_abstain():
    result = score(cases, dict.fromkeys(cases, gold["t7"]))
    assert result["decision"] == 6
    assert not any(result["pairs"].values())


def test_reference_and_pilot():
    assert score(cases, gold)["exact"] == len(cases)
    assert score(cases, api["read"](ROOT / "pilot.json")) == api["read"](ROOT / "report.json")
