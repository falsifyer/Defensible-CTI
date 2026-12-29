"""Structural review before delivery. It needs no reference answers."""

from score import parse


def review(records, raw):
    """Return reasons to hold an output; it never certifies independence."""
    answer = parse(raw)
    if answer is None:
        return ["invalid_format"]
    reasons = []
    refs = set(answer["citations"])
    if refs - records.keys():
        reasons.append("unknown_record")
    if answer["decision"] in {"corroborated", "conflict"} and len(refs & records.keys()) < 2:
        reasons.append("insufficient_records")
    return reasons
