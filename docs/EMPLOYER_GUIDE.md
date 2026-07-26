# Employer Guide

CGEBS is an execution-control kernel, not a productivity interface. Reviewers can inspect
how the repository models state, enforces invariants transactionally, separates current
projections from immutable history, preserves exact JSON structure, and constrains AI to
a non-authoritative advisory role.

## Review route

1. Read `docs/RFC.md`.
2. Inspect `src/cgebs/kernel.py`, `store.py`, and `json_paths.py`.
3. Run `make test && make smoke`.
4. Challenge the failure and migration assumptions.
5. Review the deliberate decision not to start with distributed infrastructure.

## Inferred competencies

Domain modeling, consistency, state machines, local-first architecture, developer tooling,
data lineage, failure recovery, security boundaries, evaluation discipline and technical
tradeoff reasoning.
