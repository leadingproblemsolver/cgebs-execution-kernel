# Architecture

`kernel.py` owns domain invariants. `store.py` owns transaction and persistence semantics.
`json_paths.py` owns structural extraction. `cli.py` is only the composition boundary.

Current projections make operational reads simple; immutable events preserve why state
changed. PostgreSQL is the migration target only after remote concurrent writers exist.
