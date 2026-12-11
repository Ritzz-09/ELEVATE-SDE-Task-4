"""HTTP router and request handler for the CredVault full-stack server."""

from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from credvault_backend.auth import create_session_token, verify_session_token
from credvault_backend.config import Config
from credvault_backend.repositories import ConflictError, CredVaultRepository, NotFoundError
from credvault_backend.validators import (
    validate_application_payload,
    validate_login_payload,
    validate_reject_payload,
)


MAX_BODY_BYTES = 64 * 1024  # 64 KB

TRACK_RE = re.compile(r"^/api/applications/track/([^/]+)$")
VERIFY_RE = re.compile(r"^/api/certificates/verify/([^/]+)$")
APPROVE_RE = re.compile(r"^/api/admin/applications/([^/]+)/approve$")
REJECT_RE = re.compile(r"^/api/admin/applications/([^/]+)/reject$")
REVOKE_RE = re.compile(r"^/api/admin/certificates/([^/]+)/revoke$")

CONTENT_TYPE_OVERRIDES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".ico": "image/x-icon",
}


class BadRequestError(Exception):
    """Raised when request framing or JSON decoding fails."""


class AppContext:
    """Shared dependencies attached to the HTTP server instance."""

    def __init__(self, config: Config, repo: CredVaultRepository) -> None:
        self.config = config
        self.repo = repo


class CredVaultHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server carrying the application context."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        context: AppContext,
        quiet: bool = False,
    ) -> None:
        self.context = context
        self.quiet = quiet
        super().__init__(server_address, CredVaultRequestHandler)


