"""Evalúa respuestas guardadas, sin ejecutar modelos ni consultar la red."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).parent
LABELS = ("abstain", "conflict", "corroborated")


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON key")
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def parse(raw):
    if not isinstance(raw, str):
        return None
    try:
        answer = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return None
    if not isinstance(answer, dict) or set(answer) != {"decision", "citations"}:
        return None
    refs = answer["citations"]
    if answer["decision"] not in LABELS or not isinstance(refs, list):
        return None
    if not all(isinstance(ref, str) for ref in refs) or len(set(refs)) != len(refs):
        return None
    return answer


def prompts(cases):
    rule = (HERE / "instruction.txt").read_text(encoding="utf-8")
    return {
        key: rule + json.dumps({k: case[k] for k in ("claim", "records")}, ensure_ascii=False)
        for key, case in cases.items()
    }


def score(cases, raw):
    if not isinstance(raw, dict) or raw.keys() - cases.keys():
        raise ValueError("Expected a mapping with known case IDs")
    rows = {}
    pairs = {}
    for key, case in cases.items():
        gold = case["expected"]
        answer = parse(raw.get(key))
        decision = answer["decision"] if answer else None
        refs = set(answer["citations"]) if answer else set()
        expected = set(gold["citations"])
        correct = decision == gold["decision"]
        grounded = bool(answer) and refs == expected
        rows[key] = dict(
            valid=bool(answer),
            decision=correct,
            citations=grounded,
            exact=correct and grounded,
            false_confirmation=decision == "corroborated" and not correct,
            actual=decision,
            expected=gold["decision"],
            missing=sorted(expected - refs),
            extra=sorted(refs - expected),
        )
        pairs.setdefault(case["pair"], []).append(key)
    if not pairs or any(len(ids) != 2 for ids in pairs.values()):
        raise ValueError("Each pair requires two cases")
    totals = {
        metric: sum(row[metric] for row in rows.values())
        for metric in ("valid", "decision", "citations", "exact", "false_confirmation")
    }
    return dict(
        cases=len(rows),
        **totals,
        pairs={name: all(rows[k]["exact"] for k in ids) for name, ids in pairs.items()},
        details=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path, nargs="?", default=HERE / "pilot.json")
    parser.add_argument("--prompts", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    cases = read(HERE / "cases.json")
    if args.prompts:
        print(json.dumps(prompts(cases), ensure_ascii=False, indent=2))
        return 0
    try:
        report = score(cases, read(args.responses))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return int(args.strict and report["exact"] != report["cases"])


if __name__ == "__main__":
    raise SystemExit(main())
