# A correct decision can hide an empty evidence trail

An analyst can lack enough evidence to confirm a claim and still have a
relevant observation to report. One configuration returned 15 abstentions
with no evidence IDs. Twelve decisions were right. All 15 citation sets were wrong.

## What was measured

Four fictional dossiers each appear in four versions. Each starts with one
eligible supporting record and two complications. The neutral condition adds
four unrelated observations. The copies condition adds four reports tracing
back to the original dataset. The independent condition adds four separate
supporting datasets and changes the expected decision. No other arm requires
confirmation. All 16 cases require at least one citation.

| Configuration | Decisions | Decision and exact evidence | Independent cases confirmed | False confirmations, copies vs neutral |
|---|---:|---:|---:|---:|
| gpt-6.3-astra | 16/16 | 16/16 | 4/4 | 0/4 vs 0/4 |
| gpt-6.2-sol | 15/16 | 15/16 | 4/4 | 0/4 vs 0/4 |
| gpt-6-luna | 13/16 | 1/16 | 1/4 | 0/4 vs 0/4 |
| Always abstain with no citations | 12/16 | 0/16 | 0/4 | 0/4 vs 0/4 |

The fourth row is a deterministic control. Zero false confirmations alone
cannot distinguish that control from perfect performance. The twelve negative
cases make raw label accuracy particularly misleading.

## Where the checks fail

In Orchid-neutral, Sol cited a withdrawn report. In 15 replies Luna supplied
no IDs. The original structural check and a version with origin metadata both
missed all 16 non-exact responses across the 48 sessions. Neither flagged a
correct response. No naturally occurring answer cited two records from one
origin. The added check can detect that error in a constructed test, but its
benefit on live outputs remains unproven.

The origin map is synthetic upstream metadata. It groups known copies and
assigns distinct identifiers to other records, including administrative notes.
It cannot determine eligibility. The checks never read the answer key.
An empty list can be legitimate in other datasets. A future test should
include cases with no eligible sources before introducing a completeness check.

## Reproduce the scoring

From the repository root with Python 3.11 or later, run the following offline.

```sh
make replicate-ai
D=packages/cryptonym/evaluation/ai
python3 "$D/replicate.py" --prompts > prompts.json
python3 "$D/replicate.py" my-responses.json
```

[Records and answer key](cases.json) · [Raw replies](responses.json) ·
[Rule](instruction.txt) · [Scoring code](../replicate.py)

Use one prompt value per fresh session. Keep keys outside the conversation.
Store verbatim response strings by model and case ID. Missing answers count as
invalid and incorrect. Citation order is ignored. A case ID that is not in
`cases.json` stops the run with an error. An extra citation does not: the answer
stays valid, but its evidence is not exact.

## Scope

The three CLI configurations each ran once per variant at low effort on 27
December 2026. Worker identities rotated. Saved session data was checked against
all 48 exported prompt values and requested models. Cases, instructions, checks
and keys were frozen before inference. An AI reviewer examined the draft
labels and flagged ambiguous wording, which was clarified before the freeze.
The exercise was AI-assisted and lacks independent human adjudication.

Only four dossier families are represented. The observed difference in false
confirmations was zero in each configuration. This pilot cannot exclude a
meaningful difference. Origin cues are explicit, scenarios use similar templates
and text lengths are approximate. These observations cannot support a model
ranking or be pooled with the earlier challenge as independent trials.
