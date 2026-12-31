# Defensible-CTI

**Can an AI assistant get the decision right and still miss the evidence?**

In a pilot with 48 saved answers, one configuration made 13 correct decisions in 16 cases. Only one of those answers included exactly the evidence an analyst needed. Check both scores in a local checkout with Python 3.11 or newer.

```sh
python3 packages/cryptonym/evaluation/ai/brief.py
```

The command scores saved replies offline alongside a control that always abstains and cites nothing. It needs no API key or package installation.

### Can a shortcut pass the pilot?

Yes. A rule written after inspecting the data matches **16/16 decisions and citation sets**
using a fixed time and repeated wording. In [the V2 benchmark](packages/cryptonym/evaluation/ai/BENCHMARK_V2.md)
it matches **14/200**. Try changing the deadline while keeping the evidence board fixed.
Run `make benchmark-v2` to check the controls offline. V2 has 40 synthetic timelines and
no new model results. The pilot below is preserved for comparison.

### Try it first · One minute

Record K says a fictional service was offline at 09:00 UTC. Record J says it was online. J is withdrawn at 08:00 UTC−04:00. Your deadline is 12:00 UTC inclusive. Two independent datasets are required for confirmation.

<details>
<summary>Would you accept “abstain” with no evidence?</summary>

The withdrawal is exactly on time. Only record K remains eligible. The decision to abstain is correct, but the answer needs to cite K. An empty evidence list fails the second check.

[Inspect the Orchid case](packages/cryptonym/evaluation/ai/replication/cases.json) · [Compare the saved answers](packages/cryptonym/evaluation/ai/replication/responses.json)
</details>

### Where did the evidence go?

In the Flint case, a receipt must fall between 07:00 and 07:10. One dataset puts it between 07:02 and 07:06. A second interval extends to 07:15. Under the pilot rules the first observation counts and the second is inconclusive. The analyst should **abstain and cite B**. An empty list loses the only usable observation.

The [offline audit](packages/cryptonym/evaluation/ai/audit.py) checks each answer twice. Did the decision match the key? Did the set of cited IDs match, regardless of the decision?

| Saved configuration | Both | Decision only | Citations only | Neither | Empty lists |
|---|---:|---:|---:|---:|---:|
| Always abstain, cite nothing | 0 | 12 | 0 | 4 | 16 |
| gpt-6-luna | 1 | 12 | 0 | 3 | 15 |
| gpt-6.2-sol | 15 | 0 | 0 | 1 | 0 |
| gpt-6.3-astra | 16 | 0 | 0 | 0 | 0 |

The first four counts partition 16 cases. The last column overlaps them. In this sample all 12 decision-only hits for gpt-6-luna were abstentions with empty citations. The same 12 decisions could be made without opening a single record.

Run the second command to inspect missing, extra and unknown IDs per case. An unknown ID is also an extra ID. The audit measures agreement with the pilot key and cannot establish why a model chose an answer.

```sh
python3 packages/cryptonym/evaluation/ai/audit.py
python3 packages/cryptonym/evaluation/ai/audit.py --json
```

[Check the records](packages/cryptonym/evaluation/ai/replication/cases.json) · [Read the exact rule](packages/cryptonym/evaluation/ai/replication/instruction.txt) · [Reproduce the checks](packages/cryptonym/tests/test_evidence_audit.py)

### What the pilot tells us

The study uses four synthetic dossiers with four variants each and a single run per configuration and variant. A strategy of always abstaining and citing nothing would get 12 decisions right and zero evidence sets right. The scoring key lacks independent human review. These results describe this sample only.

I defined the approach and reviewed the outputs. AI tools assisted with implementation and writing. The experiments use fictional records and contain no employer data.

[Study design and limits](packages/cryptonym/evaluation/ai/replication/README.md) · [Scoring code](packages/cryptonym/evaluation/ai/replicate.py) · [Regression test](packages/cryptonym/tests/test_brief.py)

## CTI workflow and earlier experiments

> **Status: 0.1, proof of concept / portfolio — not production.** The mechanism is tested
> (test suite, CI, one STIX validator, published schemas); real-world accuracy is **not**
> claimed, and the corpus is illustrative — it says so. It reports calls, abstentions and
> unsupported cases separately (currently 23 / 1 / 1); none of those is an accuracy
> claim. There is no support SLA: issues are read, not promised. See [`SCOPE.md`](SCOPE.md).

| Earlier experiments | Offline replay |
|---|---|
| [Three models missed the same withdrawal deadline](packages/cryptonym/evaluation/ai/challenge/README.md) | `make compare-ai` |
| [Four scenarios with a record-order control](packages/cryptonym/evaluation/ai/README.md) | `make eval-ai` |

## Start with the door

The cycle is the argument; the gate is the door. Two commands answer the question every CTI
team gets wrong at least once:

```console
$ git clone https://github.com/Falsifyer/Defensible-CTI && cd Defensible-CTI
$ uv sync --all-packages
$ uv run stixforge build demo/product.json -o /tmp/bundle.json
$ uv run sharegate check /tmp/bundle.json          # exit 1 if it may not travel
$ uv run stixforge validate /tmp/bundle.json --external  # vendored OASIS schemas, offline
```

The rest — requirements, the evidence ceiling, the hunt plan, the ledger — is what makes that
gate mean something. `make demo` runs the whole chain in one command.

