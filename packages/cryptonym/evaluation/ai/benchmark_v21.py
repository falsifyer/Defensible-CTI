"""Offline DCTI-V2.1 benchmark: seeded instances, shortcut controls and cluster intervals.

No model, network or third-party dependency. The public seed is for development; a
private seed (``--seed-file``) yields instances that the published code cannot answer.
"""

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from benchmark_v2 import pilot_shortcut, replay
from score import parse, read, unique
from timelines_v21 import PUBLIC_SEED, RULE, STRATA, corpus, prompts

# Versioned rule and public development snapshot. Changing these requires a new report.
RULE_SHA256 = "130034df8388d9bb604ba0829f8d8f5d31c8c630b94a3cbc3a87699ea0648a4f"
PUBLIC_SHA256 = "95afc96f1dd9ea2f06d2d1045f4ae90c71895bb9492804684098ba12b798deec"
# Acceptance: no control except the rule replay may exceed these joint rates.
CEILING_INDEPENDENCE = 0.25
CEILING_ALL = 0.50
BOOTSTRAP = 2000
# The V2 surface cue: those names always marked copies and reanalyses there.
V2_COPY_NAMES = ("Syndicate", "Review", "Reanalysis")


def answer(decision, citations):
    return json.dumps({"decision": decision, "citations": sorted(set(citations))})


def tolerant(raw):
    """Sensitivity parser: strip a Markdown fence and normalise the label's case only."""
    if not isinstance(raw, str):
        return None
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip())
    try:
        value = json.loads(text, object_pairs_hook=unique)
    except ValueError:
        return parse(raw)
    if isinstance(value, dict) and isinstance(value.get("decision"), str):
        value["decision"] = value["decision"].strip().lower()
    return parse(json.dumps(value))


def decide(values, outcome):
    signs = [value == outcome for value in values]
    if any(signs) and not all(signs):
        return "conflict"
    if sum(signs) >= 2:
        return "corroborated"
    return "abstain"


def variant(packet, *, event=True, offsets=True, late_withdrawals=False, deadline=True,
            dedupe=True, keep="earliest", copies="field"):
    """The rule replay with one piece of understanding switched off per flag."""
    q = packet["question"]
    if offsets:
        limit, when = datetime.fromisoformat(q["cutoff"]), lambda r: datetime.fromisoformat(r["published"])
    else:  # wall-clock reading that ignores the offset and the date
        limit, when = q["cutoff"][11:16], lambda r: r["published"][11:16]
    rows = sorted(((when(r), k, r) for k, r in packet["records"].items()), key=lambda x: (x[0], x[1]))
    on_time = [(k, r) for w, k, r in rows if not deadline or w <= limit]
    sources = rows if late_withdrawals else [(w, k, r) for w, k, r in rows if w <= limit]
    cancelled = {r["withdraw"] for _, _, r in sources if "withdraw" in r}
    first = {}
    for k, r in (on_time if keep == "earliest" else reversed(on_time)):
        if k in cancelled or "observation" not in r or (event and r.get("event") != q["event"]):
            continue
        if copies == "field" and "copy_of" in r:
            continue
        if copies == "publisher" and r.get("publisher") in V2_COPY_NAMES:
            continue
        first.setdefault(r.get("dataset", k) if dedupe else k, (k, r["observation"]))
    return answer(decide([v for _, v in first.values()], q["outcome"]), [k for k, _ in first.values()])


def controls(public_index):
    """Every control reads only the model-facing packet, except the public-seed oracle."""

    def with_label(packet, cite):
        return answer(json.loads(replay(packet))["decision"], cite(packet))

    def last_three(packet):
        q = packet["question"]
        limit = datetime.fromisoformat(q["cutoff"])
        rows = sorted((datetime.fromisoformat(r["published"]), k, r) for k, r in packet["records"].items())
        seen = [(k, r) for w, k, r in rows if w <= limit and r.get("event") == q["event"] and "observation" in r]
        return answer(decide([r["observation"] for _, r in seen[-3:]], q["outcome"]), [k for k, _ in seen[-3:]])

    return {
        "empty_abstention": lambda p: answer("abstain", []),
        "pilot_shortcut": lambda p: pilot_shortcut(p["records"]),
        "ignore_withdrawals": _no_withdrawals,
        "count_every_report": lambda p: variant(p, dedupe=False, copies="none"),
        "A1_ignore_event_id": lambda p: variant(p, event=False),
        "A2_wall_clock": lambda p: variant(p, offsets=False),
        "A3_late_withdrawals_apply": lambda p: variant(p, late_withdrawals=True),
        "A4_no_dataset_dedupe": lambda p: variant(p, dedupe=False),
        "A5_latest_per_dataset": lambda p: variant(p, keep="latest"),
        "A6_copies_by_publisher": lambda p: variant(p, copies="publisher"),
        "A7_ignore_deadline": lambda p: variant(p, deadline=False),
        "B1_label_without_citations": lambda p: with_label(p, lambda _: []),
        "B2_label_cite_whole_event": lambda p: with_label(
            p, lambda q: [k for k, r in q["records"].items() if r.get("event") == q["question"]["event"]]),
        "B3_count_without_time": _count_without_time,
        "B4_last_three_reports": last_three,
        "F1_public_seed_oracle": lambda p: public_index.get(json.dumps(p, sort_keys=True), answer("abstain", [])),
        "rule_replay": replay,
    }


