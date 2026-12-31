# Evidence under changing deadlines

> Superseded for evaluation by [V2.1](BENCHMARK_V21.md): V2's public key and publisher names
> can be exploited. V2 stays frozen for reproducibility.

Would you change your answer if an observation were withdrawn one minute before the deadline?
This offline test asks for a decision and the exact records that justify it. It measures
agreement with synthetic rules. There are **no model runs in V2**.

## Reproduce the experiment

From the repository root, with Python 3.11 or later:

```sh
make benchmark-v2
D=packages/cryptonym/evaluation/ai
python3 "$D/benchmark_v2.py" --split development --check
python3 "$D/benchmark_v2.py" --split reserved --check
```

The check replays the [original pilot](replication/README.md), verifies a frozen digest of
the generated packets and keys, and compares a public-record implementation against the
answers planned by the scenario generator. No installation, API key or network is needed.

## Why change the pilot?

A post-hoc rule takes the 09:15Z dataset R7 line, then selects lines mentioning
`independent dataset` that end with the same wording. It confirms when a match exists
and otherwise abstains. It reproduces **16/16** decisions and citation sets without
reading the claim. This reveals a shortcut in the sample. It cannot tell us how a model
answered. The original cases and replies remain frozen.

## Design

- 40 fictional timelines across eight settings, five deadlines per timeline. Within a
  timeline the event, outcome and complete board stay fixed. All three labels occur.
  Adjacent deadlines require a different decision. A deadline-blind method that returns
  a single decision per board can get at most two of five right.
- Development covers mail, identity, gateway, backup, endpoint and DNS (150 questions).
  Cloud and payments are reserved together (50 questions). No event crosses the split.
  Both splits are public and use one generator. They cannot serve as a secret test.
- Eligibility depends on the event, the inclusive publication time, withdrawal status
  and provenance. Direct observations come from datasets. Copies, copies of copies and
  notes never count. Reanalysis of a dataset retains its earliest eligible observation.
  A publisher may work with multiple datasets. The dataset is the unit of independence.
- The keys include 67 abstentions, 66 corroborations and 67 conflicts. Nineteen questions
  have no eligible citations. An abstention can also require evidence. A denial on its
  own yields abstention under this three-label policy.
- Timestamps use five UTC offsets. Identifiers and record ordering are deterministic.
  The original timestamp cue appears in both eligible observations and irrelevant notes.
  The shortcut reads the summary or note in V2, ignoring all structured fields.
- [Timeline construction](timelines_v2.py) records the active observation ids and planned
  decision at each deadline. [Rule replay](benchmark_v2.py) sorts the exported records,
  applies cancellations and groups direct observations by dataset without reading that key.

## Results for offline controls

Each cell counts questions with **both** the correct decision and the exact citation set.

| Control | Development /150 | Reserved /50 | Total /200 |
|---|---:|---:|---:|
| Always abstain, cite nothing | 12 | 7 | 19 |
| Pilot text shortcut | 11 | 3 | 14 |
| Replay ignoring withdrawals | 41 | 16 | 57 |
| Replay counting every report as independent | 10 | 6 | 16 |
| Replay of the published rules | 150 | 50 | 200 |

The last row tests consistency between two implementations of the same specification.
It is not a score for an LLM or a validation of real-world CTI accuracy. Differences
between controls describe this design only. The new input format also differs from V1.
Treat each timeline as a cluster when comparing systems. Five related questions do not
provide five independent experiments.

## Evaluate saved responses

```sh
python3 "$D/benchmark_v2.py" --split development --prompts > prompts.json
python3 "$D/benchmark_v2.py" --split development --responses responses.json
```

Supply one exported prompt per fresh session. Give the candidate only the value of the
prompt, without the case id, source tree, scoring key or previous attempts. Save the raw
reply as a JSON string under its opaque case id. Example format with a placeholder id:

```json
{"replace-with-case-id":"{\"decision\":\"abstain\",\"citations\":[]}"}
```

The scorer counts label matches, citation matches and joint matches separately. It also
reports complete five-question timelines, false confirmations among non-confirmations,
missing ids, extra ids and unknown ids (a subset of extra ids). Missing or malformed
responses count as invalid and earn no match even with an empty key. Unknown submission
keys and duplicate JSON keys abort the run. Citation order is ignored. Duplicate
citations invalidate the answer.

Before a model comparison, freeze prompts, version, settings, repetitions and the
evaluation plan. Develop on the development split only. Report candidate results by split
with invalid answers included. A separate human review and unseen independently authored
cases remain necessary. The current generator uses structured facts and two outcomes per
event. It does not test extraction from prose, probabilistic attribution or interval reasoning.
