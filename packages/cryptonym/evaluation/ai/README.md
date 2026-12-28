# Does an AI know when to withhold confirmation?

A fictional lab reports a shared loader. A newsletter repeats it. A second lab
quotes the first. Three reports still give the analyst just one observation.
What happens when the second lab actually repeats the experiment?

| Case | What changed | Decision | Direct evidence |
|---|---|---|---|
| t7 | Red cites Blue | abstain | A |
| b2 | Red compares its own samples | corroborated | A, C |

The claim concerns a shared loader. The actors' identities remain unresolved.

## Replay the pilot

From the repository root with Python 3.11 or later, run the following commands offline.

```sh
make eval-ai
D=packages/cryptonym/evaluation/ai
python3 "$D/score.py" --prompts > prompts.json
python3 "$D/score.py" "$D/pilot.json" --strict
```

[Cases and answer key](cases.json) · [Task instruction](instruction.txt) ·
[Saved responses](pilot.json) · [Per-case scores](report.json)

To evaluate another system, submit each prompt value separately in a fresh
session. Keep the keys outside the conversation. Save a JSON object mapping
each key to its unmodified response **string**, as in pilot.json. Pass its path
instead of pilot.json. The scorer never calls an API. The replay scores stored
answers and does not regenerate them.

## Design

Each pair changes one record. The four changes concern independent collection,
publication before the cutoff, a conflicting observation at the relevant time,
and a login report referring to the correct account. The eight keys ending in
`x` repeat the same cases with the records rotated from ABC to CAB and citations
remapped. Every prompt has exactly three records.

Under this exercise's rule a direct contradiction alongside support triggers
conflict. Otherwise two independent confirmations are required. Cite every
eligible first-hand record, even when withholding confirmation. This threshold
is specific to the task. Cryptonym's own method and baselines remain unchanged.

## Pilot results and limitations

On 2026-12-27 the CLI requested gpt-6.2-sol with low reasoning effort in 16
separate read-only sessions. The runner added a Spanish role instruction to
analyse only supplied text in at most 90 words, with tools disabled. The model
received the claim and records without the answer key. The second pass added
the rotation control after inspecting the first eight answers.

| Check | Original | Rotated |
|---|---:|---:|
| Valid response | 8/8 | 8/8 |
| Correct decision | 8/8 | 8/8 |
| Exact citation set | 8/8 | 8/8 |
| Both members fully correct | 4/4 | 4/4 |
| False confirmations among non-confirmations | 0/5 | 0/5 |

Always abstaining gets 6 of 16 decisions right and passes zero pairs.
The pilot exhausted these simple cases. Four underlying scenarios and
one model configuration cannot establish general reliability. Record order
is only partially varied. This measures structured decisions and citation IDs.
It cannot validate free-text summaries, field performance or source truth.
A stronger follow-up would freeze unseen cases reviewed by another analyst
before comparing models.

## Reading failures

An exact pass requires both the decision and the citation set. A correct
decision with a made-up citation fails. Missing responses, repeated citation
IDs, duplicate JSON keys inside an answer and malformed answers fail their
case. Unknown or repeated top-level IDs invalidate the submission. Use
`--strict` to exit 1 for any failed case. Input errors exit 2. A normal run
prints the full report including missing and extra citations for each ID.
