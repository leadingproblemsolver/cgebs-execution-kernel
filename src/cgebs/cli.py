from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Sequence

from .json_paths import flatten
from .kernel import ExecutionBlock, ExecutionKernel, ValidationError
from .openai_client import critique
from .store import Store


MAX_INPUT_BYTES = 10 * 1024 * 1024


def read_json(path: str | Path) -> Any:
    file_path = Path(path)
    size = file_path.stat().st_size
    if size > MAX_INPUT_BYTES:
        raise ValueError(f"input exceeds {MAX_INPUT_BYTES} bytes: {file_path}")
    return json.loads(file_path.read_text(encoding="utf-8"))


def load(path: str | Path) -> ExecutionBlock:
    return ExecutionBlock.from_dict(read_json(path))


def emit(value: object) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="cgebs",
        description="Constraint-governed execution kernel",
    )
    commands = root.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate")
    validate.add_argument("block")

    for name in ("start", "friction", "resume", "complete", "review"):
        command = commands.add_parser(name)
        command.add_argument("block")
        command.add_argument("--db", default=".cgebs/state.db")
        if name == "friction":
            command.add_argument("--kind", choices=["soft", "hard"], required=True)
            command.add_argument("--detail", required=True)
        if name == "resume":
            command.add_argument("--reason", required=True)
        if name == "complete":
            command.add_argument("--proof", required=True)
        if name == "review":
            command.add_argument("--learning", required=True)
            command.add_argument("--next-run", required=True)
            command.add_argument("--resume-point", required=True)

    status = commands.add_parser("status")
    status.add_argument("--block-id")
    status.add_argument("--db", default=".cgebs/state.db")

    history = commands.add_parser("history")
    history.add_argument("--block-id")
    history.add_argument("--db", default=".cgebs/state.db")

    json_index = commands.add_parser("json-index")
    json_index.add_argument("file")
    json_index.add_argument("--document-id", required=True)
    json_index.add_argument("--db", default=".cgebs/state.db")

    json_query = commands.add_parser("json-query")
    json_query.add_argument("path")
    json_query.add_argument("--document-id")
    json_query.add_argument("--db", default=".cgebs/state.db")

    snapshot = commands.add_parser("snapshot")
    snapshot.add_argument("--output", required=True)
    snapshot.add_argument("--db", default=".cgebs/state.db")

    doctor = commands.add_parser("doctor")
    doctor.add_argument("--db", default=".cgebs/state.db")

    model_critique = commands.add_parser("critique")
    model_critique.add_argument("block")
    model_critique.add_argument("--model")

    return root


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "validate":
            block = load(args.block)
            emit({"valid": True, "block_id": block.block_id})
            return 0

        if args.command == "critique":
            raw = read_json(args.block)
            ExecutionBlock.from_dict(raw)
            print(critique(raw, args.model))
            return 0

        store = Store(args.db)

        if args.command == "status":
            emit(store.block(args.block_id) if args.block_id else store.blocks())
        elif args.command == "history":
            emit(store.history(args.block_id))
        elif args.command == "json-index":
            leaves = flatten(read_json(args.file))
            store.replace_json(args.document_id, leaves)
            emit({"document_id": args.document_id, "indexed_leaves": len(leaves)})
        elif args.command == "json-query":
            emit(store.query_json(args.path, args.document_id))
        elif args.command == "snapshot":
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(store.snapshot(), indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            emit({"output": str(output)})
        elif args.command == "doctor":
            emit(
                {
                    "status": "ok",
                    "database": str(Path(args.db)),
                    "blocks": len(store.blocks()),
                    "events": len(store.history()),
                }
            )
        else:
            block = load(args.block)
            kernel = ExecutionKernel(store)
            if args.command == "start":
                kernel.start(block)
                emit({"status": "active", "block_id": block.block_id})
            elif args.command == "friction":
                fallback = kernel.record_friction(
                    block,
                    args.kind,
                    args.detail,
                )
                emit({"fallback_action": fallback, "kind": args.kind})
            elif args.command == "resume":
                kernel.resume(block, args.reason)
                emit({"status": "active", "block_id": block.block_id})
            elif args.command == "complete":
                kernel.complete(block, args.proof)
                emit({"status": "completed", "block_id": block.block_id})
            elif args.command == "review":
                block.main_learning = args.learning
                block.next_run = args.next_run
                block.resume_point = args.resume_point
                kernel.review(block)
                emit({"status": "reviewed", "block_id": block.block_id})
        return 0
    except (
        ValidationError,
        RuntimeError,
        ValueError,
        OSError,
        json.JSONDecodeError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
