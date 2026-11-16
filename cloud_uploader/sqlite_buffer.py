
import sqlite3
from pathlib import Path

import json

import hashlib

# Local database file
DB_PATH = Path(__file__).resolve().parent / "data" / "mqtt_buffer.db"



def initialize_buffer():
    """Create the SQLite database and message queue if needed."""

    # Create the data folder if it does not exist.
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS outgoing_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                topic TEXT NOT NULL,
                envelope_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

    finally:
        connection.close()

    return DB_PATH


def enqueue_message(envelope):
    """Store a validated JSON envelope in the local SQLite queue."""

    event_id = envelope["payload"]["event_id"]
    topic = envelope["topic"]

    envelope_json = json.dumps(
        envelope,
        ensure_ascii=False,
        allow_nan=False
    )

    with sqlite3.connect(DB_PATH, timeout=10) as connection:
        cursor = connection.execute(
            """
            INSERT INTO outgoing_messages
                (event_id, topic, envelope_json)
            VALUES (?, ?, ?)
            ON CONFLICT(event_id) DO NOTHING
            """,
            (event_id, topic, envelope_json)
        )

        connection.commit()

        return cursor.rowcount == 1



def get_pending_messages(limit=10):
    """Read the oldest pending messages from SQLite."""

    connection = sqlite3.connect(DB_PATH, timeout=10)

    try:
        rows = connection.execute(
            """
            SELECT id, event_id, topic, envelope_json, attempts
            FROM outgoing_messages
            WHERE status = 'pending'
            ORDER BY id ASC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

    finally:
        connection.close()

    messages = []

    for row in rows:
        messages.append({
            "id": row[0],
            "event_id": row[1],
            "topic": row[2],
            "envelope": json.loads(row[3]),
            "attempts": row[4]
        })

    return messages




def increment_attempts(message_id):
    """Record an HTTP delivery attempt for a pending message."""

    with sqlite3.connect(DB_PATH, timeout=10) as connection:
        cursor = connection.execute(
            """
            UPDATE outgoing_messages
            SET attempts = attempts + 1
            WHERE id = ? AND status = 'pending'
            """,
            (message_id,)
        )

        connection.commit()

        return cursor.rowcount == 1



def mark_delivered(message_id):
    """Mark a message as delivered after Azure confirms storage."""

    with sqlite3.connect(DB_PATH, timeout=10) as connection:
        cursor = connection.execute(
            """
            UPDATE outgoing_messages
            SET status = 'delivered'
            WHERE id = ? AND status = 'pending'
            """,
            (message_id,)
        )

        connection.commit()

        return cursor.rowcount == 1



def mark_blocked(message_id):
    """Block a pending message without deleting it."""

    with sqlite3.connect(DB_PATH, timeout=10) as connection:
        cursor = connection.execute(
            """
            UPDATE outgoing_messages
            SET status = 'blocked'
            WHERE id = ? AND status = 'pending'
            """,
            (message_id,)
        )

        connection.commit()

        return cursor.rowcount == 1



def get_next_sequence(source_id: str) -> int:
    """
    Generate and persist the next sequence number
    for a given source_id.

    Uses the existing SQLite database.
    """

    if not isinstance(source_id, str) or not source_id.strip():
        raise ValueError("source_id must be a non-empty string")

    with sqlite3.connect(DB_PATH, timeout=10) as conn:

        # Lock the database for a safe read-and-update transaction.
        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS source_sequences (
                source_id TEXT PRIMARY KEY,
                last_sequence INTEGER NOT NULL
            )
        """)

        row = conn.execute(
            """
            SELECT last_sequence
            FROM source_sequences
            WHERE source_id = ?
            """,
            (source_id,)
        ).fetchone()

        next_sequence = 1 if row is None else row[0] + 1

        conn.execute(
            """
            INSERT INTO source_sequences (source_id, last_sequence)
            VALUES (?, ?)
            ON CONFLICT(source_id)
            DO UPDATE SET last_sequence = excluded.last_sequence
            """,
            (source_id, next_sequence)
        )

        return next_sequence



def is_replayed_retained_message(topic: str, payload_bytes: bytes) -> bool:
    """
    Check whether a retained MQTT message matches
    the latest successfully buffered payload for this topic.
    """

    payload_hash = hashlib.sha256(payload_bytes).hexdigest()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS mqtt_last_payload (
                topic TEXT PRIMARY KEY,
                payload_hash TEXT NOT NULL
            )
        """)

        row = conn.execute(
            """
            SELECT payload_hash
            FROM mqtt_last_payload
            WHERE topic = ?
            """,
            (topic,)
        ).fetchone()

        return row is not None and row[0] == payload_hash


def remember_mqtt_message(topic: str, payload_bytes: bytes) -> None:
    """
    Remember the original MQTT payload after all
    converted messages have been buffered successfully.
    """

    payload_hash = hashlib.sha256(payload_bytes).hexdigest()

    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS mqtt_last_payload (
                topic TEXT PRIMARY KEY,
                payload_hash TEXT NOT NULL
            )
        """)

        conn.execute(
            """
            INSERT INTO mqtt_last_payload (topic, payload_hash)
            VALUES (?, ?)
            ON CONFLICT(topic)
            DO UPDATE SET payload_hash = excluded.payload_hash
            """,
            (topic, payload_hash)
        )
