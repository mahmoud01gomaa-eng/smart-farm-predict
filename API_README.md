# Crop Prediction API

The API loads `crop_yield_random_forest.joblib` from the project directory by default.
Set `CROP_MODEL_PATH` to use a model stored elsewhere.

Predictions are saved to `SmartCrop-database-main/smartcrop.db` by default.
Set `CROP_DATABASE_PATH` to use another existing SQLite database file. On the first
prediction, the API creates `PREDICTION` and `PREDICTION_RESULT` tables if they do
not already exist. Each prediction row stores a snapshot of the submitted inputs,
the model training years, and the weather note; result rows store each ranked crop
and its probability.

## Install and run

Use the same Python environment that matches the scikit-learn version used to train
the model:

```powershell
python -m pip install -r requirements-api.txt
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` for the Arabic/English web interface. The service
binds to localhost by default. Interactive API documentation is at
`http://127.0.0.1:8000/docs`.

## Endpoints

- `GET /health` reports whether the model loaded.
- `GET /metadata` returns supported seasons, model classes, and required numeric fields.
- `POST /predict?top_n=3` returns the top crop predictions and their probabilities.
  `top_n` must be between 1 and 10.

Example request:

```json
{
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
  "season": "Kharif"
}
```

Example response:

```json
{
  "prediction_id": 1,
  "input_year": 2015,
  "top_predictions": [
    {
      "crop": "Rice",
      "probability": 0.72,
      "probability_percent": 72.0
    },
    {
      "crop": "Wheat",
      "probability": 0.18,
      "probability_percent": 18.0
    },
    {
      "crop": "Maize",
      "probability": 0.10,
      "probability_percent": 10.0
    }
  ],
  "training_years": [1997, 2013],
  "weather_note": "For future-year forecasts, supply weather forecasts or climatology available at prediction time, not future observed weather."
}
```

The example values illustrate the request format only and are not recommendations.
The model was trained using 1997–2013 data. For future years, submit weather forecasts
or climatology available at prediction time, not future observed weather. Prediction
probabilities are model scores and should not be assumed to be calibrated confidence.
