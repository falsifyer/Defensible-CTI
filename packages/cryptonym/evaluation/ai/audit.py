"""Audit decision and citation errors independently on the frozen pilot."""

import argparse
import json

from replicate import ROOT
from score import parse, read


def diagnose(case, text):
    """Report observable differences from the key without inferring model intent."""
    answer = parse(text)
    gold = parse(json.dumps(case["expected"]))
    if not answer or not gold:
        raise ValueError("Malformed answer or key")
    expected = set(gold["citations"])
    supplied = set(answer["citations"])
    records = case["records"]
    if not expected <= records.keys():
        raise ValueError("Key references an unknown record")
    return {
        "decision_match": answer["decision"] == gold["decision"],
        "citation_match": expected == supplied,
        "empty": not supplied,
        "missing": sorted(expected - supplied),
        "extra": sorted(supplied - expected),
        "unknown": sorted(supplied - records.keys()),
    }


def audit(cases, submissions):
    if not cases or not submissions:
        raise ValueError("Missing pilot data")
    results = {}
    for model, replies in sorted(submissions.items()):
        if not isinstance(replies, dict) or replies.keys() != cases.keys():
            raise ValueError(f"Incomplete or unexpected case set for {model}")
        rows = {k: diagnose(c, replies[k]) for k, c in cases.items()}
        counts = dict(both=0, decision_only=0, citations_only=0, neither=0)
        for row in rows.values():
            if row["decision_match"]:
                counts["both" if row["citation_match"] else "decision_only"] += 1
            else:
                counts["citations_only" if row["citation_match"] else "neither"] += 1
        results[model] = {
            "outcomes": counts,
            "empty_citations": sum(row["empty"] for row in rows.values()),
            "cases": rows,
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Include record IDs for every discrepancy")
    args = parser.parse_args()
    cases = read(ROOT / "cases.json")
    responses = read(ROOT / "responses.json")
    responses["Always abstain"] = dict.fromkeys(cases, '{"decision":"abstain","citations":[]}')
    results = audit(cases, responses)
    if args.json:
        print(json.dumps(results, indent=2))
        return
    print("Match against the pilot key (one run per case)")
    print(f"{'Configuration':<18} {'Both':>5} {'Decision only':>14} {'Citations only':>15} {'Neither':>8} | Empty")
    for model, result in results.items():
        both, decision, citations, neither = result["outcomes"].values()
        print(f"{model:<18} {both:5} {decision:14} {citations:15} {neither:8} | {result['empty_citations']}")
    print("Empty lists overlap the four outcomes. Key pending independent review.")


if __name__ == "__main__":
    main()
