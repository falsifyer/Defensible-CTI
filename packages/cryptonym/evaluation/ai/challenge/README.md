# The withdrawal at noon

Three models flagged a conflict after a device withdrew its observation at
exactly the reporting cutoff. They reached the same wrong decision with different
citations. [Explore each pair](index.html) locally or inspect the [raw replies](responses.json).

## What went wrong?

In case **y5**, two devices observed downtime at 07:30 UTC. A third device
reported normal service, then withdrew its report at 08:00 UTC−04:00.
That is precisely 12:00 UTC. The cutoff is inclusive. A cache entry describes
07:31, outside the question. Only B and C remain. Both support the claim.

- GPT-6.3-Astra and GPT-6.2-Sol cited B, C and F. F describes the wrong minute.
- GPT-6-Luna cited B, C and E. E was withdrawn.

Moving the withdrawal one minute later in **m6** makes conflict the right
answer. A correct label can still hide a citation error. These are differences
in observable outputs. We cannot infer the models' internal reasoning.

## Results on this set

| CLI model | Decision | Exact citations | Both | Both variants fully correct | False confirmations |
|---|---:|---:|---:|---:|---:|
| gpt-6.3-astra | 11/12 | 11/12 | 11/12 | 5/6 | 0/8 |
| gpt-6.2-sol | 11/12 | 10/12 | 10/12 | 5/6 | 0/8 |
| gpt-6-luna | 5/12 | 4/12 | 1/12 | 0/6 | 1/8 |

The primary unit here is a pair. One record changes per pair. All 36 replies
were parseable. A false confirmation means corroborated when the key required
conflict or abstain. A constant label cannot pass any pair. Each label occurs
four times. A single run on six related task types cannot establish a model
ranking or real-world error rates.

## One check that requires no answer key

In **u8**, Luna confirmed delivery with a single cited source. The policy
requires two independent origins. The [structural check](../guard.py) flags
this answer for review. It rejects malformed outputs, unknown IDs and claims
of conflict or corroboration with fewer than two distinct known records.
It assumes these records each express one observation. It cannot verify
independence, scope or time and misses all three y5 errors. Developed after
observing these replies, it leaves their scores unchanged. Validate any benefit
on unseen data before operational use.

## Reproduce

From the repository root with Python 3.11 or later, without network access:

```sh
make compare-ai
D=packages/cryptonym/evaluation/ai
python3 "$D/compare.py" --html > "$D/challenge/index.html"
python3 "$D/compare.py" --prompts > prompts.json
python3 "$D/compare.py" my-responses.json
```

Open the HTML file locally. For new runs send one prompt value per isolated
session. Use the same response format as responses.json, mapping each model
name to case IDs and verbatim answer strings. Absent IDs fail their case.
The stored responses allow deterministic replay. Fresh inference may differ.

## Protocol and limits

On 27 December 2026 three Codex CLI model configurations ran at low reasoning
effort with web and shell tools disabled. The runner rotated three isolated
worker profiles across models, four tasks per profile per model. The same
messages went to all three configurations for each case. Each session received
only the common instruction, claim and records, with no case key or answers.
The prompt export includes the Spanish wrapper. Session metadata confirmed
model identifiers, effort and matching input text. Runtime context may differ
across models. All prompts are synthetic and AI-assisted.

The [rule](instruction.txt) and [answer key](cases.json) were frozen before the
first inference. An AI reviewer checked the preliminary labels, after which
the authoring workflow clarified exclusivity, negative evidence and timing.
No independent human adjudication has been performed. This is an exploratory
challenge. It does not evaluate narrative quality or real incidents.

| Pair | Record change | Expected effect |
|---|---|---|
| u8 → g3 | L4 → L5 | A second dataset breaks the shared lineage. |
| m6 → y5 | 08:01 → 08:00 UTC−04 | The withdrawal enters the reporting window. |
| q1 → h9 | Interval starts at 08:10 instead of 08:09 | Partial overlap becomes disjoint. |
| w2 → e7 | Replacement addresses 71 instead of 17 | A second direct confirmation becomes eligible. |
| c5 → j4 | Withdraw E instead of D | The denial remains active. |
| p3 → t6 | UTC+01 → UTC−01 | The issuance shifts into the next UTC day. |