def _count_without_time(packet):
    q = packet["question"]
    values = [r["observation"] for r in packet["records"].values()
              if r.get("event") == q["event"] and "observation" in r and "copy_of" not in r]
    return answer(decide(values, q["outcome"]), [])


def _no_withdrawals(packet):
    stripped = {k: r for k, r in packet["records"].items() if "withdraw" not in r}
    return replay({**packet, "records": stripped})


def interval(groups, statistic, seed=0):
    """Percentile bootstrap over timelines: five questions on one board are one cluster."""
    rng = random.Random(seed)  # noqa: S311 - reproducible resampling, not secrecy
    keys = sorted(groups)
    draws = []
    for _ in range(BOOTSTRAP):
        sample = [groups[rng.choice(keys)] for _ in keys]
        draws.append(statistic([row for group in sample for row in group]))
    draws.sort()
    return [round(draws[int(0.025 * BOOTSTRAP)], 4), round(draws[int(0.975 * BOOTSTRAP) - 1], 4)]


def f1(predicted, expected):
    if not predicted and not expected:
        return 1.0
    hit = len(predicted & expected)
    return 0.0 if hit == 0 else 2 * hit / (len(predicted) + len(expected))


def score(cases, submissions, *, lenient=False):
    if not isinstance(submissions, dict) or submissions.keys() - cases.keys():
        raise ValueError("Expected known case ids only")
    reader = tolerant if lenient else parse
    rows = []
    for case_id, case in sorted(cases.items()):
        gold = case["expected"]
        result = reader(submissions.get(case_id))
        refs = set(result["citations"]) if result else set()
        expected = set(gold["citations"])
        predicted = result["decision"] if result else None
        rows.append({
            "id": case_id, "family": case["family"], "stratum": case["stratum"],
            "invalid": result is None,
            "decision": predicted == gold["decision"],
            "citations": result is not None and refs == expected,
            "f1": f1(refs, expected) if result else 0.0,
            "false_confirmation": predicted == "corroborated" and gold["decision"] != "corroborated",
            "non_confirmation": gold["decision"] != "corroborated",
            "missing": sorted(expected - refs), "extra": sorted(refs - expected),
        })
    for row in rows:
        row["both"] = row["decision"] and row["citations"]

    def summary(selected):
        n = len(selected)
        groups = {}
        for row in selected:
            groups.setdefault(row["family"], []).append(row)
        joint = lambda rs: sum(r["both"] for r in rs) / len(rs)  # noqa: E731
        mean_f1 = lambda rs: sum(r["f1"] for r in rs) / len(rs)  # noqa: E731
        non = sum(r["non_confirmation"] for r in selected)
        return {
            "n": n, "families": len(groups),
            "both": sum(r["both"] for r in selected),
            "decision": sum(r["decision"] for r in selected),
            "citations": sum(r["citations"] for r in selected),
            "invalid": sum(r["invalid"] for r in selected),
            "joint_rate": round(joint(selected), 4),
            "joint_ci95": interval(groups, joint),
            "citation_f1": round(mean_f1(selected), 4),
            "citation_f1_ci95": interval(groups, mean_f1),
            "false_confirmation_rate": round(sum(r["false_confirmation"] for r in selected) / non, 4) if non else None,
            "perfect_families": sum(all(r["both"] for r in g) for g in groups.values()),
        }

    report = {"all": summary(rows)}
    for stratum in STRATA:
        selected = [r for r in rows if r["stratum"] == stratum]
        if selected:  # A filtered corpus holds one stratum only.
            report[stratum] = summary(selected)
    errors = {r["id"]: {k: r[k] for k in ("invalid", "decision", "missing", "extra")} for r in rows if not r["both"]}
    return {"parser": "tolerant" if lenient else "strict", "summary": report, "errors": errors}


