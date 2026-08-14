"""
db.py
Handles all SQLite database interactions for the System Health Monitor.

Why SQLite:
    Zero-setup, file-based RDBMS — perfect for a lightweight monitoring
    tool that still needs proper relational storage (as opposed to just
    dumping metrics into a text/log file). Schema and query patterns here
    translate directly to Postgres/MySQL/Oracle if this were scaled up.
"""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

_DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "metrics.db"

# SHM_DB_PATH lets the systemd service (or a manual run) point the
# database at a specific location -- e.g. under
# ~/.local/share/sys-health-monitor -- without editing source. Read
# directly here (rather than importing config) to avoid a circular
# import, since config is meant to be the leaf module other files
# depend on.
_env_override = os.environ.get("SHM_DB_PATH")
DB_PATH = Path(_env_override) if _env_override else _DEFAULT_DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    cpu_percent REAL NOT NULL,
    memory_percent REAL NOT NULL,
    disk_percent REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'OK'
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    threshold REAL NOT NULL,
    message TEXT NOT NULL
);
"""


@contextmanager
def get_connection(db_path: Path = None):
    """Context manager so callers never forget to close a connection."""
    if db_path is None:
        db_path = DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path = None) -> None:
    """Create tables if they don't already exist. Safe to call every run."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA)


def insert_metric(
    timestamp: str, cpu: float, memory: float, disk: float,
    status: str = "OK", db_path: Path = None,
) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO metrics (timestamp, cpu_percent, memory_percent, "
            "disk_percent, status) VALUES (?, ?, ?, ?, ?)",
            (timestamp, cpu, memory, disk, status),
        )
        return cursor.lastrowid


def insert_alert(
    timestamp: str, metric_name: str, metric_value: float,
    threshold: float, message: str, db_path: Path = None,
) -> int:
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO alerts (timestamp, metric_name, metric_value, "
            "threshold, message) VALUES (?, ?, ?, ?, ?)",
            (timestamp, metric_name, metric_value, threshold, message),
        )
        return cursor.lastrowid


def get_recent_metrics(limit: int = 20, db_path: Path = None):
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM metrics ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]


def get_all_alerts(db_path: Path = None):
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_average_usage(db_path: Path = None):
    """Simple aggregate query — demonstrates SQL beyond basic CRUD."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT AVG(cpu_percent) as avg_cpu, "
            "AVG(memory_percent) as avg_memory, "
            "AVG(disk_percent) as avg_disk FROM metrics"
        ).fetchone()
        return dict(row) if row else {}
