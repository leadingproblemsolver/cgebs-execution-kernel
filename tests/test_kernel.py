from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cgebs.cli import main
from cgebs.json_paths import child, flatten
from cgebs.kernel import ExecutionBlock, ExecutionKernel, ValidationError
from cgebs.store import Store


ROOT = Path(__file__).parents[1]


class KernelTests(unittest.TestCase):
    def data(self):
        return json.loads((ROOT / "examples/execution_block.json").read_text())

    def block(self, **changes):
        data = self.data()
        data.update(changes)
        return ExecutionBlock.from_dict(data)

    def test_rejects_parallel_branching(self):
        data = self.data()
        data["constraints"]["max_branching"] = 2
        with self.assertRaises(ValidationError):
            ExecutionBlock.from_dict(data)

    def test_rejects_collapse_after_time_box(self):
        data = self.data()
        data["execution"]["time_box_minutes"] = 10
        data["friction"]["collapse_after_minutes"] = 11
        with self.assertRaisesRegex(ValidationError, "within 1..time_box_minutes"):
            ExecutionBlock.from_dict(data)

    def test_full_lifecycle_and_single_active(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "state.db")
            kernel = ExecutionKernel(store)
            block = self.block()
            kernel.start(block)

            second_data = self.data()
            second_data["block_id"] = "second"
            with self.assertRaisesRegex(RuntimeError, "active block already exists"):
                kernel.start(ExecutionBlock.from_dict(second_data))

            kernel.complete(block, "tests passed")
            block.main_learning = "proof is separate from plan"
            block.next_run = "extend fixtures"
            block.resume_point = "docs/EVALUATION.md"
            kernel.review(block)

            self.assertEqual(store.blocks()[0]["status"], "reviewed")
            self.assertEqual(
                [event["event_type"] for event in store.history()],
                ["started", "completed", "reviewed"],
            )

    def test_block_id_cannot_be_reused_after_review(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "state.db")
            kernel = ExecutionKernel(store)
            block = self.block()
            kernel.start(block)
            kernel.complete(block, "proof")
            block.main_learning = "x"
            block.next_run = "y"
            block.resume_point = "z"
            kernel.review(block)
            with self.assertRaisesRegex(RuntimeError, "block_id already exists"):
                kernel.start(block)

    def test_hard_friction_requires_resume_before_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "state.db")
            kernel = ExecutionKernel(store)
            block = self.block()
            kernel.start(block)
            kernel.record_friction(block, "hard", "credential unavailable")
            self.assertEqual(store.block(block.block_id)["status"], "blocked")
            with self.assertRaisesRegex(RuntimeError, "requires an active block"):
                kernel.complete(block, "not valid")
            kernel.resume(block, "credential replaced")
            kernel.complete(block, "verified live call")
            self.assertEqual(store.block(block.block_id)["status"], "completed")

    def test_events_are_immutable_at_database_level(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "state.db")
            block = self.block()
            ExecutionKernel(store).start(block)
            connection = sqlite3.connect(store.path)
            try:
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute("DELETE FROM events")
            finally:
                connection.close()

    def test_json_paths_preserve_types_and_escape_keys(self):
        leaves = {
            item["path"]: item
            for item in flatten({"a": [{"n": 3}], "ok": True, "a'b\\c": None})
        }
        self.assertEqual(leaves["$.a[0].n"]["value_type"], "integer")
        self.assertEqual(leaves["$.ok"]["value_type"], "boolean")
        self.assertIn("$['a\\'b\\\\c']", leaves)
        self.assertEqual(child("$", "safe_key"), "$.safe_key")

    def test_json_reindex_is_atomic_and_query_is_typed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "state.db")
            store.replace_json("doc", flatten({"a": 1, "b": True}))
            store.replace_json("doc", flatten({"a": 2}))
            self.assertEqual(store.query_json("$.a", "doc")[0]["value"], 2)
            self.assertEqual(store.query_json("$.b", "doc"), [])
            with self.assertRaisesRegex(ValueError, "must begin with"):
                store.query_json("a")

    def test_snapshot_is_portable_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            block_path = root / "block.json"
            block_path.write_text(json.dumps(self.data()), encoding="utf-8")
            database = root / "state.db"
            output = root / "snapshot.json"
            self.assertEqual(
                main(["start", str(block_path), "--db", str(database)]),
                0,
            )
            self.assertEqual(
                main(["snapshot", "--output", str(output), "--db", str(database)]),
                0,
            )
            snapshot = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(snapshot["blocks"][0]["status"], "active")


if __name__ == "__main__":
    unittest.main()
