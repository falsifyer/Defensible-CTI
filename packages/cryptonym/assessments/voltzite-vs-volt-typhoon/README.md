# VOLTZITE vs Volt Typhoon

Worked example: a single adjudication encoded as data, re-derived by the engine.

```bash
cryptonym assess assessments/voltzite-vs-volt-typhoon/assessment.json
cryptonym render assessments/voltzite-vs-volt-typhoon/assessment.json
```

Adapted from the open-source ACH assessment published at
[martineliseo.es](https://martineliseo.es/ach-voltzite-volt-typhoon/). The evidence
matrix is illustrative of the method, not a live intelligence product.

## Result

The engine makes no single call: `distinct_but_overlapping` and `brokered_shared_access`
are tied, and the ceiling is `moderate`. `same_actor` is behind both,
because independent voices contradict it and no diagnostic item supports it.

The dossier declares `same_actor` as a roughly even chance at `low` confidence, below the
ceiling. That is the author's judgement, aligned in 1.1.0 with version 2.1 of the published
article; the engine checks only that the confidence does not exceed the ceiling. The article
treats identity and access as two separate questions. This dossier still tests them together.

## Why it is a tie

The ranking looks for contradictions, not for the hypothesis with the most support. No item
in the matrix contradicts either tied hypothesis, so both score zero.

- **E7**, the only diagnostic item, says SYLVANITE hands footholds to VOLTZITE. It is
  consistent with both hypotheses, so it counts against `same_actor` only.
- **E2 and E4** are the only items that treat the two differently: consistent with
  `distinct_but_overlapping`, neutral for `brokered_shared_access`. Neutral is not a
  contradiction, so they do not move the score.
- The two can also both be true. One describes who the actors are, the other how access was
  obtained.

A tie means the evidence does not separate them. It does not mean they are equally likely.
Breaking it needs evidence that contradicts one of the two, for example public reporting
that VOLTZITE obtained the same accesses without a handoff. Changing weights or matrix
values to force a winner would not be evidence.

## Sources and independence

Origins were checked against the publications on 2026-12-29.

| Source | Origin | Items |
|---|---|---|
| Dragos, 2026 Year in Review | Own incident response for the SYLVANITE handoff | E1, E2, E7, E8, E9 |
| CISA AA24-038A | Agencies' incident response; origin of the alias list unknown | E3, E5, E6, E10 |
| MITRE ATT&CK G1017 | Derived: cites CISA for the Voltzite name and Dragos for SYLVANITE | E4 |
| Unit 42, Insidious Taurus brief | Unknown for the alias list | none on its own (co-cited in E9) |

The format allows one `source_id` per item, while E5, E6, E7 and E9 cite several sources.
Their `source` text is unchanged and `source_id` names one of them: Dragos for E7, because
MITRE cites Dragos for that sentence; Dragos for E9, because the overlap wording is its own;
CISA for E5 and E6, the first source cited. Assigning E9 to any other cited source, or to
none, leaves the tie and the ceiling as they are.

Registering the sources changed one number: contradictions of `same_actor` fell from 4
voices (score 2.0) to 2 voices (score 1.0), because three items resting on Dragos now count
once. The tie and the ceiling did not change. The ceiling stays at `moderate` because E7 has
one origin. Counting MITRE as a second, independent voice for it would raise the ceiling to
`high`, and the publication does not support that.

The ranking does not read `derived_from`; only the ceiling does. MITRE (E4) therefore still
counts as a separate voice against `same_actor`.

## Open questions

Origins the publications do not state:

1. Where did CISA take the Voltzite alias in AA24-038A from?
2. Where did Unit 42 take it from: AA24-038A or its own tracking?
3. What does the overlap that Dragos reports between VOLTZITE and Volt Typhoon rest on?

Version 1.0.2 reworded two statements that did not match the pages checked: **E1** now quotes
"technical overlaps", and **E4** no longer says that MITRE marks associated groups as
weaker than "same actor", because the G1017 page has no such caveat. Their matrix values
are unchanged, which leaves one for the author to review:

- **E4** is still marked inconsistent with `same_actor`, although the G1017 page describes
  Volt Typhoon as also tracked as VOLTZITE. That wording also bears on **E9**.
