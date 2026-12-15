from api_case import ApiTestCase
from src.db import connect
from src.security import hash_token


class AuthTests(ApiTestCase):
    def test_protected_routes_require_bearer_token(self):
        routes = (
            ("GET", "/staff", None),
            ("GET", "/tickets", None),
            ("GET", "/tickets/1", None),
            ("POST", "/tickets", {
                "customer_name": "Alex", "customer_phone": "0123456", "complaint": "Printer offline",
            }),
            ("PATCH", "/tickets/1/assign", {"staff_username": "staff1"}),
            ("PATCH", "/tickets/1/status?status=in_progress", None),
            ("POST", "/tickets/1/suggest", None),
            ("POST", "/predict-device", {"complaint": "Printer offline"}),
        )
        for method, url, payload in routes:
            with self.subTest(method=method, url=url):
                response = self.client.request(method, url, json=payload)
                self.assertEqual(response.status_code, 401, response.text)
                self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_session_stores_token_hash(self):
        response = self.client.post(
            "/auth/token", data={"username": "admin", "password": "test-password"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["token_type"], "bearer")
        with connect() as db:
            hashes = {row["token_hash"] for row in db.execute("SELECT token_hash FROM sessions")}
        self.assertIn(hash_token(body["access_token"]), hashes)
        self.assertNotIn(body["access_token"], hashes)

    def test_login_rejects_bad_password_and_expired_token(self):
        failed = self.client.post("/auth/token", data={"username": "admin", "password": "wrong"})
        self.assertEqual(failed.status_code, 401)
        self.assertNotIn("access_token", failed.json())

        expired = self.login("staff2")
        token = expired["Authorization"].removeprefix("Bearer ")
        with connect() as db:
            db.execute("UPDATE sessions SET expires_at = 0 WHERE token_hash = ?", (hash_token(token),))
        response = self.client.get("/tickets", headers=expired)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")
