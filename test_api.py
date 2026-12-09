from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import api


VALID_INPUT = {
    "crop_year": 2015,
    "centroid_lat": 20.0,
    "centroid_lon": 78.0,
    "elevation_m": 200.0,
    "soil_ph_h2o_0_5cm": 6.5,
    "soil_total_n_g_kg_0_5cm": 1.5,
    "soil_soc_g_kg_0_5cm": 20.0,
    "soil_cec_cmol_kg_0_5cm": 15.0,
    "soil_clay_pct_0_5cm": 30.0,
    "soil_sand_pct_0_5cm": 40.0,
    "soil_bulk_density_kg_dm3_0_5cm": 1.3,
    "soil_org_c_density_kg_m3_0_5cm": 20.0,
    "soil_coarse_frag_pct_0_5cm": 5.0,
    "temp_mean_c": 25.0,
    "temp_max_c": 32.0,
    "temp_min_c": 18.0,
    "humidity_pct": 60.0,
    "rainfall_mm": 800.0,
    "rain_days_proxy_mm_per_day": 3.0,
    "solar_mj_m2_day": 18.0,
    "wind_m_s": 2.0,
    "season": "Kharif",
}


class CropPredictionApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.database_path = Path(cls.temp_dir.name) / "smartcrop.db"
        sqlite3.connect(cls.database_path).close()
        cls.database_patch = patch.object(api, "DATABASE_PATH", cls.database_path)
        cls.database_patch.start()
        cls.client = TestClient(api.app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.database_patch.stop()
        cls.temp_dir.cleanup()

    def test_health_reports_loaded_model(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_homepage_serves_bilingual_smart_crop_ui(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Smart Crop", response.text)
        self.assertIn('lang="ar" dir="rtl"', response.text)
        self.assertIn('href="/styles.css"', response.text)

    def test_frontend_assets_are_served(self):
        self.assertEqual(self.client.get("/styles.css").status_code, 200)
        self.assertEqual(self.client.get("/app.js").status_code, 200)
        self.assertEqual(self.client.get("/favicon.svg").status_code, 200)

    def test_predict_returns_top_three_crop_probabilities(self):
        response = self.client.post("/predict", json=VALID_INPUT)

        self.assertEqual(response.status_code, 200)
        predictions = response.json()["top_predictions"]
        self.assertGreater(response.json()["prediction_id"], 0)
        self.assertEqual(len(predictions), 3)
        self.assertTrue(all(0 <= item["probability"] <= 1 for item in predictions))
        self.assertTrue(all(item["crop"] for item in predictions))

        with closing(sqlite3.connect(self.database_path)) as connection:
            saved_input = connection.execute(
                """
                SELECT crop_year, centroid_lat, season
                FROM PREDICTION
                WHERE prediction_id = ?
                """,
                (response.json()["prediction_id"],),
            ).fetchone()
            saved_results = connection.execute(
                """
                SELECT rank, crop, probability
                FROM PREDICTION_RESULT
                WHERE prediction_id = ?
                ORDER BY rank
                """,
                (response.json()["prediction_id"],),
            ).fetchall()

        self.assertEqual(
            saved_input,
            (
                VALID_INPUT["crop_year"],
                VALID_INPUT["centroid_lat"],
                VALID_INPUT["season"],
            ),
        )
        self.assertEqual(len(saved_results), 3)
        self.assertEqual([row[0] for row in saved_results], [1, 2, 3])
        self.assertEqual(
            [(row[1], row[2]) for row in saved_results],
            [
                (item["crop"], item["probability"])
                for item in predictions
            ],
        )

    def test_predict_rejects_unknown_season(self):
        response = self.client.post(
            "/predict", json={**VALID_INPUT, "season": "Monsoon"}
        )

        self.assertEqual(response.status_code, 422)

    def test_predict_rejects_unexpected_fields(self):
        response = self.client.post(
            "/predict", json={**VALID_INPUT, "dominant_crop": "Rice"}
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
