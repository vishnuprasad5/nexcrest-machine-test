import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.config import settings
from src.db import connect
from src.main import app
from src.security import hash_password


class TicketApiTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(settings, "database_path", Path(folder) / "test.sqlite3"))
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

    def test_ticket_workflow_and_role_restrictions(self):
        self.assertEqual(self.client.get("/tickets").status_code, 401)
        self.assertEqual(self.client.get("/tickets", headers={"Authorization": "Bearer bad"}).status_code, 401)
        self.assertEqual(self.create_ticket(headers=self.staff1).status_code, 403)

        response = self.create_ticket()
        self.assertEqual(response.status_code, 201, response.text)
        ticket = response.json()
        ticket_id = ticket["id"]
        url = f"/tickets/{ticket_id}"
        self.assertEqual(ticket["raw_complaint"], "  My printer is offline  ")
        self.assertEqual(ticket["status"], "open")
        self.assertEqual(ticket["ai_sources"], [])
        self.assertEqual(self.client.get("/tickets", headers=self.staff1).json(), [])

        start = {"status": "in_progress"}
        close = {"status": "closed", "resolution_note": "Reconnected the printer."}
        self.assertEqual(self.client.patch(f"{url}/status", headers=self.admin, json=start).status_code, 422)
        self.assertEqual(self.client.patch(f"{url}/status", headers=self.admin, json=close).status_code, 422)

        assignment = {"assigned_to": 2}
        self.assertEqual(self.client.patch(f"{url}/assign", headers=self.staff1, json=assignment).status_code, 403)
        self.assertIsNone(self.client.get(url, headers=self.admin).json()["assigned_to"])
        self.assertEqual(self.client.patch(f"{url}/assign", headers=self.admin, json=assignment).status_code, 200)
        self.assertEqual(self.client.get(url, headers=self.staff2).status_code, 404)
        self.assertEqual(self.client.post(f"{url}/suggest", headers=self.staff2).status_code, 404)
        self.assertEqual(self.client.patch(f"{url}/status", headers=self.staff2, json=start).status_code, 404)

        started = self.client.patch(f"{url}/status", headers=self.staff1, json=start)
        self.assertEqual(started.status_code, 200, started.text)
        self.assertEqual(started.json()["status"], "in_progress")
        missing_note = self.client.patch(f"{url}/status", headers=self.staff1, json={"status": "closed"})
        self.assertEqual(missing_note.status_code, 422)
        self.assertEqual(self.client.get(url, headers=self.staff1).json()["status"], "in_progress")
        closed = self.client.patch(f"{url}/status", headers=self.staff1, json=close)
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertEqual(closed.json()["id"], ticket_id)
        self.assertEqual(closed.json()["status"], "closed")
        self.assertEqual(self.client.patch(f"{url}/status", headers=self.staff1, json=start).status_code, 422)

        filtered = self.client.get("/tickets?status=closed&device_type=printer", headers=self.staff1)
        self.assertEqual([item["id"] for item in filtered.json()], [ticket_id])
        self.assertEqual(self.client.get("/tickets?status=closed", headers=self.staff2).json(), [])
        with TestClient(app) as restarted:
            persisted = restarted.get(url, headers=self.staff1).json()
            self.assertEqual(persisted["resolution_note"], close["resolution_note"])

    def test_validation_and_rule_based_classification(self):
        for complaint in ("  ", "washing machine makes noise", "asdf 123 help", "x" * 2001):
            with self.subTest(complaint=complaint[:50]):
                self.assertEqual(self.create_ticket(complaint).status_code, 422)
        self.assertEqual(self.client.get("/tickets", headers=self.admin).json(), [])
        self.assertEqual(self.client.get("/tickets?device_type=tablet", headers=self.admin).status_code, 422)
        self.assertEqual(self.client.get("/tickets/999", headers=self.admin).status_code, 404)

        for complaint, device, priority in (
            ("My HP printer has a paper jam light, urgent for office", "printer", "high"),
            ("Laptop very slow aanu, disk 100% kaanikkunnu", "laptop", "low"),
            ("Phone back panel is bulging and hot when charging", "mobile", "high"),
            ("Charging cable needs to be shaken for my Redmi phone", "mobile", "medium"),
        ):
            with self.subTest(complaint=complaint):
                response = self.create_ticket(complaint)
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(response.json()["device_type"], device)
                self.assertEqual(response.json()["priority"], priority)
                self.assertEqual(response.json()["ai_mode"], "rules_only")
