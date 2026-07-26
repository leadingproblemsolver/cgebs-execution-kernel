# CGEBS Execution Kernel

**An installable execution-control kernel that turns bounded work into auditable state.**

CGEBS enforces the constraints that prose run cards usually fail to enforce:

- one active deep-execution thread;
- explicit allowed and forbidden scope;
- mandatory proof before completion;
- soft/hard friction handling and a fallback action;
- review plus an exact continuation point before switching;
- exact, type-preserving retrieval from nested JSON.

It is not a task-list UI or an AI productivity wrapper. The engineering core is a
transactional lifecycle state machine, immutable event history, deterministic validation,
and exact structural indexing.

## What employers should see

- explicit domain invariants and lifecycle design;
- database-level enforcement of single-active-thread semantics;
- immutable events plus current state projections;
- nested arrays and JSON types preserved rather than chunked as text;
- deterministic authority boundary with optional AI critique kept read-only;
- tests, smoke proof, ADRs, threat model, evaluation plan, CI and install packaging.

Start with [`docs/EMPLOYER_GUIDE.md`](docs/EMPLOYER_GUIDE.md).

## Install

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
cgebs --help
```

No runtime dependency is required outside Python 3.11+.

## Run a complete block

```bash
cp examples/execution_block.json /tmp/block.json
cgebs validate /tmp/block.json
cgebs start /tmp/block.json --db /tmp/cgebs.db
cgebs friction /tmp/block.json --kind soft --detail "fixture missing" --db /tmp/cgebs.db
cgebs complete /tmp/block.json --proof "tests passed and state persisted" --db /tmp/cgebs.db
cgebs review /tmp/block.json   --learning "fixtures must be validated before activation"   --next-run "add malformed fixture cases"   --resume-point "tests/test_kernel.py"   --db /tmp/cgebs.db
cgebs history --db /tmp/cgebs.db
```

## Exact JSON retrieval

```bash
cgebs json-index examples/nested.json --document-id demo --db /tmp/cgebs.db
cgebs json-query '$.services[0].retries.max' --document-id demo --db /tmp/cgebs.db
```

## Architecture

```text
block JSON → deterministic validation → lifecycle policy → SQLite transaction
                                                   ├─ block projection
                                                   ├─ immutable events
                                                   └─ exact JSON path index
```

The initial architecture is deliberately a modular monolith. Kubernetes, streaming,
graph, vector and model-serving infrastructure remain deferred until a measured need
justifies them.

## Repository structure

```text
src/cgebs/       kernel, persistence, JSON-path and CLI modules
tests/           invariant and integration tests
examples/        valid block and nested JSON fixture
schemas/         portable JSON Schema
docs/            RFC, architecture, ADRs, evaluation and employer guide
scripts/         reproducible smoke proof
.github/         CI and review standards
```


## Engineering evidence and provenance

- [Portfolio evidence](PORTFOLIO_EVIDENCE.md)
- [AI–human provenance](AI_HUMAN_PROVENANCE.md)
- [Release checklist](RELEASE_CHECKLIST.md)
