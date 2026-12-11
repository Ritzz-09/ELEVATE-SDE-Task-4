"""End-to-end integration tests for the CredVault full-stack server."""

import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.parse import quote

from credvault_backend.config import Config
from server import create_server


class CredVaultFullStackTestCase(unittest.TestCase):
    """Spins up a real HTTP server backed by a temporary SQLite database per test."""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "test_credvault.db")
        self.config = Config(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
            auth_secret="test-secret-key-for-hmac",
            token_ttl_seconds=3600,
            admin_username="admin",
            admin_password="secret-password",
            seed_sample_data=True,
            cors_origin="*",
        )
        self.server = create_server(self.config, quiet=True)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmpdir.cleanup()

    def _request_raw(
        self,
        method: str,
        path: str,
        body: object = None,
        headers: dict[str, str] | None = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, http.client.HTTPMessage, bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        req_headers = dict(headers or {})
        payload_bytes: bytes | None = raw_body
        if body is not None:
            payload_bytes = json.dumps(body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        if payload_bytes is not None:
            req_headers["Content-Length"] = str(len(payload_bytes))

        conn.request(method, path, body=payload_bytes, headers=req_headers)
        resp = conn.getresponse()
        raw = resp.read()
        conn.close()
        return resp.status, resp.headers, raw

    def _request(
        self,
        method: str,
        path: str,
        body: object = None,
        headers: dict[str, str] | None = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, http.client.HTTPMessage, dict]:
        status, resp_headers, raw = self._request_raw(
            method, path, body=body, headers=headers, raw_body=raw_body
        )
        text = raw.decode("utf-8")
        parsed = json.loads(text) if text else {}
        return status, resp_headers, parsed

    def _login_admin(self) -> tuple[str, str]:
        status, headers, data = self._request(
            "POST",
            "/api/admin/login",
            body={"username": "admin", "password": "secret-password"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        token = data["token"]
        cookie_header = headers.get("Set-Cookie", "")
        self.assertIn("admin_session=", cookie_header)
        cookie_pair = cookie_header.split(";", 1)[0]
        return token, cookie_pair

    def test_frontend_spa_and_static_assets(self) -> None:
        for route in (
            "/",
            "/request",
            "/track",
            "/verify",
            "/admin/login",
            "/admin/applications",
            "/admin/certificates",
        ):
            status, headers, raw = self._request_raw("GET", route)
            self.assertEqual(status, 200, f"Expected 200 for {route}")
            self.assertIn("text/html", headers.get("Content-Type", ""))
            self.assertIn(b'<div id="app"></div>', raw)

        status, headers, raw = self._request_raw("GET", "/css/styles.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", headers.get("Content-Type", ""))
        self.assertIn(b"--primary", raw)

        status, headers, raw = self._request_raw("GET", "/js/api.js")
        self.assertEqual(status, 200)
        self.assertIn("application/javascript", headers.get("Content-Type", ""))
        self.assertIn(b"/api/applications", raw)

        status, _, _ = self._request_raw("GET", "/js/nonexistent.js")
        self.assertEqual(status, 404)

    def test_health_and_cors_preflight(self) -> None:
        status, _, data = self._request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")

        status, headers, _ = self._request(
            "OPTIONS",
            "/api/applications",
            headers={"Origin": "http://localhost:8095"},
        )
        self.assertEqual(status, 204)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "http://localhost:8095")
        self.assertIn("PATCH", headers.get("Access-Control-Allow-Methods", ""))

    def test_submit_application_validation_errors(self) -> None:
        status, _, data = self._request("POST", "/api/applications", body={"name": "Alex"})
        self.assertEqual(status, 400)
        self.assertFalse(data["success"])
        self.assertIn("phone", data["errors"])
        self.assertIn("gender", data["errors"])
        self.assertIn("city", data["errors"])
        self.assertIn("state", data["errors"])

        status, _, data = self._request(
            "POST",
            "/api/applications",
            body={
                "name": "Alex",
                "phone": "123",
                "gender": "Unknown",
                "city": "Boston",
                "state": "Massachusetts",
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("phone", data["errors"])
        self.assertIn("gender", data["errors"])

    def test_submit_and_track_application(self) -> None:
        status, _, created = self._request(
            "POST",
            "/api/applications",
            body={
                "name": "Jordan Taylor",
                "phone": "(415) 555-0192",
                "gender": "male",
                "city": "Seattle",
                "state": "Washington",
            },
        )
        self.assertEqual(status, 201)
        self.assertTrue(created["success"])
        self.assertEqual(created["status"], "Pending")
        app_id = created["applicationId"]
        self.assertEqual(app_id, "APP-0106")

        status, _, tracked = self._request("GET", f"/api/applications/track/{app_id}")
        self.assertEqual(status, 200)
        self.assertEqual(tracked["applicationId"], app_id)
        self.assertEqual(tracked["name"], "Jordan Taylor")
        self.assertEqual(tracked["status"], "Pending")
        self.assertIn("submittedAt", tracked)

        encoded = quote(f"#{app_id.lower()}", safe="")
        status, _, tracked_hash = self._request("GET", f"/api/applications/track/{encoded}")
        self.assertEqual(status, 200)
        self.assertEqual(tracked_hash["applicationId"], app_id)

        status, _, missing = self._request("GET", "/api/applications/track/APP-9999")
        self.assertEqual(status, 404)
        self.assertFalse(missing["success"])

    def test_admin_auth_guards_session_and_login(self) -> None:
        for method, path in [
            ("GET", "/api/admin/session"),
            ("GET", "/api/admin/applications"),
            ("PATCH", "/api/admin/applications/APP-0101/approve"),
            ("PATCH", "/api/admin/applications/APP-0101/reject"),
            ("GET", "/api/admin/certificates"),
            ("GET", "/api/admin/certificates/CERT-0101/revoke"),
        ]:
            status, _, data = self._request(method, path)
            self.assertEqual(status, 401, f"Expected 401 for {method} {path}")
            self.assertFalse(data["success"])

        status, _, data = self._request(
            "POST",
            "/api/admin/login",
            body={"username": "admin", "password": "wrong"},
        )
        self.assertEqual(status, 401)
        self.assertFalse(data["success"])

        token, cookie_pair = self._login_admin()
        status, _, sess = self._request(
            "GET",
            "/api/admin/session",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(sess["authenticated"])
        self.assertEqual(sess["username"], "admin")

        s1, _, d1 = self._request(
            "GET",
            "/api/admin/applications",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(s1, 200)
        self.assertGreaterEqual(len(d1["applications"]), 6)

        s2, _, d2 = self._request(
            "GET",
            "/api/admin/certificates",
            headers={"Cookie": cookie_pair},
        )
        self.assertEqual(s2, 200)
        self.assertGreaterEqual(len(d2["certificates"]), 3)

    def test_approve_verify_and_revoke_lifecycle(self) -> None:
        token, _ = self._login_admin()
        auth_headers = {"Authorization": f"Bearer {token}"}

        status, _, created = self._request(
            "POST",
            "/api/applications",
            body={
                "name": "Maya Lin",
                "phone": "+1 202-555-0144",
                "gender": "Female",
                "city": "Portland",
                "state": "Oregon",
            },
        )
        self.assertEqual(status, 201)
        app_id = created["applicationId"]

        status, _, approved = self._request(
            "PATCH",
            f"/api/admin/applications/{app_id}/approve",
            headers=auth_headers,
        )
        self.assertEqual(status, 200)
        self.assertTrue(approved["success"])
        self.assertEqual(approved["status"], "Approved")
        cert_id = approved["certificateId"]
        self.assertEqual(cert_id, "CERT-0104")

        status, _, verified = self._request("GET", f"/api/certificates/verify/{cert_id}")
        self.assertEqual(status, 200)
        self.assertEqual(verified["certificateId"], cert_id)
        self.assertEqual(verified["name"], "Maya Lin")
        self.assertEqual(verified["phone"], "+1 202-555-0144")
        self.assertEqual(verified["status"], "Valid")

        status, _, revoked = self._request(
            "GET",
            f"/api/admin/certificates/{cert_id}/revoke",
            headers=auth_headers,
        )
        self.assertEqual(status, 200)
        self.assertTrue(revoked["success"])
        self.assertEqual(revoked["status"], "Revoked")

        status, _, verified_after = self._request("GET", f"/api/certificates/verify/{cert_id}")
        self.assertEqual(status, 200)
        self.assertEqual(verified_after["status"], "Revoked")

        status, _, tracked_after = self._request("GET", f"/api/applications/track/{app_id}")
        self.assertEqual(status, 200)
        self.assertEqual(tracked_after["status"], "Approved")

    def test_reject_application_with_and_without_reason(self) -> None:
        token, _ = self._login_admin()
        auth_headers = {"Authorization": f"Bearer {token}"}

        status, _, rejected = self._request(
            "PATCH",
            "/api/admin/applications/APP-0101/reject",
            body={"reason": "Phone number could not be verified"},
            headers=auth_headers,
        )
        self.assertEqual(status, 200)
        self.assertEqual(rejected["status"], "Rejected")

        status, _, rejected_no_body = self._request(
            "PATCH",
            "/api/admin/applications/APP-0104/reject",
            headers=auth_headers,
        )
        self.assertEqual(status, 200)
        self.assertEqual(rejected_no_body["status"], "Rejected")

        status, _, tracked = self._request("GET", "/api/applications/track/APP-0101")
        self.assertEqual(status, 200)
        self.assertEqual(tracked["status"], "Rejected")
        self.assertEqual(tracked["rejectionReason"], "Phone number could not be verified")

    def test_persistence_across_server_restart(self) -> None:
        status, _, created = self._request(
            "POST",
            "/api/applications",
            body={
                "name": "Nadia Patel",
                "phone": "555-010-2233",
                "gender": "Female",
                "city": "Austin",
                "state": "Texas",
            },
        )
        self.assertEqual(status, 201)
        app_id = created["applicationId"]

        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

        self.server = create_server(self.config, quiet=True)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        status, _, tracked = self._request("GET", f"/api/applications/track/{app_id}")
        self.assertEqual(status, 200)
        self.assertEqual(tracked["name"], "Nadia Patel")


if __name__ == "__main__":
    unittest.main()
