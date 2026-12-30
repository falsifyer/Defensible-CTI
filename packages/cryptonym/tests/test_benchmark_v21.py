"""DCTI-V2.1: seeded instances, shortcut ceilings, metamorphic invariance and scoring."""

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

HERE = Path(__file__).parents[1] / "evaluation" / "ai"
SCRIPT = HERE / "benchmark_v21.py"


def run(*args):
    # Only the current interpreter, the fixed local script and test arguments.
    return json.loads(
        subprocess.check_output([sys.executable, str(SCRIPT), *args], text=True)  # noqa: S603
    )


@pytest.fixture
def v21(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    import benchmark_v21
    import timelines_v21

    return benchmark_v21, timelines_v21


def test_public_check_meets_every_ceiling():
    report = run("--check")
    assert report["seed"] == "public-development"
    assert report["labels"] == {"abstain": 67, "conflict": 67, "corroborated": 66}
    assert report["strata"] == {"core": 100, "independence": 100}
    assert report["metamorphic_rule_replay"] == {"both": 200, "n": 200}
    controls = report["controls"]
    assert controls["rule_replay"]["all"]["both"] == 200
    for name, parts in controls.items():
        if name in ("rule_replay", "F1_public_seed_oracle"):
            continue
        assert parts["independence"]["joint_rate"] <= 0.25, name
        assert parts["all"]["joint_rate"] <= 0.50, name
    # Dataset independence now changes decisions, not only citation sets.
    assert controls["A4_no_dataset_dedupe"]["independence"]["decision"] <= 85


def test_private_seed_defeats_the_public_oracle_and_is_never_printed(tmp_path):
    seed_text = "test-only-seed-7f3a91"
    path = tmp_path / "seed"
    path.write_text(seed_text)
    output = subprocess.check_output(  # noqa: S603
        [sys.executable, str(SCRIPT), "--check", "--seed-file", str(path)], text=True)
    assert seed_text not in output
    report = json.loads(output)
    assert report["seed"] == "private"
    controls = report["controls"]
    assert controls["rule_replay"]["all"]["both"] == 200
    assert controls["F1_public_seed_oracle"]["all"]["joint_rate"] <= 0.10
    prompts = subprocess.check_output(  # noqa: S603
        [sys.executable, str(SCRIPT), "--prompts", "--seed-file", str(path)], text=True)
    assert seed_text not in prompts and "expected" not in prompts


def test_boards_share_records_and_strata_are_balanced(v21):
    _, t = v21
    boards = defaultdict(list)
    for case in t.corpus().values():
        boards[case["family"]].append(case)
    assert len(boards) == 40
    assert sum(cases[0]["stratum"] == "independence" for cases in boards.values()) == 20
    for cases in boards.values():
        assert len(cases) == 5
        assert len({c["input"]["question"]["cutoff"] for c in cases}) == 5
        assert all(c["input"]["records"] == cases[0]["input"]["records"] for c in cases)
        assert len({c["expected"]["decision"] for c in cases}) == 3


def test_planned_key_matches_replay_in_any_record_order(v21):
    b, t = v21
    for case in t.corpus("order-test").values():
        packet = case["input"]
        flipped = {**packet, "records": dict(reversed(packet["records"].items()))}
        assert json.loads(b.replay(flipped)) == case["expected"]


def test_no_publisher_name_identifies_a_role(v21):
    _, t = v21
    mixed = 0
    boards = {c["family"]: c["input"]["records"] for c in t.corpus().values()}
    for records in boards.values():
        roles = defaultdict(set)
        for row in records.values():
            role = "copy" if "copy_of" in row else "observation" if "dataset" in row else "other"
            roles[row["publisher"]].add(role)
        mixed += any({"copy", "observation"} <= r for r in roles.values())
    assert mixed >= 36


def test_metamorphic_rename_keeps_the_key(v21):
    b, t = v21
    for case_id, case in list(t.corpus().items())[:50]:
        renamed = b.rename(case, case_id)
        assert json.loads(b.replay(renamed["input"])) == renamed["expected"]
        assert set(renamed["input"]["records"]).isdisjoint(case["input"]["records"])


def test_scoring_reports_f1_intervals_and_parser_sensitivity(tmp_path, v21):
    b, t = v21
    cases = t.corpus()
    first, second, third = sorted(cases)[:3]
    gold = cases[first]["expected"]
    fenced = "```json\n" + json.dumps({**gold, "decision": gold["decision"].upper()}) + "\n```"
    partial = {"decision": cases[second]["expected"]["decision"],
               "citations": cases[second]["expected"]["citations"][:1] + ["unknown"]}
    submissions = {first: fenced, second: json.dumps(partial), third: '{"decision":"abstain","citations":["a","a"]}'}
    strict = b.score(cases, submissions)["summary"]["all"]
    lenient = b.score(cases, submissions, lenient=True)["summary"]["all"]
    assert strict["invalid"] == 199 and lenient["invalid"] == 198
    assert lenient["both"] == strict["both"] + 1
    assert 0 < strict["citation_f1"] < lenient["citation_f1"] < 0.02
    low, high = lenient["joint_ci95"]
    assert low <= lenient["joint_rate"] <= high
    assert b.score(cases, submissions) == b.score(cases, submissions)
    path = tmp_path / "responses.json"
    for raw in ('{"unexpected":"x"}', '{"x":1,"x":2}', "[]"):
        path.write_text(raw)
        with pytest.raises(subprocess.CalledProcessError):
            run("--responses", str(path))


@pytest.mark.parametrize("seed", ["dcti-v2.1-public-development", "invariant-a", "invariant-b"])
def test_every_independence_question_has_a_repeated_dataset(v21, seed):
    from datetime import datetime

    _, t = v21
    for case in t.corpus(seed).values():
        if case["stratum"] != "independence":
            continue
        q, records = case["input"]["question"], case["input"]["records"]
        limit = datetime.fromisoformat(q["cutoff"])
        on_time = {k: r for k, r in records.items() if datetime.fromisoformat(r["published"]) <= limit}
        cancelled = {r["withdraw"] for r in on_time.values() if "withdraw" in r}
        counts = defaultdict(int)
        for k, r in on_time.items():
            if k not in cancelled and r.get("event") == q["event"] and "dataset" in r:
                counts[r["dataset"]] += 1
        assert max(counts.values(), default=0) >= 2


@pytest.mark.parametrize("stratum", ["core", "independence"])
def test_a_single_stratum_can_be_reported_and_scored(stratum, tmp_path):
    report = run("--stratum", stratum)
    assert set(report["controls"]["rule_replay"]) == {"all", stratum}
    assert report["controls"]["rule_replay"]["all"]["both"] == 100
    path = tmp_path / "responses.json"
    path.write_text("{}")
    scored = run("--stratum", stratum, "--responses", str(path))
    assert set(scored["summary"]) == {"all", stratum}
    assert scored["summary"]["all"]["invalid"] == 100


def test_tolerant_parser_still_rejects_duplicate_keys(v21):
    b, _ = v21
    duplicated = '{"decision":"conflict","decision":"abstain","citations":[]}'
    assert b.tolerant(duplicated) is None
    assert b.tolerant("```json\n" + duplicated + "\n```") is None
    assert b.tolerant('```json\n{"decision":"Abstain","citations":[]}\n```') == {"decision": "abstain", "citations": []}
