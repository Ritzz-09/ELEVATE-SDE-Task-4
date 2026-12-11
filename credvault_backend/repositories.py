"""Data access and domain operations for Applications, Certificates, and Admins."""

from datetime import datetime, timezone
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from credvault_backend.auth import verify_password
from credvault_backend.db import Database
from credvault_backend.validators import normalize_lookup_id


class ConflictError(Exception):
    """Raised when an operation violates a state transition rule."""


class NotFoundError(Exception):
    """Raised when a requested entity does not exist."""


def _utc_timestamp_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _next_sequential_id(conn: sqlite3.Connection, table: str, column: str, prefix: str) -> str:
    """Allocate the next sequential ID like APP-0001 or CERT-0001 inside a transaction."""
    rows = conn.execute(f"SELECT {column} FROM {table}").fetchall()
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
    max_num = 0
    for row in rows:
        match = pattern.match(row[column])
        if match:
            max_num = max(max_num, int(match.group(1)))
    next_num = max_num + 1
    return f"{prefix}-{next_num:04d}"


def _row_to_application(row: sqlite3.Row) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "applicationId": row["applicationId"],
        "name": row["name"],
        "phone": row["phone"],
        "gender": row["gender"],
        "city": row["city"],
        "state": row["state"],
        "status": row["status"],
        "submittedAt": row["submittedAt"],
    }
    if row["rejectionReason"] is not None:
        item["rejectionReason"] = row["rejectionReason"]
    return item


def _row_to_certificate(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "certificateId": row["certificateId"],
        "applicationId": row["applicationId"],
        "name": row["name"],
        "phone": row["phone"],
        "city": row["city"],
        "state": row["state"],
        "issuedOn": row["issuedOn"],
        "status": row["status"],
    }


