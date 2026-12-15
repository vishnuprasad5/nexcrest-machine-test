import json
from unittest.mock import patch

import httpx
from pydantic import SecretStr

from api_case import ApiTestCase
from src.config import settings
from src.services import gemini


class TicketExtractionTests(ApiTestCase):
    def test_staff_cannot_trigger_gemini_ticket_creation(self):
        with (
            patch.object(settings, "gemini_api_key", SecretStr("mock-gemini")),
            patch.object(gemini, "generate_json") as generate,
        ):
            response = self.create_ticket("Printer offline.", headers=self.staff1)
        self.assertEqual(response.status_code, 403, response.text)
        generate.assert_not_called()
        self.assertEqual(self.client.get("/tickets", headers=self.admin).json(), [])

    def test_provider_rate_limit_falls_back_without_retry(self):
        request = httpx.Request("POST", "https://example.test")
        error = httpx.HTTPStatusError(
            "Rate limited", request=request, response=httpx.Response(429, request=request),
        )
        with (
            patch.object(settings, "gemini_api_key", SecretStr("mock-gemini")),
            patch.object(settings, "rag_timeout_seconds", 2.5),
            patch.object(gemini, "generate_json", side_effect=error) as generate,
        ):
            response = self.create_ticket("Printer offline.")
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["ai_mode"], "rules_only")
        self.assertIn("unavailable", response.json()["warning"])
        generate.assert_called_once()
        self.assertEqual(generate.call_args.args[0].timeout.read, 2.5)

    def test_ticket_extraction_retries_and_applies_policy(self):
        good = json.dumps({
            "device_type": "mobile", "issue_summary": "Battery is swollen.", "priority": "low",
        })
        invalid_priority = good.replace('"low"', '"immediate"')
        complaint = "  The phone battery is swollen.  "
        with (
            patch.object(settings, "gemini_api_key", SecretStr("mock-gemini")),
            patch.object(gemini, "generate_json", side_effect=[invalid_priority, good]) as generate,
        ):
            response = self.create_ticket(complaint)
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(response.status_code, 201, response.text)
        ticket = response.json()
        self.assertEqual(ticket["issue_summary"], "Battery is swollen.")
        self.assertEqual(ticket["priority"], "high")
        self.assertEqual(ticket["raw_complaint"], complaint)
        self.assertEqual(ticket["ai_mode"], "gemini")
        self.assertIsNone(ticket["warning"])
        self.assertEqual(json.loads(generate.call_args.args[2]), {"complaint": complaint})

    def test_ticket_extraction_falls_back_after_malformed_output_or_timeout(self):
        cases = [
            (["bad JSON", "still bad"], 2, "invalid"),
            ([httpx.ReadTimeout("Simulated timeout")], 1, "timed out"),
        ]
        for outputs, attempts, warning in cases:
            with (
                self.subTest(warning=warning),
                patch.object(settings, "gemini_api_key", SecretStr("mock-gemini")),
                patch.object(gemini, "generate_json", side_effect=outputs) as generate,
            ):
                response = self.create_ticket("Printer offline.")
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(generate.call_count, attempts)
                self.assertEqual(response.json()["ai_mode"], "rules_only")
                self.assertIn(warning, response.json()["warning"])

    def test_ticket_extraction_rejects_unsupported_and_unclear_complaints(self):
        for outcome, complaint, message in (
            ("unsupported", "My washing machine will not spin.", "Unsupported"),
            ("unsupported", "My dehumidifier leaks.", "Unsupported"),
            ("unclear", "It is broken.", "Please clarify"),
        ):
            output = json.dumps({"device_type": outcome, "issue_summary": None, "priority": None})
            with (
                self.subTest(outcome=outcome),
                patch.object(settings, "gemini_api_key", SecretStr("mock-gemini")),
                patch.object(gemini, "generate_json", return_value=output),
            ):
                response = self.create_ticket(complaint)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertIn(message, response.json()["detail"])
        self.assertEqual(self.client.get("/tickets", headers=self.admin).json(), [])
