"""SQLite database initialization, schema management, and seed data."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from credvault_backend.auth import hash_password
from credvault_backend.config import Config


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS applications (
    applicationId TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    gender TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Pending', 'Approved', 'Rejected')),
    submittedAt TEXT NOT NULL,
    rejectionReason TEXT
);

CREATE TABLE IF NOT EXISTS certificates (
    certificateId TEXT PRIMARY KEY,
    applicationId TEXT NOT NULL UNIQUE,
    issuedOn TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Valid', 'Revoked')),
    FOREIGN KEY (applicationId) REFERENCES applications(applicationId) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS admins (
    username TEXT PRIMARY KEY,
    password TEXT NOT NULL
);
"""

SAMPLE_APPLICATIONS = [
    ("APP-0098", "Daniel Brooks", "(303) 555-0119", "Male", "Denver", "Colorado", "Approved", "2026-10-12T09:15:00Z", None),
    ("APP-0101", "Elena Rostova", "(415) 555-0142", "Female", "San Francisco", "California", "Pending", "2026-12-01T10:30:00Z", None),
    ("APP-0102", "Marcus Vance", "(512) 555-0198", "Male", "Austin", "Texas", "Approved", "2026-11-28T14:20:00Z", None),
    ("APP-0103", "Priya Nair", "(206) 555-0174", "Female", "Seattle", "Washington", "Rejected", "2026-11-25T11:05:00Z", "Incomplete residency verification"),
    ("APP-0104", "Jordan Hayes", "(312) 555-0136", "Other", "Chicago", "Illinois", "Pending", "2026-12-04T16:45:00Z", None),
    ("APP-0105", "Sophia Chen", "(617) 555-0163", "Female", "Boston", "Massachusetts", "Approved", "2026-11-20T08:50:00Z", None),
]

SAMPLE_CERTIFICATES = [
    ("CERT-0101", "APP-0102", "2026-11-29", "Valid"),
    ("CERT-0102", "APP-0105", "2026-11-21", "Valid"),
    ("CERT-0103", "APP-0098", "2026-10-14", "Revoked"),
]


class Database:
    """Manages SQLite connections, schema setup, and initial data seeding."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        """Open a SQLite connection configured with Row factory and foreign keys."""
        conn = sqlite3.connect(self.db_path, timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a SQLite connection and guarantee it is closed on exit."""
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Context manager executing operations inside an immediate SQLite transaction."""
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            yield conn
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def init_db(self, config: Config) -> None:
        """Create tables and seed default admin and optional sample records if empty."""
        with self.connection() as conn:
            conn.executescript(SCHEMA_SQL)
            if self.db_path != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL;")

            existing_admin = conn.execute(
                "SELECT username FROM admins WHERE username = ?",
                (config.admin_username,),
            ).fetchone()
            if not existing_admin:
                conn.execute(
                    "INSERT INTO admins (username, password) VALUES (?, ?)",
                    (config.admin_username, hash_password(config.admin_password)),
                )

            if config.seed_sample_data:
                app_count = conn.execute("SELECT COUNT(*) AS cnt FROM applications").fetchone()["cnt"]
                if app_count == 0:
                    conn.executemany(
                        """
                        INSERT INTO applications (
                            applicationId, name, phone, gender, city, state, status, submittedAt, rejectionReason
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        SAMPLE_APPLICATIONS,
                    )
                    conn.executemany(
                        """
                        INSERT INTO certificates (
                            certificateId, applicationId, issuedOn, status
                        ) VALUES (?, ?, ?, ?)
                        """,
                        SAMPLE_CERTIFICATES,
                    )
