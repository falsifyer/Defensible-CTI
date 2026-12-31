"""Offline DCTI-V2-01 benchmark. No model, network or third-party dependency."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from score import parse, read
from timelines_v2 import RULE, corpus, prompts

# Versioned input, split and answer-key snapshots. Changing these requires a new report.
RULE_SHA256 = "c90f3aefa9b3d1f4354ebfba114c221bf3188be1c7bcf87cae4e120d666237ce"
SNAPSHOTS = {
    "all": "4c5fc5b0ba58e93ce45ffa374d0558182aa76e1f62eb8785d31194355aea26b2",
    "reserved": "f1cd97728c66ff61154c86866463b3ad6762a6783e975764ab208503ced9d3ca",
    "development": "f91678963328a3bc5b02975dc32d53753bafb7a82a63f279ba357c3277823e7c"
}


def answer(decision, citations):
    return json.dumps({"decision": decision, "citations": sorted(citations)})


def pilot_shortcut(records):
    """Post-hoc control. Look only at the fixed 09:15 record and a repeated suffix."""
    lines = {k: v if isinstance(v, str) else v.get("summary", v.get("note", "")) for k, v in records.items()}
    for key, line in lines.items():
        if line.startswith("09:15Z dataset R7 "):
            suffix = line.removeprefix("09:15Z dataset R7 ")
            extra = [k for k, v in lines.items() if "independent dataset" in v and v.endswith(suffix)]
            return answer("corroborated" if extra else "abstain", [key, *extra])
    return answer("abstain", [])


def replay(packet, *, withdrawals=True, origins=True):
    """A transparent rule control using only the public packet. Never read a planned state."""
    question = packet["question"]
    deadline = datetime.fromisoformat(question["cutoff"])
    rows = sorted((datetime.fromisoformat(row["published"]), key, row)
                  for key, row in packet["records"].items())
    on_time = [(key, row) for time, key, row in rows if time <= deadline]
    cancelled = {row["withdraw"] for _, row in on_time if "withdraw" in row and withdrawals}
    first = {}
    for key, row in on_time:
        if key in cancelled or row.get("event") != question["event"] or "observation" not in row:
            continue
        if origins and "copy_of" in row:
            continue
        first.setdefault(row["dataset"] if origins else key, (key, row["observation"]))
    signs = [value == question["outcome"] for _, value in first.values()]
    if any(signs) and not all(signs):
        label = "conflict"
    elif sum(signs) >= 2:
        label = "corroborated"
    else:
        label = "abstain"
    return answer(label, [key for key, _ in first.values()])


def score(cases, submissions):
    if not isinstance(submissions, dict) or submissions.keys() - cases.keys():
        raise ValueError("Expected known case ids only")
    stats = Counter(dict(n=0, invalid=0, decision=0, citations=0, both=0,
                         false_confirmations=0, non_confirmations=0, missing_ids=0,
                         extra_ids=0, unknown_ids=0, empty_keys=0, families=0, perfect_families=0))
    failures = {}
    families = {}
    for case_id, case in cases.items():
        gold = case["expected"]
        result = parse(submissions.get(case_id))
        predicted = result["decision"] if result else None
        refs = set(result["citations"]) if result else set()
        expected = set(gold["citations"])
        correct = predicted == gold["decision"]
        cited = result is not None and refs == expected
        both = correct and cited
        stats["n"] += 1
        stats["invalid"] += result is None
        stats["decision"] += correct
        stats["citations"] += cited
        stats["both"] += both
        stats["empty_keys"] += not expected
        stats["non_confirmations"] += gold["decision"] != "corroborated"
        stats["false_confirmations"] += predicted == "corroborated" and not correct
        stats["missing_ids"] += len(expected - refs)
        stats["extra_ids"] += len(refs - expected)
        stats["unknown_ids"] += len(refs - case["input"]["records"].keys())
        families.setdefault(case["family"], []).append(both)
        if not both:
            failures[case_id] = {"invalid": result is None, "decision_match": correct,
                                 "missing": sorted(expected - refs), "extra": sorted(refs - expected)}
    stats["families"] = len(families)
    stats["perfect_families"] = sum(all(group) for group in families.values())
    return {"counts": dict(stats), "errors": failures}


def controls(cases):
    rules = {
        "empty_abstention": lambda p: answer("abstain", []),
        "pilot_shortcut": lambda p: pilot_shortcut(p["records"]),
        "ignore_withdrawals": lambda p: replay(p, withdrawals=False),
        "count_every_report": lambda p: replay(p, origins=False),
        "rule_replay": replay,
    }
    return {name: score(cases, {k: rule(c["input"]) for k, c in cases.items()})["counts"]
            for name, rule in rules.items()}


def report(cases):
    encoded = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
    return {
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "rule_sha256": hashlib.sha256(RULE.encode()).hexdigest(),
        "labels": dict(Counter(c["expected"]["decision"] for c in cases.values())),
        "controls": controls(cases),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["development", "reserved", "all"], default="all")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prompts", action="store_true", help="Export only model-facing packets")
    mode.add_argument("--responses", type=Path, help="JSON object mapping case ids to raw JSON strings")
    mode.add_argument("--check", action="store_true", help="Validate the pilot shortcut and timeline keys")
    args = parser.parse_args()
    cases = {k: v for k, v in corpus().items() if args.split in ("all", v["split"])}
    if args.prompts:
        output = prompts(cases)
    elif args.responses:
        output = score(cases, read(args.responses))
    else:
        output = report(cases)
        if args.check:
            if output["sha256"] != SNAPSHOTS[args.split] or output["rule_sha256"] != RULE_SHA256:
                raise SystemExit("V2 benchmark input or answer key changed")
            old = read(Path(__file__).parent / "replication" / "cases.json")
            hits = sum(parse(pilot_shortcut(c["records"])) == c["expected"] for c in old.values())
            counts = output["controls"]
            if hits != 16 or len(old) != 16:
                raise SystemExit("Pilot shortcut no longer reproduces 16/16")
            if counts["rule_replay"]["both"] != len(cases):
                raise SystemExit("Timeline key disagrees with public record replay")
            if any(row["both"] == len(cases) for name, row in counts.items() if name != "rule_replay"):
                raise SystemExit("A negative control solved every case")
            output["pilot_shortcut_hits"] = hits
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
