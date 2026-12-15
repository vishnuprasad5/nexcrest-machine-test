import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.config import settings
from src.db import connect
from src.main import app
from src.security import hash_password


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(settings, "database_path", Path(folder) / "test.sqlite3"))
        self.enterContext(patch.object(settings, "gemini_api_key", SecretStr("")))
        self.client = self.enterContext(TestClient(app))
        password_hash = hash_password("test-password")
        with connect() as db:
            db.executemany(
                "INSERT INTO users (id, username, password_hash, role) VALUES (?, ?, ?, ?)",
                [
                    (1, "admin", password_hash, "admin"),
                    (2, "staff1", password_hash, "staff"),
                    (3, "staff2", password_hash, "staff"),
                ],
            )
        self.admin = self.login("admin")
        self.staff1 = self.login("staff1")
        self.staff2 = self.login("staff2")

    def login(self, username):
        response = self.client.post(
            "/auth/token", data={"username": username, "password": "test-password"}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def create_ticket(self, complaint="  My printer is offline  ", headers=None):
        return self.client.post(
            "/tickets", headers=self.admin if headers is None else headers,
            json={"customer_name": "Alex", "customer_phone": "0123456", "complaint": complaint},
        )
