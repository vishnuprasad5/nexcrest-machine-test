from api_case import ApiTestCase


class StaffTests(ApiTestCase):
    def test_reassignment_transfers_staff_access(self):
        created = self.create_ticket()
        self.assertEqual(created.status_code, 201, created.text)
        ticket = f"/tickets/{created.json()['id']}"
        first = self.client.patch(f"{ticket}/assign", headers=self.admin, json={"assigned_to": 2})
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(self.client.get(ticket, headers=self.staff1).status_code, 200)

        missing = self.client.patch(f"{ticket}/assign", headers=self.admin, json={"assigned_to": 999})
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self.client.get(ticket, headers=self.staff1).json()["assigned_to"], 2)

        reassigned = self.client.patch(
            f"{ticket}/assign", headers=self.admin, json={"staff_username": "staff2"},
        )
        self.assertEqual(reassigned.status_code, 200, reassigned.text)
        self.assertEqual(self.client.get(ticket, headers=self.staff1).status_code, 404)
        self.assertEqual(self.client.get(ticket, headers=self.staff2).json()["assigned_to"], 3)

    def test_admin_lists_staff_and_assigns_by_username(self):
        self.assertEqual(self.client.get("/staff").status_code, 401)
        self.assertEqual(self.client.get("/staff", headers=self.staff1).status_code, 403)
        staff = self.client.get("/staff", headers=self.admin)
        self.assertEqual(staff.json(), [
            {"id": 2, "username": "staff1"}, {"id": 3, "username": "staff2"},
        ])

        ticket = self.create_ticket().json()
        url = f"/tickets/{ticket['id']}/assign"
        for payload, status in (
            ({}, 422),
            ({"assigned_to": 2, "staff_username": "staff1"}, 422),
            ({"staff_username": "admin"}, 422),
            ({"staff_username": "unknown"}, 404),
        ):
            with self.subTest(payload=payload):
                response = self.client.patch(url, headers=self.admin, json=payload)
                self.assertEqual(response.status_code, status, response.text)
        response = self.client.patch(url, headers=self.admin, json={"staff_username": "staff2"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["assigned_to"], 3)
        self.assertEqual(self.client.get(f"/tickets/{ticket['id']}", headers=self.staff2).status_code, 200)
