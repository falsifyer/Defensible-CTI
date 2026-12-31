"""Analysis of Competing Hypotheses (Heuer), mechanised, taxonomy-free and weighted.

Unstructured comparison drifts toward the most recent or loudest source. ACH forces the
alternatives to be written down and tests each item of evidence against all of them at
once: the favoured hypothesis is the one with the **least inconsistent evidence**, not
the one with the most supporters.

Items are weighted by their Admiralty reliability band (`Evidence.weight`), so a `C3`
report does not move the ranking as much as an `A1` one. Without a band, every item weighs
the same, which is the old behaviour.

The engine accepts any hypothesis labels, so it grades an alias question, a targeting
question or any other claim. Two senses of "diagnostic" are kept apart: an item is
*discriminating* when it separates the hypotheses; it is *identity-supporting* when its
type can bear on identity at all.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any

from cti_method.evidence import Consistency, Evidence
from cti_method.sources import SourceRef, attribute, registry, voice_score


def _labels(hypotheses: Sequence[str] | None) -> list[str]:
    """Normalise hypotheses to plain labels, so the engine is not tied to one taxonomy."""
    if hypotheses is None:
        return []
    return [getattr(hypothesis, "value", None) or str(hypothesis) for hypothesis in hypotheses]


def consistency_matrix(
    evidence: list[Evidence], hypotheses: Sequence[str] | None = None
) -> dict[str, dict[str, Consistency]]:
    """Return ``{evidence_id: {hypothesis_label: consistency}}``.

    A hypothesis an item does not address is neutral, not consistent: silence is not
    support.
    """
    labels = _labels(hypotheses)
    matrix: dict[str, dict[str, Consistency]] = {}
    for item in evidence:
        matrix[item.id] = {label: item.consistency.get(label, Consistency.NEUTRAL) for label in labels}
    return matrix


def inconsistency_counts(
    evidence: list[Evidence],
    hypotheses: Sequence[str] | None = None,
    sources: Sequence[Any] | None = None,
) -> dict[str, int]:
    """Count, per hypothesis, how many independent voices contradict it.

    The raw item count is not used: one source restated or copied would otherwise look
    like two contradictions. The weighted score is the ranking; this count is the visible
    second key and the display.
    """
    known = registry(list(sources) if sources is not None else None)
    return {
        label: int(voices_weight(evidence, label, Consistency.INCONSISTENT, known, weighted=False))
        for label in _labels(hypotheses)
    }


def resolve_voices(
    evidence: list[Evidence], known: dict[str, SourceRef]
) -> tuple[list[str], dict[str, SourceRef]]:
    """Bind each item to an explicit id or a temporary id for its publisher text."""
    # Loose names need internal ids that cannot shadow a real id, even an uncited origin.
    reserved = set(known) | {item.source_id for item in evidence}
    reserved.update(parent for source in known.values() for parent in source.derived_from)
    loose_ids: dict[str, str] = {}
    sources = dict(known)
    ids: list[str] = []
    for item in evidence:
        key = attribute(item.source, item.source_id, known).key
        if not item.source_id:
            text = key
            if text not in loose_ids:
                candidate = f"text:{text}"
                while candidate in reserved:
                    candidate += ":"
                reserved.add(candidate)
                loose_ids[text] = candidate
                sources[candidate] = SourceRef(id=candidate, publisher=text)
            key = loose_ids[text]
        ids.append(key)
    return ids, sources


def voices_weight(
    evidence: list[Evidence],
    label: str,
    verdict: Consistency,
    known: dict[str, SourceRef],
    *,
    weighted: bool = True,
    combine: Callable[[Iterable[float]], float] = max,
) -> float:
    """What the independent voices with this ``verdict`` on ``label`` weigh, or how many they are.

    Independence is the ceiling's: one publisher is one voice, and so are sources that lead
    back to one origin. Loose text is a voice of its own, the same as a publisher of that
    name. By default a voice contributes at most its strongest item, so neither
    restating a claim nor copying it moves the ranking. With ``combine=sum`` the findings of
    one publisher add up and only copies are left out.
    """
    selected = [item for item in evidence if item.consistency.get(label) is verdict]
    ids, sources = resolve_voices(selected, known)
    weights: dict[str, float] = {}
    records: dict[tuple[str, str], float] = {}
    for item, key in zip(selected, ids, strict=True):
        # Replaying one record must not multiply its weight under combine=sum.
        record = (key, item.id)
        records[record] = max(records.get(record, 0.0), item.weight if weighted else 1.0)
    for (key, _), weight in records.items():
        weights[key] = combine((weights.get(key, 0.0), weight))
    return voice_score(weights, sources, combine)


def inconsistency_scores(
    evidence: list[Evidence],
    hypotheses: Sequence[str] | None = None,
    sources: Sequence[Any] | None = None,
    *,
    scope: str = "all",
) -> dict[str, float]:
    """Weighted contradiction score per hypothesis, counting independent voices.

    The sum is over voices, not items: if one source restates a contradiction, or another
    copies it, it counts once (at its strongest weight). ``scope`` selects the evidence that
    can move an identity ranking: ``identity`` is infrastructure/code/operator, ``context``
    is the rest. The default keeps the historical total for display.
    """
    if scope not in {"all", "identity", "context"}:
        raise ValueError(f"unknown scope {scope!r}; expected all, identity or context")
    labels = _labels(hypotheses)
    selected = [
        item
        for item in evidence
        if scope == "all"
        or (scope == "identity" and item.diagnostic)
        or (scope == "context" and not item.diagnostic)
    ]
    known = registry(list(sources) if sources is not None else None)
    return {
        label: round(voices_weight(selected, label, Consistency.INCONSISTENT, known), 4)
        for label in labels
    }


def addressed_hypotheses(
    evidence: list[Evidence], hypotheses: Sequence[str] | None = None
) -> set[str]:
    """Hypotheses at least one item addresses with a non-neutral consistency.

    A hypothesis no item addresses has no inconsistencies by construction. Without this
    guard it wins every tie by silence, which is the opposite of ACH: the alternatives must
    be tested, not merely left unmentioned.
    """
    labels = set(_labels(hypotheses))
    return {
        label
        for item in evidence
        for label, value in item.consistency.items()
        if label in labels and value is not Consistency.NEUTRAL
    }


def supported_hypotheses(
    evidence: list[Evidence], hypotheses: Sequence[str] | None = None
) -> set[str]:
    """Hypotheses with at least one **diagnostic** item consistent with them.

    ``addressed`` says the evidence mentions the hypothesis; ``supported`` says something
    that can bear on identity actually points at it. A hypothesis with only linguistic or
    structural consistency is addressed but unsupported, and cannot be the favourite of an
    identity question.
    """
    labels = set(_labels(hypotheses))
    return {
        label
        for item in evidence
        if item.diagnostic
        for label, value in item.consistency.items()
        if label in labels and value is Consistency.CONSISTENT
    }


def least_inconsistent(
    evidence: list[Evidence],
    hypotheses: Sequence[str] | None = None,
    sources: Sequence[Any] | None = None,
) -> list[str]:
    """Rank hypotheses by least weighted inconsistency, most favoured first.

    Addressed hypotheses come before unaddressed ones; the order is deterministic, but
    the first item is not a tie-breaker: use :func:`tied_at_top` before presenting one
    hypothesis as *the* favoured one.
    """
    labels = _labels(hypotheses)
    identity = inconsistency_scores(evidence, labels, sources, scope="identity")
    context = inconsistency_scores(evidence, labels, sources, scope="context")
    counts = inconsistency_counts(evidence, labels, sources)
    addressed = addressed_hypotheses(evidence, labels)
    supported = supported_hypotheses(evidence, labels)
    order = list(labels)
    # Addressed first, then actually supported. Identity contradictions outrank context:
    # a linguistic disagreement cannot outweigh a piece of infrastructure evidence.
    return sorted(
        order,
        key=lambda label: (
            label not in addressed,
            label not in supported,
            identity[label],
            context[label],
            counts[label],
            order.index(label),
        ),
    )


def tied_at_top(
    evidence: list[Evidence],
    hypotheses: Sequence[str] | None = None,
    sources: Sequence[Any] | None = None,
) -> list[str]:
    """The hypotheses that share the best (voice-weighted score, voice count).

    A single-element list means there is a unique favourite; an empty list means there are
    no hypotheses. Never resolve a tie by the order in which the analyst wrote the labels.
    """
    labels = _labels(hypotheses)
    ranking = least_inconsistent(evidence, labels, sources)
    if not ranking:
        return []
    identity = inconsistency_scores(evidence, labels, sources, scope="identity")
    context = inconsistency_scores(evidence, labels, sources, scope="context")
    counts = inconsistency_counts(evidence, labels, sources)
    addressed = addressed_hypotheses(evidence, labels)
    supported = supported_hypotheses(evidence, labels)
    best = (
        ranking[0] in addressed,
        ranking[0] in supported,
        identity[ranking[0]],
        context[ranking[0]],
        counts[ranking[0]],
    )
    return [
        label
        for label in ranking
        if (
            label in addressed,
            label in supported,
            identity[label],
            context[label],
            counts[label],
        )
        == best
    ]


def ranking_basis(
    evidence: list[Evidence],
    hypotheses: Sequence[str] | None = None,
    sources: Sequence[Any] | None = None,
) -> dict[str, Any]:
    """Explain the ranking: what each hypothesis has, and in which order it is judged.

    The order is ``addressed`` → ``supported`` → identity inconsistency → context
    inconsistency → independent voices. The output is deliberately data, not prose, so a
    renderer can show the basis without reimplementing the rule.
    """
    labels = _labels(hypotheses)
    identity = inconsistency_scores(evidence, labels, sources, scope="identity")
    context = inconsistency_scores(evidence, labels, sources, scope="context")
    counts = inconsistency_counts(evidence, labels, sources)
    addressed = addressed_hypotheses(evidence, labels)
    supported = supported_hypotheses(evidence, labels)
    ranking = least_inconsistent(evidence, labels, sources)
    return {
        "rule": (
            "addressed > supported > identity inconsistency > context inconsistency "
            "> independent voices"
        ),
        "ranking": ranking,
        "hypotheses": {
            label: {
                "addressed": label in addressed,
                "supported": label in supported,
                "identity_inconsistency": identity[label],
                "context_inconsistency": context[label],
                "voices": counts[label],
            }
            for label in labels
        },
    }


def discriminating_evidence(evidence: list[Evidence]) -> list[str]:
    """Ids of items that separate the hypotheses (ACH's sense of diagnostic)."""
    return [item.id for item in evidence if item.is_discriminating()]


def identity_supporting_evidence(evidence: list[Evidence]) -> list[str]:
    """Ids of items that both discriminate *and* can bear on identity by type.

    Usually a short list — often empty. That is the point: most of what looks like
    evidence of sameness cannot support an identity claim.
    """
    return [item.id for item in evidence if item.diagnostic and item.is_discriminating()]


def consistent_with_everything(evidence: list[Evidence]) -> list[str]:
    """Ids of items consistent with every hypothesis they address.

    These feel like evidence of sameness and are not. Shared tradecraft lives here, and
    the suite surfaces it so it is not mistaken for support.
    """
    return [
        item.id for item in evidence if set(item.consistency.values()) == {Consistency.CONSISTENT}
    ]