class CredVaultRequestHandler(BaseHTTPRequestHandler):
    """Handles REST API endpoints and serves the frontend SPA."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    @property
    def ctx(self) -> AppContext:
        return self.server.context  # type: ignore[attr-defined]

    def _cors_headers(self) -> List[Tuple[str, str]]:
        origin = self.headers.get("Origin")
        configured = self.ctx.config.cors_origin
        allow_origin = origin if (configured == "*" and origin) else configured
        headers = [
            ("Access-Control-Allow-Origin", allow_origin),
            ("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS"),
            ("Access-Control-Allow-Headers", "Content-Type, Authorization"),
            ("Access-Control-Allow-Credentials", "true"),
        ]
        if configured == "*" and origin:
            headers.append(("Vary", "Origin"))
        return headers

    def _send_json(
        self,
        status: int,
        payload: Dict[str, Any],
        extra_headers: Optional[List[Tuple[str, str]]] = None,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in self._cors_headers():
            self.send_header(name, value)
        if extra_headers:
            for name, value in extra_headers:
                self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, file_path: Path, status: int = HTTPStatus.OK) -> None:
        data = file_path.read_bytes()
        ext = file_path.suffix.lower()
        content_type = CONTENT_TYPE_OVERRIDES.get(ext)
        if not content_type:
            guessed, _ = mimetypes.guess_type(str(file_path))
            content_type = guessed or "application/octet-stream"

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if ext in (".html", ".js", ".css"):
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _serve_frontend(self, path: str) -> None:
        frontend_dir = self.ctx.config.frontend_dir.resolve()
        if not frontend_dir.is_dir():
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"success": False, "message": "Frontend directory not found"},
            )
            return

        rel_path = path.lstrip("/")
        if rel_path:
            candidate = (frontend_dir / rel_path).resolve()
            if candidate.is_relative_to(frontend_dir) and candidate.is_file():
                self._send_file(candidate)
                return

            # If a static asset with a file extension was explicitly requested and missing, return 404
            if "." in Path(rel_path).name:
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", "9")
                self.end_headers()
                self.wfile.write(b"Not Found")
                return

        index_file = frontend_dir / "index.html"
        if index_file.is_file():
            self._send_file(index_file, HTTPStatus.OK)
            return

        self._send_json(
            HTTPStatus.NOT_FOUND,
            {"success": False, "message": "Frontend entrypoint not found"},
        )

    def _read_json_body(self, allow_empty: bool = False) -> Any:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            if allow_empty:
                return None
            raise BadRequestError("Request body is required.")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise BadRequestError("Invalid Content-Length header.") from exc

        if length < 0 or length > MAX_BODY_BYTES:
            raise BadRequestError("Request body exceeds allowed size.")
        if length == 0:
            if allow_empty:
                return None
            raise BadRequestError("Request body cannot be empty.")

        raw_bytes = self.rfile.read(length)
        try:
            return json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BadRequestError("Malformed JSON request body.") from exc

    def _authenticate_admin(self) -> Optional[str]:
        """Extract and verify Bearer token or admin_session cookie; returns username or None."""
        token: Optional[str] = None
        auth_header = self.headers.get("Authorization", "").strip()
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

        if not token:
            cookie_header = self.headers.get("Cookie", "")
            if cookie_header:
                cookie = SimpleCookie()
                cookie.load(cookie_header)
                morsel = cookie.get("admin_session")
                if morsel:
                    token = morsel.value

        if not token:
            return None
        payload = verify_session_token(token, self.ctx.config.auth_secret)
        if not payload:
            return None
        return str(payload["sub"])

    def _require_admin(self) -> Optional[str]:
        username = self._authenticate_admin()
        if not username:
            self._send_json(
                HTTPStatus.UNAUTHORIZED,
                {"success": False, "message": "Admin authentication required"},
            )
            return None
        return username

    def _normalized_path_and_query(self) -> Tuple[str, Dict[str, List[str]]]:
        parsed = urlparse(self.path)
        path = parsed.path
        if path != "/" and path.endswith("/"):
            path = path[:-1]
        return path, parse_qs(parsed.query)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        for name, value in self._cors_headers():
            self.send_header(name, value)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def _dispatch(self, method: str) -> None:
        path, query = self._normalized_path_and_query()
        try:
            if method == "GET" and not (path == "/api" or path.startswith("/api/")):
                self._serve_frontend(path)
                return

            if method == "GET" and path == "/api/health":
                self._send_json(HTTPStatus.OK, {"success": True, "status": "ok"})
                return

            if method == "POST" and path == "/api/applications":
                self._handle_create_application()
                return

            if method == "GET":
                match = TRACK_RE.match(path)
                if match:
                    self._handle_track_application(unquote(match.group(1)))
                    return

                match = VERIFY_RE.match(path)
                if match:
                    self._handle_verify_certificate(unquote(match.group(1)))
                    return

            if method == "POST" and path == "/api/admin/login":
                self._handle_admin_login()
                return

            if method == "POST" and path == "/api/admin/logout":
                self._handle_admin_logout()
                return

            if method == "GET" and path == "/api/admin/session":
                username = self._require_admin()
                if not username:
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {"success": True, "authenticated": True, "username": username},
                )
                return

            if method == "GET" and path == "/api/admin/applications":
                if not self._require_admin():
                    return
                status_filter = query.get("status", [None])[0]
                if status_filter and status_filter not in ("Pending", "Approved", "Rejected"):
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"success": False, "message": "Invalid status filter"},
                    )
                    return
                apps = self.ctx.repo.list_applications(status_filter)
                self._send_json(HTTPStatus.OK, {"success": True, "applications": apps})
                return

            if method == "PATCH":
                match = APPROVE_RE.match(path)
                if match:
                    if not self._require_admin():
                        return
                    self._handle_approve_application(unquote(match.group(1)))
                    return

                match = REJECT_RE.match(path)
                if match:
                    if not self._require_admin():
                        return
                    self._handle_reject_application(unquote(match.group(1)))
                    return

            if method == "GET" and path == "/api/admin/certificates":
                if not self._require_admin():
                    return
                status_filter = query.get("status", [None])[0]
                if status_filter and status_filter not in ("Valid", "Revoked"):
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"success": False, "message": "Invalid status filter"},
                    )
                    return
                certs = self.ctx.repo.list_certificates(status_filter)
                self._send_json(HTTPStatus.OK, {"success": True, "certificates": certs})
                return

            if method in ("GET", "PATCH"):
                match = REVOKE_RE.match(path)
                if match:
                    if not self._require_admin():
                        return
                    self._handle_revoke_certificate(unquote(match.group(1)))
                    return

            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"success": False, "message": "Endpoint not found"},
            )
        except BadRequestError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"success": False, "message": str(exc)})
        except Exception:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"success": False, "message": "Internal server error"},
            )

    def _handle_create_application(self) -> None:
        raw_body = self._read_json_body(allow_empty=False)
        cleaned, errors = validate_application_payload(raw_body)
        if errors or cleaned is None:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {
                    "success": False,
                    "message": "Validation failed",
                    "errors": errors,
                },
            )
            return

        created = self.ctx.repo.create_application(cleaned)
        self._send_json(
            HTTPStatus.CREATED,
            {
                "success": True,
                "message": "Certificate request submitted successfully",
                "applicationId": created["applicationId"],
                "status": created["status"],
                "submittedAt": created["submittedAt"],
            },
        )

    def _handle_track_application(self, raw_application_id: str) -> None:
        record = self.ctx.repo.track_application(raw_application_id)
        if not record:
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"success": False, "message": "Application not found"},
            )
            return
        self._send_json(HTTPStatus.OK, {"success": True, **record})

    def _handle_verify_certificate(self, raw_certificate_id: str) -> None:
        record = self.ctx.repo.verify_certificate(raw_certificate_id)
        if not record:
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"success": False, "message": "Certificate not found"},
            )
            return
        self._send_json(HTTPStatus.OK, {"success": True, **record})

    def _handle_admin_login(self) -> None:
        raw_body = self._read_json_body(allow_empty=False)
        creds, errors = validate_login_payload(raw_body)
        if errors or creds is None:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {
                    "success": False,
                    "message": "Validation failed",
                    "errors": errors,
                },
            )
            return

        username, password = creds
        if not self.ctx.repo.verify_admin_credentials(username, password):
            self._send_json(
                HTTPStatus.UNAUTHORIZED,
                {"success": False, "message": "Invalid username or password"},
            )
            return

        token = create_session_token(
            username=username,
            secret=self.ctx.config.auth_secret,
            ttl_seconds=self.ctx.config.token_ttl_seconds,
        )
        cookie_val = (
            f"admin_session={token}; HttpOnly; Path=/; SameSite=Lax; "
            f"Max-Age={self.ctx.config.token_ttl_seconds}"
        )
        self._send_json(
            HTTPStatus.OK,
            {
                "success": True,
                "message": "Admin login successful",
                "token": token,
                "username": username,
            },
            extra_headers=[("Set-Cookie", cookie_val)],
        )

    def _handle_admin_logout(self) -> None:
        self._send_json(
            HTTPStatus.OK,
            {"success": True, "message": "Logged out"},
            extra_headers=[
                ("Set-Cookie", "admin_session=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0")
            ],
        )

    def _handle_approve_application(self, raw_application_id: str) -> None:
        try:
            app_id, certificate = self.ctx.repo.approve_application(raw_application_id)
        except NotFoundError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"success": False, "message": str(exc)})
            return
        except ConflictError as exc:
            self._send_json(HTTPStatus.CONFLICT, {"success": False, "message": str(exc)})
            return

        self._send_json(
            HTTPStatus.OK,
            {
                "success": True,
                "message": "Application approved and certificate issued",
                "applicationId": app_id,
                "status": "Approved",
                "certificateId": certificate["certificateId"],
                "certificate": certificate,
            },
        )

    def _handle_reject_application(self, raw_application_id: str) -> None:
        raw_body = self._read_json_body(allow_empty=True)
        reason, errors = validate_reject_payload(raw_body)
        if errors:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {
                    "success": False,
                    "message": "Validation failed",
                    "errors": errors,
                },
            )
            return

        try:
            result = self.ctx.repo.reject_application(raw_application_id, reason=reason)
        except NotFoundError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"success": False, "message": str(exc)})
            return
        except ConflictError as exc:
            self._send_json(HTTPStatus.CONFLICT, {"success": False, "message": str(exc)})
            return

        self._send_json(
            HTTPStatus.OK,
            {
                "success": True,
                "message": "Application rejected",
                **result,
            },
        )

    def _handle_revoke_certificate(self, raw_certificate_id: str) -> None:
        try:
            cert_id = self.ctx.repo.revoke_certificate(raw_certificate_id)
        except NotFoundError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"success": False, "message": str(exc)})
            return
        except ConflictError as exc:
            self._send_json(HTTPStatus.CONFLICT, {"success": False, "message": str(exc)})
            return

        self._send_json(
            HTTPStatus.OK,
            {
                "success": True,
                "message": "Certificate revoked",
                "certificateId": cert_id,
                "status": "Revoked",
            },
        )