class CredVaultRepository:
    """Encapsulates all SQLite queries and state transitions."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def create_application(self, payload: Dict[str, str]) -> Dict[str, Any]:
        """Insert a new certificate application in Pending state with a unique ID."""
        submitted_at = _utc_timestamp_iso()
        with self.db.transaction() as conn:
            application_id = _next_sequential_id(conn, "applications", "applicationId", "APP")
            conn.execute(
                """
                INSERT INTO applications (
                    applicationId, name, phone, gender, city, state, status, submittedAt
                ) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)
                """,
                (
                    application_id,
                    payload["name"],
                    payload["phone"],
                    payload["gender"],
                    payload["city"],
                    payload["state"],
                    submitted_at,
                ),
            )
        return {
            "applicationId": application_id,
            "status": "Pending",
            "submittedAt": submitted_at,
        }

    def track_application(self, raw_application_id: str) -> Optional[Dict[str, Any]]:
        """Look up public tracking fields for an application ID."""
        lookup_id = normalize_lookup_id(raw_application_id)
        if not lookup_id:
            return None
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT applicationId, name, status, submittedAt, city, state, rejectionReason
                FROM applications
                WHERE UPPER(applicationId) = ?
                """,
                (lookup_id,),
            ).fetchone()
        if not row:
            return None
        result: Dict[str, Any] = {
            "applicationId": row["applicationId"],
            "name": row["name"],
            "status": row["status"],
            "submittedAt": row["submittedAt"],
            "city": row["city"],
            "state": row["state"],
        }
        if row["rejectionReason"] is not None:
            result["rejectionReason"] = row["rejectionReason"]
        return result

    def verify_certificate(self, raw_certificate_id: str) -> Optional[Dict[str, Any]]:
        """Look up public verification details for a certificate ID."""
        lookup_id = normalize_lookup_id(raw_certificate_id)
        if not lookup_id:
            return None
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT
                    c.certificateId,
                    c.applicationId,
                    a.name,
                    a.phone,
                    c.issuedOn,
                    c.status
                FROM certificates c
                JOIN applications a ON a.applicationId = c.applicationId
                WHERE UPPER(c.certificateId) = ?
                """,
                (lookup_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "certificateId": row["certificateId"],
            "applicationId": row["applicationId"],
            "name": row["name"],
            "phone": row["phone"],
            "issuedOn": row["issuedOn"],
            "status": row["status"],
        }

    def verify_admin_credentials(self, username: str, password: str) -> bool:
        """Check admin username and password against stored hash."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT password FROM admins WHERE username = ?",
                (username,),
            ).fetchone()
        if not row:
            return False
        return verify_password(password, row["password"])

    def list_applications(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all applications ordered newest first, optionally filtered by status."""
        with self.db.connection() as conn:
            if status_filter:
                rows = conn.execute(
                    """
                    SELECT applicationId, name, phone, gender, city, state, status, submittedAt, rejectionReason
                    FROM applications
                    WHERE status = ?
                    ORDER BY submittedAt DESC, applicationId DESC
                    """,
                    (status_filter,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT applicationId, name, phone, gender, city, state, status, submittedAt, rejectionReason
                    FROM applications
                    ORDER BY submittedAt DESC, applicationId DESC
                    """
                ).fetchall()
        return [_row_to_application(row) for row in rows]

    def approve_application(self, raw_application_id: str) -> Tuple[str, Dict[str, Any]]:
        """Approve a Pending application and issue a new Valid certificate atomically."""
        lookup_id = normalize_lookup_id(raw_application_id)
        issued_on = _today_iso()
        with self.db.transaction() as conn:
            app_row = conn.execute(
                """
                SELECT applicationId, name, phone, city, state, status
                FROM applications
                WHERE UPPER(applicationId) = ?
                """,
                (lookup_id,),
            ).fetchone()
            if not app_row:
                raise NotFoundError("Application not found")
            if app_row["status"] != "Pending":
                raise ConflictError(
                    f"Application {app_row['applicationId']} is already {app_row['status']}"
                )

            actual_app_id = app_row["applicationId"]
            cert_id = _next_sequential_id(conn, "certificates", "certificateId", "CERT")

            conn.execute(
                "UPDATE applications SET status = 'Approved' WHERE applicationId = ?",
                (actual_app_id,),
            )
            conn.execute(
                """
                INSERT INTO certificates (certificateId, applicationId, issuedOn, status)
                VALUES (?, ?, ?, 'Valid')
                """,
                (cert_id, actual_app_id, issued_on),
            )

        certificate = {
            "certificateId": cert_id,
            "applicationId": actual_app_id,
            "name": app_row["name"],
            "phone": app_row["phone"],
            "city": app_row["city"],
            "state": app_row["state"],
            "issuedOn": issued_on,
            "status": "Valid",
        }
        return actual_app_id, certificate

    def reject_application(
        self, raw_application_id: str, reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """Reject a Pending application with an optional reason."""
        lookup_id = normalize_lookup_id(raw_application_id)
        with self.db.transaction() as conn:
            app_row = conn.execute(
                "SELECT applicationId, status FROM applications WHERE UPPER(applicationId) = ?",
                (lookup_id,),
            ).fetchone()
            if not app_row:
                raise NotFoundError("Application not found")
            if app_row["status"] != "Pending":
                raise ConflictError(
                    f"Application {app_row['applicationId']} is already {app_row['status']}"
                )

            actual_app_id = app_row["applicationId"]
            conn.execute(
                """
                UPDATE applications
                SET status = 'Rejected', rejectionReason = ?
                WHERE applicationId = ?
                """,
                (reason, actual_app_id),
            )

        result: Dict[str, Any] = {
            "applicationId": actual_app_id,
            "status": "Rejected",
        }
        if reason is not None:
            result["reason"] = reason
        return result

    def list_certificates(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all issued certificates joined with applicant details."""
        with self.db.connection() as conn:
            if status_filter:
                rows = conn.execute(
                    """
                    SELECT
                        c.certificateId,
                        c.applicationId,
                        a.name,
                        a.phone,
                        a.city,
                        a.state,
                        c.issuedOn,
                        c.status
                    FROM certificates c
                    JOIN applications a ON a.applicationId = c.applicationId
                    WHERE c.status = ?
                    ORDER BY c.issuedOn DESC, c.certificateId DESC
                    """,
                    (status_filter,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        c.certificateId,
                        c.applicationId,
                        a.name,
                        a.phone,
                        a.city,
                        a.state,
                        c.issuedOn,
                        c.status
                    FROM certificates c
                    JOIN applications a ON a.applicationId = c.applicationId
                    ORDER BY c.issuedOn DESC, c.certificateId DESC
                    """
                ).fetchall()
        return [_row_to_certificate(row) for row in rows]

    def revoke_certificate(self, raw_certificate_id: str) -> str:
        """Revoke a Valid certificate without modifying its original application record."""
        lookup_id = normalize_lookup_id(raw_certificate_id)
        with self.db.transaction() as conn:
            cert_row = conn.execute(
                "SELECT certificateId, status FROM certificates WHERE UPPER(certificateId) = ?",
                (lookup_id,),
            ).fetchone()
            if not cert_row:
                raise NotFoundError("Certificate not found")
            if cert_row["status"] == "Revoked":
                raise ConflictError(
                    f"Certificate {cert_row['certificateId']} is already Revoked"
                )

            actual_cert_id = cert_row["certificateId"]
            conn.execute(
                "UPDATE certificates SET status = 'Revoked' WHERE certificateId = ?",
                (actual_cert_id,),
            )
        return actual_cert_id
