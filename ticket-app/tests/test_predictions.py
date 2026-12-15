import tempfile
from pathlib import Path
from unittest.mock import patch

import joblib

from api_case import ApiTestCase
from src.config import settings


class PredictionTests(ApiTestCase):
    def test_invalid_prediction_inputs_do_not_load_model(self):
        with patch("src.routes.predictions.load_pipeline") as load:
            for payload in ({}, {"complaint": ""}, {"complaint": "x" * 2001}):
                with self.subTest(payload=str(payload)[:50]):
                    response = self.client.post("/predict-device", headers=self.admin, json=payload)
                    self.assertEqual(response.status_code, 422, response.text)
        load.assert_not_called()

    def test_predict_device_authentication_and_pipeline_reload(self):
        model_path = Path(__file__).resolve().parents[2] / "ml-training" / "device_classifier.joblib"
        self.assertTrue(model_path.is_file(), "Run the device classifier notebook to create the model.")
        complaint = "My printer shows a paper jam."
        payload = {"complaint": complaint}
        url = "/predict-device"
        self.assertEqual(self.client.post(url, json=payload).status_code, 401)
        invalid = self.client.post(url, headers=self.staff1, json={"complaint": "   "})
        self.assertEqual(invalid.status_code, 422)

        with tempfile.TemporaryDirectory() as folder:
            copy_path = Path(folder) / "classifier.joblib"
            original = joblib.load(model_path)
            joblib.dump(original, copy_path)
            expected = original.predict([complaint])[0]
            self.assertEqual(expected, "printer")
            with patch.object(settings, "model_path", copy_path):
                response = self.client.post(url, headers=self.staff1, json=payload)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json(), {"predicted_device": expected})
            with patch.object(settings, "model_path", Path(folder) / "missing.joblib"):
                response = self.client.post(url, headers=self.admin, json=payload)
                self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.get("/tickets", headers=self.admin).json(), [])
