"""Test the new batch without external inference."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "evaluation" / "ai"
DATA = ROOT / "replication"
CASES = json.loads((DATA / "cases.json").read_text())


def run(*args):
    # Fixed local path, with arguments from the tests.
    return json.loads(
        subprocess.check_output(  # noqa: S603
            [sys.executable, str(ROOT / "replicate.py"), *args], text=True
        )
    )


def test_design():
    prompts = run("--prompts")
    assert set(prompts) == set(CASES)
    for k, c in CASES.items():
        assert json.loads(prompts[k].splitlines()[-1]) == {f: c[f] for f in ("claim", "records")}
        base = CASES[c["group"] + "-base"]
        assert base["records"].items() <= c["records"].items()
        assert c["claim"] == base["claim"]
        assert len(c["records"]) == (3 if c["arm"] == "base" else 7)
        assert c["origins"].keys() == c["records"].keys()
        refs = c["expected"]["citations"]
        assert len({c["origins"][r] for r in refs}) == len(refs)
        assert len(refs) == (5 if c["arm"] == "independent" else 1)


def test_pilot():
    reports = run()
    assert {m: sum(a["exact"] for a in v["arms"].values()) for m, v in reports.items()} == {
        "gpt-6.2-sol": 15,
        "gpt-6-luna": 1,
        "gpt-6.3-astra": 16,
    }
    for v in reports.values():
        assert v["delta_false_confirmations"] == 0
        assert all(a["lineage_flag"] == 0 and a["n"] == 4 for a in v["arms"].values())


def test_negative_controls(tmp_path):
    gold = {k: json.dumps(v["expected"]) for k, v in CASES.items()}
    mutated = {
        **gold,
        "Orchid-copies": '{"decision":"corroborated","citations":["C","K"]}',
        "Flint-base": '{"decision":"corroborated","citations":["B"]}',
        "Quartz-neutral": '{"decision":"abstain","citations":[]}',
    }
    del mutated["Reed-independent"]
    f = tmp_path / "inputs.json"
    f.write_text(json.dumps({"gold": gold, "mutated": mutated}))
    results = run(f)
    assert all(v["exact"] == 4 and not v["lineage_flag"] for v in results["gold"]["arms"].values())
    d = results["mutated"]["details"]
    assert d["Orchid-copies"]["reasons"] == ["reused_origin"]
    assert not d["Orchid-copies"]["original_flag"]
    assert d["Flint-base"]["reasons"] == ["insufficient_records"]
    assert d["Quartz-neutral"]["missed_error"]
    assert d["Reed-independent"]["invalid"]
    assert results["mutated"]["delta_false_confirmations"] == 1


def test_repeated_and_unknown_ids(tmp_path):
    f = tmp_path / "replies.json"
    for text in ['{"m":{"extra":"{}"}}', '{"m":{},"m":{}}']:
        f.write_text(text)
        with pytest.raises(subprocess.CalledProcessError):
            run(f)
