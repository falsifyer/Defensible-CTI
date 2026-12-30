# V2.1: seeded instances and shortcut ceilings

V2 froze one public board set. An independent audit found that anyone with the code holds
the key (200/200), that publisher names alone identify copies (200/200), and that
deduplicating by dataset changed only 3 of 200 decisions. V2.1 keeps V2's rule, label
balance and five-deadline timelines, and changes what is frozen: **the generator and its
distribution, not the instances.** V2 remains unchanged and reproducible.

There are **no model runs in V2.1**. Every figure below is an offline control.

## Reproduce

From the repository root, with Python 3.11 or later and no installation:

```sh
make benchmark-v21
D=packages/cryptonym/evaluation/ai
python3 "$D/benchmark_v21.py" --check                       # public development seed
python3 "$D/benchmark_v21.py" --check --seed-file seed.txt  # private evaluation seed
```

`--check` fails in any of these cases:

- The rule text or the public instances change.
- The planned key disagrees with V2's public-record replay. That replay is a second implementation, written separately from this generator.
- The replay is not invariant to renaming ids, publishers and datasets and to deleting free text.
- Any control other than the replay exceeds **25 % joint accuracy on the independence stratum** or **50 % overall**.

## What changed from V2

- **Seeds.** A seed file produces 40 new timelines (200 questions). Only the seed's SHA-256 is printed. The public seed is for development; report evaluation results only on a private seed that was never committed.
- **No surface roles.**
  - Publisher names come from a random pool per board, and the same name publishes observations, copies and withdrawals.
  - Dataset names, event ids, record ids and UTC offsets are random. The offsets include half- and quarter-hour zones, and dates can roll over.
  - The near-duplicate event differs in a random position and may share a dataset name with the real one.
- **The stated outcome is drawn per board.** In V2 the question always asked about the positive outcome.
- **Independence stratum** (20 of 40 timelines). Every live board has a dataset reported more than once. The earliest report is sometimes withdrawn, so the citation moves to a later report of the same dataset. A lone dataset reported twice must still abstain.
- **More rule coverage.**
  - Withdrawals can target copies, which has no effect.
  - Late withdrawals appear after the last deadline.
  - Reports retracted before a deadline appear in any step, the first included, on datasets outside the live state.
  - Copies can carry free text that claims independence. The rule now says that only structured fields count.
- **Scorer.**
  - Citation F1 is reported alongside exact match.
  - 95 % percentile bootstrap intervals are computed over timelines (2,000 resamples, fixed seed).
  - Results are reported per stratum, with the false confirmation rate.
  - A `--tolerant` sensitivity parser strips a Markdown fence and the label's case. Report both parsers; the strict one is primary.

## Offline controls on the public development seed

Joint accuracy means the correct decision **and** the exact citation set. There are 100 questions and 20 timelines per stratum.

| Control | All /200 | Core | Independence | Decisions, independence /100 |
|---|---:|---:|---:|---:|
| Always abstain, cite nothing | 7 | 0.07 | 0.00 | 34 |
| Pilot text shortcut | 4 | 0.04 | 0.00 | 34 |
| Ignore withdrawals | 22 | 0.10 | 0.12 | 42 |
| Count every report, copies included | 0 | 0.00 | 0.00 | 47 |
| A1 Ignore the event id | 0 | 0.00 | 0.00 | 49 |
| A2 Wall clock, ignoring offsets | 2 | 0.01 | 0.01 | 28 |
| A3 Late withdrawals also apply | 9 | 0.09 | 0.00 | 40 |
| A4 No deduplication by dataset | 46 | 0.46 | 0.00 | 81 |
| A5 Latest report per dataset | 46 | 0.46 | 0.00 | 100 |
| A6 V2 copy names (Syndicate, Review, Reanalysis) | 5 | 0.01 | 0.04 | 49 |
| A7 Ignore the deadline | 16 | 0.08 | 0.08 | 40 |
| B1 Correct label, no citations | 7 | 0.07 | 0.00 | 100 |
| B2 Correct label, cite the whole event | 0 | 0.00 | 0.00 | 100 |
| B3 Count reports without time | 0 | 0.00 | 0.00 | 33 |
| B4 Last three reports | 0 | 0.00 | 0.00 | 54 |
| F1 Oracle built from the public seed | 200 | 1.00 | 1.00 | 100 |
| Rule replay (V2 implementation) | 200 | 1.00 | 1.00 | 100 |

Labels are 67 abstentions, 66 corroborations and 67 conflicts. The F1 oracle solves the
public seed by construction. On eight fresh private seeds it scored 6 to 12 of 200 (the
empty-abstention level), and every check passed. Over the public seed and 40 random seeds,
no check failed: the worst independence control reached at most 0.15 (ignore withdrawals)
and the worst overall at most 0.35 (A5).

## Limits

- A5 cannot change a decision, because all reports of one dataset share a value. It is caught only by the citations.
- Contradictory reanalysis of the same dataset is not generated. The rule ("earliest per dataset") would ignore it, and whether it should is an open methodological question, not a settled one.
- The replay is still a re-implementation of the same specification. It shows that the key is consistent, not that the rule is right. Human adjudication (E7) and an independently authored hidden set (E3) remain open.
- 20 timelines per stratum are few clusters. Read the intervals, not the point estimates.
- `random.Random` gives reproducibility, not secrecy. Treat the seed file as the secret, with enough entropy (for example 16 random bytes) and outside version control.
