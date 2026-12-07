import unittest

from fastapi.testclient import TestClient

from api import app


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
        cls.client = TestClient(app)

    def test_health_reports_loaded_model(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_predict_returns_top_three_crop_probabilities(self):
        response = self.client.post("/predict", json=VALID_INPUT)

        self.assertEqual(response.status_code, 200)
        predictions = response.json()["top_predictions"]
        self.assertEqual(len(predictions), 3)
        self.assertTrue(all(0 <= item["probability"] <= 1 for item in predictions))
        self.assertTrue(all(item["crop"] for item in predictions))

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
