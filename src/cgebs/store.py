"""SQLite persistence with transactional projections and immutable events."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator


def now() -> str:
    return datetime.now(UTC).isoformat()


_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS blocks(
    block_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('active', 'blocked', 'completed', 'reviewed')),
    payload_json TEXT NOT NULL,
    proof TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS one_active_block
ON blocks(status) WHERE status = 'active';

CREATE TABLE IF NOT EXISTS events(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    block_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    FOREIGN KEY(block_id) REFERENCES blocks(block_id)
);

CREATE INDEX IF NOT EXISTS events_block_idx ON events(block_id, id);

CREATE TRIGGER IF NOT EXISTS events_are_immutable_update
BEFORE UPDATE ON events
BEGIN
    SELECT RAISE(ABORT, 'events are immutable');
END;

CREATE TRIGGER IF NOT EXISTS events_are_immutable_delete
BEFORE DELETE ON events
BEGIN
    SELECT RAISE(ABORT, 'events are immutable');
END;

CREATE TABLE IF NOT EXISTS json_values(
    document_id TEXT NOT NULL,
    path TEXT NOT NULL,
    value_json TEXT NOT NULL,
    value_type TEXT NOT NULL,
    indexed_at TEXT NOT NULL,
    PRIMARY KEY(document_id, path)
);

CREATE INDEX IF NOT EXISTS json_path_idx ON json_values(path);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as connection:
            connection.executescript(_SCHEMA)

    @contextmanager
    def conn(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _event(
        connection: sqlite3.Connection,
        block_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> None:
        connection.execute(
            """
            INSERT INTO events(block_id, event_type, payload_json, occurred_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                block_id,
                event_type,
                json.dumps(payload, ensure_ascii=False, sort_keys=True),
                now(),
            ),
        )

    def start(self, block: Any) -> None:
        payload = json.dumps(block.to_dict(), ensure_ascii=False, sort_keys=True)
        timestamp = now()
        with self.conn() as connection:
            existing = connection.execute(
                "SELECT status FROM blocks WHERE block_id = ?",
                (block.block_id,),
            ).fetchone()
            if existing:
                raise RuntimeError(
                    f"block_id already exists with status {existing['status']}: {block.block_id}"
                )
            active = connection.execute(
                "SELECT block_id FROM blocks WHERE status = 'active'"
            ).fetchone()
            if active:
                raise RuntimeError(f"active block already exists: {active['block_id']}")
            connection.execute(
                """
                INSERT INTO blocks(
                    block_id, name, status, payload_json, proof, created_at, updated_at
                ) VALUES (?, ?, 'active', ?, NULL, ?, ?)
                """,
                (block.block_id, block.block_name, payload, timestamp, timestamp),
            )
            self._event(
                connection,
                block.block_id,
                "started",
                {
                    "next_action": block.next_action,
                    "time_box_minutes": block.time_box_minutes,
                },
            )

    def friction(self, block_id: str, kind: str, detail: str, fallback: str) -> None:
        with self.conn() as connection:
            row = connection.execute(
                "SELECT status FROM blocks WHERE block_id = ?",
                (block_id,),
            ).fetchone()
            if not row or row["status"] != "active":
                raise RuntimeError("friction requires an active block")
            next_status = "blocked" if kind == "hard" else "active"
            if next_status != row["status"]:
                connection.execute(
                    "UPDATE blocks SET status = ?, updated_at = ? WHERE block_id = ?",
                    (next_status, now(), block_id),
                )
            self._event(
                connection,
                block_id,
                "friction_recorded",
                {
                    "kind": kind,
                    "detail": detail,
                    "fallback_action": fallback,
                    "resulting_status": next_status,
                },
            )

    def resume(self, block_id: str, reason: str) -> None:
        with self.conn() as connection:
            row = connection.execute(
                "SELECT status FROM blocks WHERE block_id = ?",
                (block_id,),
            ).fetchone()
            if not row or row["status"] != "blocked":
                raise RuntimeError("resume requires a blocked block")
            active = connection.execute(
                "SELECT block_id FROM blocks WHERE status = 'active'"
            ).fetchone()
            if active:
                raise RuntimeError(f"active block already exists: {active['block_id']}")
            connection.execute(
                "UPDATE blocks SET status = 'active', updated_at = ? WHERE block_id = ?",
                (now(), block_id),
            )
            self._event(connection, block_id, "resumed", {"reason": reason})

    def complete(self, block_id: str, proof: str) -> None:
        with self.conn() as connection:
            row = connection.execute(
                "SELECT status FROM blocks WHERE block_id = ?",
                (block_id,),
            ).fetchone()
            if not row or row["status"] != "active":
                raise RuntimeError("completion requires an active block")
            connection.execute(
                """
                UPDATE blocks
                SET status = 'completed', proof = ?, updated_at = ?
                WHERE block_id = ?
                """,
                (proof, now(), block_id),
            )
            self._event(connection, block_id, "completed", {"proof": proof})

    def review(self, block: Any) -> None:
        with self.conn() as connection:
            row = connection.execute(
                "SELECT status FROM blocks WHERE block_id = ?",
                (block.block_id,),
            ).fetchone()
            if not row or row["status"] != "completed":
                raise RuntimeError("review requires a completed block")
            payload = json.dumps(block.to_dict(), ensure_ascii=False, sort_keys=True)
            connection.execute(
                """
                UPDATE blocks
                SET status = 'reviewed', payload_json = ?, updated_at = ?
                WHERE block_id = ?
                """,
                (payload, now(), block.block_id),
            )
            self._event(
                connection,
                block.block_id,
                "reviewed",
                {
                    "main_learning": block.main_learning,
                    "next_run": block.next_run,
                    "resume_point": block.resume_point,
                },
            )

    def blocks(self) -> list[dict[str, Any]]:
        with self.conn() as connection:
            return [
                dict(row)
                for row in connection.execute(
                    """
                    SELECT block_id, name, status, proof, created_at, updated_at
                    FROM blocks
                    ORDER BY updated_at DESC, block_id ASC
                    """
                )
            ]

    def block(self, block_id: str) -> dict[str, Any] | None:
        with self.conn() as connection:
            row = connection.execute(
                "SELECT * FROM blocks WHERE block_id = ?",
                (block_id,),
            ).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["payload"] = json.loads(data.pop("payload_json"))
        return data

    def history(self, block_id: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM events"
        args: tuple[Any, ...] = ()
        if block_id:
            query += " WHERE block_id = ?"
            args = (block_id,)
        query += " ORDER BY id ASC"
        with self.conn() as connection:
            rows = connection.execute(query, args).fetchall()
        return [
            {
                **dict(row),
                "payload": json.loads(row["payload_json"]),
            }
            for row in rows
        ]

    def replace_json(self, document_id: str, leaves: list[dict[str, Any]]) -> None:
        if not document_id.strip():
            raise ValueError("document_id is required")
        timestamp = now()
        with self.conn() as connection:
            connection.execute(
                "DELETE FROM json_values WHERE document_id = ?",
                (document_id,),
            )
            connection.executemany(
                """
                INSERT INTO json_values(
                    document_id, path, value_json, value_type, indexed_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        document_id,
                        leaf["path"],
                        json.dumps(leaf["value"], ensure_ascii=False, sort_keys=True),
                        leaf["value_type"],
                        timestamp,
                    )
                    for leaf in leaves
                ],
            )

    def query_json(
        self,
        path: str,
        document_id: str | None = None,
    ) -> list[dict[str, Any]]:
        if not path.startswith("$"):
            raise ValueError("JSON path must begin with $")
        query = "SELECT * FROM json_values WHERE path = ?"
        args: list[Any] = [path]
        if document_id:
            query += " AND document_id = ?"
            args.append(document_id)
        query += " ORDER BY document_id ASC"
        with self.conn() as connection:
            rows = connection.execute(query, args).fetchall()
        return [
            {
                "document_id": row["document_id"],
                "path": row["path"],
                "value": json.loads(row["value_json"]),
                "value_type": row["value_type"],
                "indexed_at": row["indexed_at"],
            }
            for row in rows
        ]

    def snapshot(self) -> dict[str, Any]:
        with self.conn() as connection:
            blocks = [dict(row) for row in connection.execute("SELECT * FROM blocks ORDER BY block_id")]
            events = [dict(row) for row in connection.execute("SELECT * FROM events ORDER BY id")]
            json_values = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM json_values ORDER BY document_id, path"
                )
            ]
        for block in blocks:
            block["payload"] = json.loads(block.pop("payload_json"))
        for event in events:
            event["payload"] = json.loads(event.pop("payload_json"))
        for item in json_values:
            item["value"] = json.loads(item.pop("value_json"))
        return {"blocks": blocks, "events": events, "json_values": json_values}