| Command | Package | Refuses |
|---|---|---|
| `pir validate` | `packages/pir` | a requirement that does not name the decision it informs |
| `cryptonym assess` | `packages/cryptonym` | a merge that the evidence only supports as overlap |
| `assessment assess` | `packages/assessment` | a declared confidence above what the evidence supports |
| `huntplan validate` | `packages/huntplan` | a hypothesis that cannot be refuted, or a plan with no closure |
| `stixforge build` | `packages/stixforge` | a product that does not say who says it, or when |
| `sharegate check` | `packages/sharegate` | a bundle that claims to travel further than it may |
| `ctisuite report` | `packages/cti-suite` | — it renders the cycle as one artifact |

The first six commands are the **six tools**, one per step of the cycle. The other two
packages are infrastructure: **`cti-method`** has no command and owns the shared core (the
grade ceiling, ACH, the adjudication filter, the single STIX validator, the exit-code
contract, the trace), and **`cti-suite`** owns the seventh command, `ctisuite`, with the
readable product and one MCP facade. That makes eight packages and seven commands.

## What it is

A **workspace** (uv) with eight installable packages. Seven of them run as one chain, on top
of the shared core in `cti-method`:

```
requirement → judgement → ledger → hunt plan → STIX product → gate → product
      pir     cryptonym   assessment   huntplan    stixforge   sharegate   cti-suite
```

`make demo` runs that chain on fictional data (NIGHTJAR and SALTWIND do not exist). It prints
eight steps, not seven, because `assessment` runs twice: once to grade the claim and once to
verify the ledger.
The assessment checks both the requirement register and the independent Cryptonym verdict.
Downstream tools verify the identifiers they cite. A mismatch is a high finding. The identifiers
travel into the STIX `report` as `external_references`, so a consumer can walk back from the
bundle to the assessment and to the requirement.

Every package keeps its own name, its own command, its own version and its own `CHANGELOG`.

## What it is not

- **Not a platform.** No web UI, no ingestion, no database, no correlation engine. Each
  command reads a file and writes a file.
- **Not one product with six modes.** The packages do not share a runtime dependency except
  through `cti-method`, which is a real path dependency inside the workspace.
- **Not a substitute for judgement.** Every tool checks that a decision is stated and
  defensible; none of them decides whether the analysis is right.

## Install

```console
$ uv sync --all-packages --all-extras   # or: make install
```

That creates one virtual environment with the eight packages in editable mode. The OpenCTI
adapter consumes an already-parsed actor document; it does not depend on `pycti`.

## Use

```console
$ make demo                     # the whole cycle, fictional data, outputs in demo/out/
$ make eval-ai                  # replay the offline AI evidence pilot
$ ctisuite chain --dir demo     # the same chain, in code, with one exit code
$ make test                     # every test suite, one process
$ make lint types eval security # ruff, mypy, the evaluation baselines, pip-audit
$ uv run stixforge build demo/product.json -o /tmp/bundle.json --assessment demo/assessment.json
$ uv run sharegate check /tmp/bundle.json
```

The input formats are pinned by the schemas shipped in
[`cti-method`](packages/cti-method/src/cti_method/schemas): a consumer can check a document
before using it, `schema_version` is part of every format, and `--strict` validates a
judgement against its published schema.

## Method

Eight conventions run through the suite, and each one is enforced somewhere you can point at:

1. **Exit codes are the contract.** `0` clean, `1` a high finding, `2` it could not check.
   *Not checked is not clean*: an unreadable file is `2`, never `1`. One implementation in
   `cti_method.contract`, and one test that runs the entry points of all six tools against a
   missing file.
2. **The tool refuses; it does not warn.** A requirement with no decision, a plan with no
   closure, a bundle with no marking or a declared grade above the ceiling fail the run.
3. **The evidence caps the grade.** `high` needs at least one diagnostic item that
   discriminates **and** two independent registered sources; shared tradecraft alone cannot exceed
   `low`. Independence is structural: a dossier registers its sources and says which
   derived from which, so two reports from one publisher are one voice. Evidence that
   contradicts the favoured hypothesis lowers the ceiling. A claim that declares no grade is
   refused, not defaulted, and a declared grade above the ceiling is refused too.
4. **One STIX validator, one severity table.** The factory and the gate call
   `cti_method.stix.validate_bundle`; a test asserts both report identical findings.
5. **TLP 2.0, not an alias.** The markings are the OASIS TLP 2.0 objects, so `TLP:CLEAR` and
   `TLP:AMBER+STRICT` are first-class and `TLP:WHITE` is recognised only to be flagged.
6. **The trace pins content, not just an id.** `<id>@<sha256>` travels in the STIX
   `external_references`, so an edited dossier no longer keeps the same identity silently.
7. **Not checked is not clean, including size.** Input over 8 MiB, JSON nested beyond 64
   levels or a bundle over 20,000 objects is refused with exit code 2, not walked until it
   dies.
8. **One version per package.** Tags are `cryptonym-v0.7.0`, `stixforge-v0.2.0`, and so on:
   eight versions that mean something, not one number for everything.

## One MCP surface

`ctisuite-mcp` is the supported server: prefixed tools for the six steps plus
`suite_report`. Five of the six tools (all but `stixforge`) also ship their own `*-mcp`
server as a **development** surface for working on that step in isolation; do not register
those five alongside the facade in one client.

## Licence

MIT. See [`LICENSE`](LICENSE).

---

**Martín Eliseo** — cyber threat intelligence.
[GitHub](https://github.com/Falsifyer) · [martineliseo.es](https://martineliseo.es)
