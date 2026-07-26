# Portfolio Evidence — CGEBS Execution Kernel

## Functional claim

A constraint-governed execution state machine with immutable evidence, explicit blockers, resume semantics, and portable snapshots.

## Engineering domain

Backend architecture / workflow engines / auditability

## Highest-signal surfaces

- state-machine design
- transactional persistence
- immutable audit events
- schema and lifecycle invariants

## Reproduction commands

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python scripts/smoke_test.py
python -m compileall -q src
```

## Validation completed in this upgrade

9 unit tests, smoke test, schema parsing, and Python compilation passed offline.

## Human competence evidence still required

- Complete one implementation/reconstruction sprint on a Tier-1 subsystem.
- Complete one evidence-led debugging sprint.
- Explain the end-to-end runtime flow without notes.
- Complete one bounded live modification and rerun verification.
- Record a deployment or production-like smoke test.

## Unverified or externally blocked

- Live multi-process SQLite contention has not been load-tested.
- No hosted deployment was executed in this environment.

## Claim discipline

Repository state and passing offline checks may be claimed. Live scale, adoption, resilience, latency, and production reliability may not be claimed until measured. See `AI_HUMAN_PROVENANCE.md`.
