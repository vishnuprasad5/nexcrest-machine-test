from fastapi.testclient import TestClient

from api_case import ApiTestCase
from src.main import app


class TicketApiTests(ApiTestCase):
    def test_combined_filters_keep_staff_scope(self):
        def create_assigned(complaint, staff_id):
            response = self.create_ticket(complaint)
            self.assertEqual(response.status_code, 201, response.text)
            ticket_id = response.json()["id"]
            assigned = self.client.patch(
                f"/tickets/{ticket_id}/assign", headers=self.admin, json={"assigned_to": staff_id},
            )
            self.assertEqual(assigned.status_code, 200, assigned.text)
            return ticket_id

        mine = create_assigned("My printer is offline.", 2)
        another_staff = create_assigned("My printer has a paper jam.", 3)
        create_assigned("My laptop is slow.", 2)
        in_progress = create_assigned("My printer shows streaks.", 2)
        update = self.client.patch(
            f"/tickets/{in_progress}/status?status=in_progress", headers=self.staff1,
        )
        self.assertEqual(update.status_code, 200, update.text)

        url = "/tickets?status=open&device_type=printer"
        admin_results = self.client.get(url, headers=self.admin)
        staff_results = self.client.get(url, headers=self.staff1)
        self.assertEqual(admin_results.status_code, 200, admin_results.text)
        self.assertEqual(staff_results.status_code, 200, staff_results.text)
        self.assertEqual({ticket["id"] for ticket in admin_results.json()}, {mine, another_staff})
        self.assertEqual([ticket["id"] for ticket in staff_results.json()], [mine])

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
        self.assertEqual(self.client.get("/tickets?status=invalid", headers=self.admin).status_code, 422)
        self.assertEqual(self.client.get("/tickets/999", headers=self.admin).status_code, 404)
        invalid_contact = self.client.post(
            "/tickets", headers=self.admin, json={"customer_name": "Alex", "complaint": "Printer offline."},
        )
        self.assertEqual(invalid_contact.status_code, 422)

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
