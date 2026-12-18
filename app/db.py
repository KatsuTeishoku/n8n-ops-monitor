"""Postgres log. The database is not published to the host."""
from __future__ import annotations

import os
import zlib
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS attempts (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        event_id text NOT NULL,
        attempt integer NOT NULL,
        job_name text NOT NULL,
        source text NOT NULL,
        scenario text NOT NULL,
        state text NOT NULL,
        error_class text,
        message text NOT NULL,
        backoff_ms integer NOT NULL DEFAULT 0,
        duration_ms integer NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (event_id, attempt)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sheet_rows (
        event_id text PRIMARY KEY,
        job_name text NOT NULL,
        state text NOT NULL,
        attempts integer NOT NULL,
        error_class text,
        message text NOT NULL,
        destination text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alerts (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        event_id text NOT NULL,
        channel text NOT NULL,
        posted boolean NOT NULL,
        destination text NOT NULL,
        body text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (event_id, channel)
    )
    """,
)


def database_url() -> str:
    return os.environ["DATABASE_URL"]


def connect():
    return psycopg.connect(database_url(), row_factory=dict_row)


def init_schema() -> None:
    import time

    last = None
    for _ in range(30):
        try:
            with connect() as conn:
                for statement in STATEMENTS:
                    conn.execute(statement)
                conn.commit()
            return
        except Exception as exc:
            last = exc
            time.sleep(1)
    raise SystemExit(f"postgres not ready: {last}")


def _key(event_id: str) -> int:
    return zlib.crc32(event_id.encode("utf-8")) & 0x7FFFFFFF


@contextmanager
def locked(event_id: str):
    conn = connect()
    key = _key(event_id)
    try:
        conn.execute("SELECT pg_advisory_lock(%s::bigint)", (key,))
        yield conn
    finally:
        try:
            conn.execute("SELECT pg_advisory_unlock(%s::bigint)", (key,))
            conn.commit()
        except Exception:
            pass
        conn.close()


def fetch_attempts(conn, event_id: str) -> list[dict]:
    return list(conn.execute(
        """
        SELECT event_id, attempt, job_name, source, scenario, state, error_class, message, backoff_ms, duration_ms
        FROM attempts WHERE event_id = %s ORDER BY attempt
        """,
        (event_id,),
    ).fetchall())


def insert_attempt(conn, row: dict) -> dict:
    stored = conn.execute(
        """
        INSERT INTO attempts (event_id, attempt, job_name, source, scenario, state, error_class, message, backoff_ms, duration_ms)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING event_id, attempt, job_name, source, scenario, state, error_class, message, backoff_ms, duration_ms
        """,
        (
            row["event_id"], row["attempt"], row["job_name"], row["source"], row["scenario"],
            row["state"], row["error_class"], row["message"], row["backoff_ms"], row["duration_ms"],
        ),
    ).fetchone()
    conn.commit()
    return stored


def fetch_sheet(conn, event_id: str) -> dict | None:
    return conn.execute(
        "SELECT event_id, job_name, state, attempts, error_class, message, destination FROM sheet_rows WHERE event_id = %s",
        (event_id,),
    ).fetchone()


def insert_sheet(conn, row: dict) -> dict:
    stored = conn.execute(
        """
        INSERT INTO sheet_rows (event_id, job_name, state, attempts, error_class, message, destination)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING event_id, job_name, state, attempts, error_class, message, destination
        """,
        (row["event_id"], row["job_name"], row["state"], row["attempts"], row["error_class"], row["message"], row["destination"]),
    ).fetchone()
    conn.commit()
    return stored


def fetch_alerts(conn, event_id: str) -> list[dict]:
    return list(conn.execute(
        "SELECT event_id, channel, posted, destination, body FROM alerts WHERE event_id = %s ORDER BY id",
        (event_id,),
    ).fetchall())


def insert_alert(conn, row: dict) -> None:
    conn.execute(
        """
        INSERT INTO alerts (event_id, channel, posted, destination, body)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (row["event_id"], row["channel"], row["posted"], row["destination"], row["body"]),
    )
    conn.commit()


def recent(limit: int = 12) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT event_id, attempt, job_name, scenario, state, error_class, message, backoff_ms
            FROM attempts ORDER BY id DESC LIMIT %s
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def stats() -> dict:
    with connect() as conn:
        attempts = conn.execute("SELECT count(*) AS n FROM attempts").fetchone()["n"]
        by_state = {
            row["state"]: row["n"]
            for row in conn.execute("SELECT state, count(*) AS n FROM attempts GROUP BY state").fetchall()
        }
        events = conn.execute("SELECT count(DISTINCT event_id) AS n FROM attempts").fetchone()["n"]
        dead_events = conn.execute(
            "SELECT count(DISTINCT event_id) AS n FROM attempts WHERE state = 'dead'"
        ).fetchone()["n"]
        sheets = conn.execute("SELECT count(*) AS n FROM sheet_rows").fetchone()["n"]
        alerts = conn.execute("SELECT count(*) AS n FROM alerts").fetchone()["n"]
        posted = conn.execute("SELECT count(*) AS n FROM alerts WHERE posted").fetchone()["n"]
    return {
        "attempts": attempts,
        "by_state": by_state,
        "events": events,
        "dead_events": dead_events,
        "sheet_rows": sheets,
        "alerts": alerts,
        "alerts_posted": posted,
    }


def reset() -> None:
    with connect() as conn:
        conn.execute("TRUNCATE attempts, sheet_rows, alerts RESTART IDENTITY")
        conn.commit()


def ping() -> bool:
    with connect() as conn:
        conn.execute("SELECT 1")
    return True
