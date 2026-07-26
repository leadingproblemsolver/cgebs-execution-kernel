# RFC-001 — Constraint-Governed Execution Kernel

## Problem
Execution plans lose force when constraints, stop conditions, proof and review remain
unenforced prose. Valuable state then disappears between sessions.

## Requirements
One active block, deterministic validation, mandatory completion proof, immutable
transition history, explicit friction policy, review and continuation, and exact JSON
retrieval.

## Consistency
Each lifecycle mutation is one SQLite transaction. A partial unique index is the final
single-active-block enforcement boundary. Cross-device consistency is out of scope.

## Non-goals
Autonomous execution, generic project management, semantic retrieval, distributed
scheduling and multi-user synchronization.
