"""Exercise the audit offline and cover outcomes absent in the pilot."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "evaluation" / "ai" / "audit.py"


def test_replay(tmp_path):
    raw = subprocess.check_output(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "--json"], cwd=tmp_path, text=True
    )
    results = json.loads(raw)
    assert len(results) == 4
    for result in results.values():
        assert sum(result["outcomes"].values()) == len(result["cases"]) == 16
    luna = results["gpt-6-luna"]
    assert luna["outcomes"] == {"both": 1, "decision_only": 12, "citations_only": 0, "neither": 3}
    assert luna["empty_citations"] == 15
    assert luna["cases"]["Flint-base"]["missing"] == ["B"]
    assert results["gpt-6.2-sol"]["cases"]["Orchid-neutral"]["extra"] == ["J"]
    assert results["Always abstain"]["outcomes"]["decision_only"] == 12
    assert not list(tmp_path.iterdir())


def test_independent_axes(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    from audit import audit, diagnose

    case = {"records": {"A": "", "B": ""}, "expected": {"decision": "conflict", "citations": ["A", "B"]}}
    answer = '{"decision":"abstain","citations":["B","A"]}'
    data = audit({"one": case}, {"model": {"one": answer}})
    assert data["model"]["outcomes"]["citations_only"] == 1
    row = diagnose(case, '{"decision":"conflict","citations":["A","X"]}')
    assert (row["missing"], row["extra"], row["unknown"]) == (["B"], ["X"], ["X"])
    with pytest.raises(ValueError, match="Malformed"):
        diagnose(case, '{"decision":"conflict","citations":["A","A"]}')
    with pytest.raises(ValueError, match="case set"):
        audit({"one": case}, {"model": {}})
    with pytest.raises(ValueError, match="unknown"):
        diagnose({**case, "records": {}}, answer)