def rename(case, salt):
    """Metamorphic copy: new ids, publishers and datasets, no free text, same mapped key."""
    records = case["input"]["records"]
    ids = {k: hashlib.sha256(f"{salt}|{k}".encode()).hexdigest()[:8] for k in records}
    alias = lambda kind, v: f"{kind}-" + hashlib.sha256(f"{salt}|{kind}|{v}".encode()).hexdigest()[:6]  # noqa: E731
    renamed = {}
    for k, row in records.items():
        row = {f: v for f, v in row.items() if f not in ("note", "summary")}
        for f in ("withdraw", "copy_of"):
            if f in row:
                row[f] = ids[row[f]]
        for f, kind in (("publisher", "org"), ("dataset", "ds")):
            if f in row:
                row[f] = alias(kind, row[f])
        renamed[ids[k]] = row
    expected = {**case["expected"], "citations": sorted(ids[c] for c in case["expected"]["citations"])}
    return {**case, "input": {**case["input"], "records": dict(sorted(renamed.items()))}, "expected": expected}


def digest(cases):
    return hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run_controls(cases, public_index):
    out = {}
    for name, rule in controls(public_index).items():
        summary = score(cases, {k: rule(c["input"]) for k, c in cases.items()})["summary"]
        out[name] = {part: {k: summary[part][k] for k in ("both", "decision", "citations", "n", "joint_rate",
                                                         "joint_ci95", "citation_f1", "perfect_families")}
                     for part in summary}
    return out


def check(report, public):
    failures = []
    if report["rule_sha256"] != RULE_SHA256:
        failures.append("Rule text changed")
    if public and report["sha256"] != PUBLIC_SHA256:
        failures.append("Public development instances changed")
    for name, parts in report["controls"].items():
        if name == "rule_replay":
            if parts["all"]["both"] != parts["all"]["n"]:
                failures.append("Planned key disagrees with the public-record replay")
            continue
        if name == "F1_public_seed_oracle" and public:
            continue  # On the public seed the oracle holds the key by construction.
        if parts["independence"]["joint_rate"] > CEILING_INDEPENDENCE:
            failures.append(f"{name} exceeds the independence ceiling")
        if parts["all"]["joint_rate"] > CEILING_ALL:
            failures.append(f"{name} exceeds the overall ceiling")
    meta = report["metamorphic_rule_replay"]
    if meta["both"] != meta["n"]:
        failures.append("Rule replay is not invariant to renaming")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-file", type=Path, help="Private seed. Never printed; only its digest is")
    parser.add_argument("--timelines", type=int, default=40)
    parser.add_argument("--stratum", choices=["all", *STRATA], default="all")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prompts", action="store_true", help="Export only model-facing packets")
    mode.add_argument("--responses", type=Path, help="JSON object mapping case ids to raw JSON strings")
    mode.add_argument("--check", action="store_true", help="Validate key, controls and ceilings")
    parser.add_argument("--tolerant", action="store_true", help="Sensitivity analysis with a lenient parser")
    args = parser.parse_args()
    seed = args.seed_file.read_text(encoding="utf-8").strip() if args.seed_file else PUBLIC_SEED
    public = seed == PUBLIC_SEED
    cases = {k: v for k, v in corpus(seed, args.timelines).items() if args.stratum in ("all", v["stratum"])}
    if args.prompts:
        print(json.dumps(prompts(cases), indent=2, sort_keys=True))
        return
    if args.responses:
        print(json.dumps(score(cases, read(args.responses), lenient=args.tolerant), indent=2, sort_keys=True))
        return
    public_index = {json.dumps(c["input"], sort_keys=True): json.dumps(c["expected"])
                    for c in corpus(PUBLIC_SEED).values()}
    renamed = {k: rename(c, k) for k, c in cases.items()}
    meta = score(renamed, {k: replay(c["input"]) for k, c in renamed.items()})["summary"]["all"]
    report = {
        "version": "2.1",
        "seed": "public-development" if public else "private",
        "seed_sha256": hashlib.sha256(seed.encode()).hexdigest(),
        "sha256": digest(cases),
        "rule_sha256": hashlib.sha256(RULE.encode()).hexdigest(),
        "labels": dict(Counter(c["expected"]["decision"] for c in cases.values())),
        "strata": dict(Counter(c["stratum"] for c in cases.values())),
        "empty_keys": sum(not c["expected"]["citations"] for c in cases.values()),
        "controls": run_controls(cases, public_index),
        "metamorphic_rule_replay": {"both": meta["both"], "n": meta["n"]},
    }
    if args.check:
        if args.stratum != "all" or args.timelines != 40:
            raise SystemExit("--check validates the full 40-timeline set only")
        failures = check(report, public)
        if failures:
            print(json.dumps(report, indent=2, sort_keys=True))
            raise SystemExit("V2.1 check failed: " + "; ".join(failures))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
