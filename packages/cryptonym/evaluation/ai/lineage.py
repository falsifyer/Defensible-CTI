"""Revisión estructural opcional con procedencia aportada por quien recopila los datos."""

from guard import review
from score import parse


def inspect_sources(records, origins, raw):
    reasons = review(records, raw)
    if reasons:
        return reasons
    refs = parse(raw)["citations"]
    if any(not isinstance(origins.get(k), str) or not origins[k].strip() for k in refs):
        return ["unresolved_origin"]
    if len({origins[k] for k in refs}) < len(refs):
        return ["reused_origin"]
    return []
