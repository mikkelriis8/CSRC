from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from services.cloud_uploader.data_adapter import CloudState, ROOM_ID


class SQLiteBuffer:
    """Persistent outbox shared by the consumer and upload scheduler."""

    def __init__(self, path: str | Path) -> None:
        self.__path = Path(path)

    @contextmanager
    def __connection(self):
        connection = sqlite3.connect(self.__path, timeout=10)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.__path.parent.mkdir(parents=True, exist_ok=True)
        with self.__connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS outgoing_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    topic TEXT NOT NULL,
                    envelope_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS source_sequences (
                    source_id TEXT PRIMARY KEY,
                    last_sequence INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS mqtt_last_payload (
                    topic TEXT PRIMARY KEY,
                    payload_hash TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_outgoing_status_id
                    ON outgoing_messages(status, id);
            """)

    def enqueue(self, topic: str, payload: str, retained: bool, states: list[CloudState]) -> int:
        """Persist all derived events and replay metadata in one transaction."""
        if not states:
            return 0
        payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        received_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        with self.__connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if retained:
                previous = connection.execute(
                    "SELECT payload_hash FROM mqtt_last_payload WHERE topic = ?", (topic,)
                ).fetchone()
                if previous is not None and previous[0] == payload_hash:
                    return 0

            for state in states:
                sequence = connection.execute("""
                    INSERT INTO source_sequences (source_id, last_sequence) VALUES (?, 1)
                    ON CONFLICT(source_id) DO UPDATE SET last_sequence = last_sequence + 1
                    RETURNING last_sequence
                """, (state.source_id,)).fetchone()[0]
                event_id = str(uuid4())
                envelope = {
                    "topic": state.topic,
                    "payload": {
                        "event_id": event_id, "event_time": received_at,
                        "room_id": ROOM_ID, "source_id": state.source_id,
                        "value": state.value, "sequence": sequence,
                    },
                    "edge_received_time": received_at,
                    "mqtt_retained": retained,
                }
                connection.execute("""
                    INSERT INTO outgoing_messages (event_id, topic, envelope_json)
                    VALUES (?, ?, ?)
                """, (event_id, state.topic, json.dumps(envelope, allow_nan=False)))

            connection.execute("""
                INSERT INTO mqtt_last_payload (topic, payload_hash) VALUES (?, ?)
                ON CONFLICT(topic) DO UPDATE SET payload_hash = excluded.payload_hash
            """, (topic, payload_hash))
            return len(states)

    def pending(self, limit: int = 10) -> list[dict]:
        with self.__connection() as connection:
            rows = connection.execute("""
                SELECT id, event_id, topic, envelope_json, attempts
                FROM outgoing_messages WHERE status = 'pending'
                ORDER BY id LIMIT ?
            """, (limit,)).fetchall()
        return [{"id": row[0], "event_id": row[1], "topic": row[2],
                 "envelope": json.loads(row[3]), "attempts": row[4]} for row in rows]

    def increment_attempts(self, message_id: int) -> bool:
        with self.__connection() as connection:
            return connection.execute("""
                UPDATE outgoing_messages SET attempts = attempts + 1
                WHERE id = ? AND status = 'pending'
            """, (message_id,)).rowcount == 1

    def mark_delivered(self, message_id: int) -> bool:
        return self.__set_status(message_id, "delivered")

    def mark_blocked(self, message_id: int) -> bool:
        return self.__set_status(message_id, "blocked")

    def __set_status(self, message_id: int, status: str) -> bool:
        with self.__connection() as connection:
            return connection.execute("""
                UPDATE outgoing_messages SET status = ? WHERE id = ? AND status = 'pending'
            """, (status, message_id)).rowcount == 1
