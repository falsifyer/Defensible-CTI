"""Replay the three saved configurations. Standard library only, no network."""

from replicate import ROOT, evaluate, read


def summary():
    cases = read(ROOT / "cases.json")
    responses = read(ROOT / "responses.json")
    # Score the same fixed answer on every item without reading its records.
    responses["Always abstain"] = {key: '{"decision":"abstain","citations":[]}' for key in cases}
    rows = []
    for model, replies in sorted(responses.items(), key=lambda item: (item[0] == "Always abstain", item[0])):
        if replies.keys() != cases.keys():
            raise ValueError(f"Incomplete or unexpected case set for {model}")
        result = evaluate(cases, replies)["details"]
        if any(v["invalid"] for v in result.values()):
            raise ValueError(f"Unparseable response for {model}")
        rows.append(
            (model, len(result), sum(v["correct"] for v in result.values()), sum(v["exact"] for v in result.values()))
        )
    return rows


if __name__ == "__main__":
    print("Saved outputs | 4 synthetic dossiers x 4 variants each")
    print(f"{'Configuration':<20} {'Cases':>6} {'Decision':>10} {'Decision + exact evidence':>27}")
    for name, count, correct, exact in summary():
        print(f"{name:<20} {count:>6} {correct:>10} {exact:>27}")
    print("Exploratory pilot. The scoring key lacks independent review.")
