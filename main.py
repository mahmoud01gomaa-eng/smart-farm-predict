import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, Query
from pydantic import BaseModel, ConfigDict, Field
from fastapi.staticfiles import StaticFiles


PROJECT_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get(
        "CROP_MODEL_PATH",
        str(PROJECT_DIR / "crop_yield_random_forest.joblib"),
    )
)
DATABASE_PATH = Path(
    os.environ.get(
        "CROP_DATABASE_PATH",
        str(PROJECT_DIR / "SmartCrop-database-main" / "smartcrop.db"),
    )
).expanduser()

if not MODEL_PATH.is_file():
    raise FileNotFoundError(
        f"Model file not found: {MODEL_PATH}. Set CROP_MODEL_PATH or place "
        "crop_yield_random_forest.joblib beside api.py."
    )

artifact = joblib.load(MODEL_PATH)
model = artifact["model"]
feature_columns = artifact["feature_columns"]
season_columns = [name for name in feature_columns if name.startswith("season_")]
season_names = [name.removeprefix("season_") for name in season_columns]
numeric_columns = [name for name in feature_columns if name not in season_columns]

if not season_names or not hasattr(model, "predict_proba"):
    raise ValueError("The model artifact does not contain the expected classifier schema.")


WEATHER_NOTE = (
    "For future-year forecasts, supply weather forecasts or climatology "
    "available at prediction time, not future observed weather."
)


class PredictionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    crop_year: int = Field(ge=1997, le=2100)
    centroid_lat: float = Field(ge=-90, le=90)
    centroid_lon: float = Field(ge=-180, le=180)
    elevation_m: float
    soil_ph_h2o_0_5cm: float = Field(ge=0, le=14)
    soil_total_n_g_kg_0_5cm: float
    soil_soc_g_kg_0_5cm: float
    soil_cec_cmol_kg_0_5cm: float
    soil_clay_pct_0_5cm: float = Field(ge=0, le=100)
    soil_sand_pct_0_5cm: float = Field(ge=0, le=100)
    soil_bulk_density_kg_dm3_0_5cm: float
    soil_org_c_density_kg_m3_0_5cm: float
    soil_coarse_frag_pct_0_5cm: float = Field(ge=0, le=100)
    temp_mean_c: float
    temp_max_c: float
    temp_min_c: float
    humidity_pct: float = Field(ge=0, le=100)
    rainfall_mm: float = Field(ge=0)
    rain_days_proxy_mm_per_day: float = Field(ge=0)
    solar_mj_m2_day: float = Field(ge=0)
    wind_m_s: float = Field(ge=0)
    season: Literal["Autumn", "Kharif", "Rabi", "Summer", "Whole Year", "Winter"]


app = FastAPI(
    title="Crop Prediction API",
    description=(
        "Predicts the most likely crop from the supplied soil, weather, location, "
        "year, and season features."
    ),
    version="1.0.0",
)


