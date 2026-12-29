# cti-suite (package)

**The cycle as one artifact, and one MCP server instead of five.**

The six tools stay separate and installable on their own. This package adds the two
things that only work when the six are together:

| Command | What it does |
|---|---|
| `ctisuite chain --dir demo` | runs the eight steps in code, each reading the previous output, and returns one exit code |
| `ctisuite report` | renders requirement, judgement, evidence, hunt plan and marking as one markdown product, opening with a bottom line read from the judgement |
| `ctisuite-mcp` | one MCP server with prefixed tools for the whole cycle |

## Report

```console
$ ctisuite report \
    --pir demo/pir.json \
    --assessment demo/assessment.json \
    --verdict demo/out/judgement.json \
    --hunt demo/out/hunt.json \
    --product demo/product.json \
    --bundle demo/out/bundle.json \
    -o demo/out/product.md
```

Nothing in the report is computed from thin air: the ceiling and the ranking come from the
judgement, the ranking's supporting evidence from the dossier, the trace from the STIX
`external_references`, and anything missing is listed as a gap. `--require-complete` turns a
missing link into exit code 1 instead of a paragraph.

## Chain

```console
$ ctisuite chain --dir demo --out /tmp/out
```

Eight steps, one exit code: the six tools, a second `assessment` step that verifies the
ledger, and the report. The chain calls the commands' real entry points, so it
cannot drift from what the CLIs do; `demo/run.sh` is a three-line wrapper around it.

## One MCP server

Five of the six tools ship their own MCP server; `stixforge` does not. Registering all five
means five servers with similar tool names, such as `validate_register` and
`validate_plan_document`. `ctisuite-mcp` covers all six tools with prefixes instead:

`pir_validate_register`, `cryptonym_assess`, `assessment_assess`, `huntplan_validate`,
`huntplan_detections`, `stixforge_build`, `stixforge_validate`, `sharegate_check`, and the
cross-cutting `suite_report`.

Each tool calls the same function the CLI calls; nothing is reimplemented here.

## Install

```console
$ uv sync --all-packages --all-extras
$ ctisuite --version
```

## Licence

MIT. See [`../../LICENSE`](https://github.com/Falsifyer/Defensible-CTI/blob/main/LICENSE).
