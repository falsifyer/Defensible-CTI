"""Exercise the same offline entry point that an external reviewer runs."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "evaluation" / "ai" / "benchmark_v2.py"


def run(*args):
    # Only the current interpreter, the fixed local script and test arguments.
    return json.loads(
        subprocess.check_output([sys.executable, str(SCRIPT), *args], text=True)  # noqa: S603
    )


@pytest.mark.parametrize(
    "split,labels,empty,hits,without_withdrawals,all_reports",
    [
        ("development", [50, 50, 50], 12, 11, 41, 10),
        ("reserved", [17, 16, 17], 7, 3, 16, 6),
        ("all", [67, 66, 67], 19, 14, 57, 16),
    ],
)
def test_independent_control_counts(split, labels, empty, hits, without_withdrawals, all_reports):
    report = run("--check", "--split", split)
    assert report["pilot_shortcut_hits"] == 16
    assert report["labels"] == dict(zip(["abstain", "corroborated", "conflict"], labels, strict=True))
    controls = report["controls"]
    oracle = controls["rule_replay"]
    assert oracle["both"] == oracle["n"] == sum(labels)
    assert oracle["perfect_families"] == oracle["families"] == sum(labels) // 5
    assert oracle["empty_keys"] == controls["empty_abstention"]["both"] == empty
    assert controls["pilot_shortcut"]["both"] == hits
    assert controls["ignore_withdrawals"]["both"] == without_withdrawals
    assert controls["count_every_report"]["both"] == all_reports


def test_questions_share_the_same_board_and_splits_share_no_events():
    groups = []
    for split, expected in (("development", 30), ("reserved", 10)):
        prompts = run("--split", split, "--prompts")
        assert len(prompts) == expected * 5
        grouped = {}
        for value in prompts.values():
            packet = json.loads(value.splitlines()[-1])
            assert set(packet) == {"question", "records"}
            q = packet["question"]
            assert set(q) == {"event", "outcome", "alternative", "cutoff"}
            grouped.setdefault(q["event"], []).append((q["cutoff"], packet["records"]))
        assert len(grouped) == expected
        for board in grouped.values():
            assert len({cutoff for cutoff, _ in board}) == 5
            assert all(records == board[0][1] for _, records in board)
        groups.append(set(grouped))
    assert groups[0].isdisjoint(groups[1])


def test_submission_contract(tmp_path):
    cases = run("--prompts", "--split", "reserved")
    first, second = list(cases)[:2]
    path = tmp_path / "responses.json"
    path.write_text(json.dumps({
        first: '{"decision":"abstain","citations":["unknown"]}',
        second: '{"decision":"abstain","citations":["a","a"]}',
    }))
    result = run("--split", "reserved", "--responses", path)
    assert result["counts"]["invalid"] == 49
    assert result["counts"]["both"] == result["counts"]["citations"] == 0
    assert result["counts"]["unknown_ids"] == 1
    assert result["errors"][second]["invalid"]
    for raw in ('{"unexpected":"x"}', '{"x":1,"x":2}', '[]'):
        path.write_text(raw)
        with pytest.raises(subprocess.CalledProcessError):
            run("--responses", path)


def test_public_packet_replay_is_order_invariant_and_grades_only_explicit_origins(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    from benchmark_v2 import corpus, replay
    from cti_method.evidence import Evidence, EvidenceType
    from cti_method.grading import ceiling

    for case in corpus().values():
        packet = case["input"]
        records = packet["records"]
        reversed_packet = {**packet, "records": dict(reversed(records.items()))}
        result = json.loads(replay(reversed_packet))
        assert result == case["expected"]
        # Exercise only the documentary question of independent observations.
        # An origin is a dataset here. A conflict still requires analyst review.
        items, sources = [], []
        for ref in result["citations"]:
            row = records[ref]
            sources.append({"id": ref, "publisher": row["dataset"]})
            items.append(Evidence(ref, row["observation"], row["dataset"], EvidenceType.OPEN_SOURCE,
                                  source_id=ref, direct=True))
        expected = ("low", "moderate", "high")[min(len(items), 2)]
        assert ceiling(items, sources, mode="claim") == expected
        assert ceiling(items + items, sources, mode="claim") == expected
        assert ceiling(items, [], mode="claim") != "high"