def save_prediction(
    payload: PredictionInput,
    predictions: list[dict[str, str | float]],
    training_years: list[int],
) -> int:
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"Database file not found: {DATABASE_PATH}. Set CROP_DATABASE_PATH "
            "or place smartcrop.db in SmartCrop-database-main."
        )

    input_values = payload.model_dump()
    input_columns = tuple(input_values)
    column_sql = ", ".join(input_columns)
    placeholders = ", ".join("?" for _ in input_columns)

    with closing(sqlite3.connect(DATABASE_PATH, timeout=10)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS PREDICTION (
                    prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    crop_year INTEGER NOT NULL,
                    centroid_lat REAL NOT NULL,
                    centroid_lon REAL NOT NULL,
                    elevation_m REAL NOT NULL,
                    soil_ph_h2o_0_5cm REAL NOT NULL,
                    soil_total_n_g_kg_0_5cm REAL NOT NULL,
                    soil_soc_g_kg_0_5cm REAL NOT NULL,
                    soil_cec_cmol_kg_0_5cm REAL NOT NULL,
                    soil_clay_pct_0_5cm REAL NOT NULL,
                    soil_sand_pct_0_5cm REAL NOT NULL,
                    soil_bulk_density_kg_dm3_0_5cm REAL NOT NULL,
                    soil_org_c_density_kg_m3_0_5cm REAL NOT NULL,
                    soil_coarse_frag_pct_0_5cm REAL NOT NULL,
                    temp_mean_c REAL NOT NULL,
                    temp_max_c REAL NOT NULL,
                    temp_min_c REAL NOT NULL,
                    humidity_pct REAL NOT NULL,
                    rainfall_mm REAL NOT NULL,
                    rain_days_proxy_mm_per_day REAL NOT NULL,
                    solar_mj_m2_day REAL NOT NULL,
                    wind_m_s REAL NOT NULL,
                    season TEXT NOT NULL,
                    training_years TEXT NOT NULL,
                    weather_note TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS PREDICTION_RESULT (
                    prediction_result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prediction_id INTEGER NOT NULL,
                    rank INTEGER NOT NULL CHECK (rank >= 1),
                    crop TEXT NOT NULL,
                    probability REAL NOT NULL CHECK (probability BETWEEN 0 AND 1),
                    probability_percent REAL NOT NULL
                        CHECK (probability_percent BETWEEN 0 AND 100),
                    UNIQUE (prediction_id, rank),
                    FOREIGN KEY (prediction_id)
                        REFERENCES PREDICTION(prediction_id)
                )
                """
            )
            cursor = connection.execute(
                f"""
                INSERT INTO PREDICTION (
                    {column_sql}, training_years, weather_note
                ) VALUES (
                    {placeholders}, ?, ?
                )
                """,
                (
                    *(input_values[column] for column in input_columns),
                    json.dumps(training_years),
                    WEATHER_NOTE,
                ),
            )
            prediction_id = cursor.lastrowid
            connection.executemany(
                """
                INSERT INTO PREDICTION_RESULT (
                    prediction_id, rank, crop, probability, probability_percent
                ) VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        prediction_id,
                        rank,
                        prediction["crop"],
                        prediction["probability"],
                        prediction["probability_percent"],
                    )
                    for rank, prediction in enumerate(predictions, start=1)
                ],
            )

    return prediction_id


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_PATH.name,
        "training_years": artifact["training_years"],
        "classes": len(model.classes_),
    }


@app.get("/metadata")
def metadata():
    return {
        "training_years": artifact["training_years"],
        "seasons": season_names,
        "required_numeric_fields": numeric_columns,
        "crop_classes": model.classes_.tolist(),
    }


@app.post("/predict")
def predict(payload: PredictionInput, top_n: int = Query(default=3, ge=1, le=10)):
    values = payload.model_dump()
    season = values.pop("season")
    row = {name: values[name] for name in numeric_columns}
    row.update({name: int(name == f"season_{season}") for name in season_columns})
    model_input = pd.DataFrame([row]).reindex(columns=feature_columns, fill_value=0)

    probabilities = model.predict_proba(model_input)[0]
    best_indices = np.argsort(probabilities)[::-1][:top_n]
    predictions = [
        {
            "crop": str(model.classes_[index]),
            "probability": float(probabilities[index]),
            "probability_percent": round(float(probabilities[index] * 100), 2),
        }
        for index in best_indices
    ]

    training_years = [int(year) for year in artifact["training_years"]]
    prediction_id = save_prediction(payload, predictions, training_years)

    return {
        "prediction_id": prediction_id,
        "input_year": payload.crop_year,
        "top_predictions": predictions,
        "training_years": training_years,
        "weather_note": WEATHER_NOTE,
    }


app.mount(
    "/",
    StaticFiles(directory=PROJECT_DIR / "static", html=True),
    name="web",
)
