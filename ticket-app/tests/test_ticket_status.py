from api_case import ApiTestCase
from src.main import app


class TicketStatusTests(ApiTestCase):
    def test_invalid_dropdown_requests_preserve_current_status(self):
        created = self.create_ticket()
        self.assertEqual(created.status_code, 201, created.text)
        url = f"/tickets/{created.json()['id']}"
        assigned = self.client.patch(f"{url}/assign", headers=self.admin, json={"assigned_to": 2})
        self.assertEqual(assigned.status_code, 200, assigned.text)

        for request in ("", "?status=unknown", "?status=open", "?status=closed"):
            with self.subTest(request=request):
                response = self.client.patch(f"{url}/status{request}", headers=self.staff1)
                self.assertEqual(response.status_code, 422, response.text)
                current = self.client.get(url, headers=self.staff1).json()
                self.assertEqual(current["status"], "open")
                self.assertEqual(current["updated_at"], assigned.json()["updated_at"])

    def test_status_dropdown_and_resolution_note(self):
        operation = app.openapi()["paths"]["/tickets/{id}/status"]["patch"]
        parameters = {parameter["name"]: parameter for parameter in operation["parameters"]}
        self.assertEqual(parameters["status"]["schema"]["enum"], ["in_progress", "closed"])

        ticket = self.create_ticket().json()
        url = f"/tickets/{ticket['id']}"
        assigned = self.client.patch(f"{url}/assign", headers=self.admin, json={"assigned_to": 2})
        self.assertEqual(assigned.status_code, 200, assigned.text)
        started = self.client.patch(f"{url}/status?status=in_progress", headers=self.staff1)
        self.assertEqual(started.status_code, 200, started.text)

        conflict = self.client.patch(
            f"{url}/status?status=closed", headers=self.staff1, json={"status": "in_progress"},
        )
        self.assertEqual(conflict.status_code, 422, conflict.text)
        missing_note = self.client.patch(f"{url}/status?status=closed", headers=self.staff1)
        self.assertEqual(missing_note.status_code, 422, missing_note.text)
        closed = self.client.patch(
            f"{url}/status?status=closed", headers=self.staff1,
            json={"resolution_note": "Reconnected the printer."},
        )
        self.assertEqual(closed.status_code, 200, closed.text)
        self.assertEqual(closed.json()["status"], "closed")
