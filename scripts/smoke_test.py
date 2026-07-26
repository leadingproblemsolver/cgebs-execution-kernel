from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cgebs.json_paths import flatten
from cgebs.kernel import ExecutionBlock, ExecutionKernel
from cgebs.store import Store


root = Path(__file__).resolve().parents[1]
raw = json.loads((root / "examples" / "execution_block.json").read_text())

with tempfile.TemporaryDirectory() as directory:
    store = Store(Path(directory) / "cgebs.db")
    kernel = ExecutionKernel(store)
    block = ExecutionBlock.from_dict(raw)
    kernel.start(block)
    kernel.record_friction(block, "hard", "fixture unavailable")
    kernel.resume(block, "fixture generated")
    kernel.complete(block, "tests and persisted state verified")
    block.main_learning = "blocked work must be resumed explicitly"
    block.next_run = "add malformed fixture cases"
    block.resume_point = "tests/test_kernel.py"
    kernel.review(block)

    store.replace_json("demo", flatten({"services": [{"retries": {"max": 3}}]}))
    result = store.query_json("$.services[0].retries.max", "demo")
    assert result[0]["value"] == 3
    assert store.blocks()[0]["status"] == "reviewed"
    print(
        json.dumps(
            {
                "status": "PASS",
                "block": store.blocks()[0],
                "events": [event["event_type"] for event in store.history()],
                "query": result,
            },
            indent=2,
        )
    )
