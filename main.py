
import os
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
import pandas as pd

from fastapi import FastAPI, Query
from pydantic import BaseModel, ConfigDict, Field
from fastapi.staticfiles import StaticFiles


# ==========================================
# Project Paths
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent

MODEL_PATH = Path(
    os.environ.get(
        "CROP_MODEL_PATH",
        str(PROJECT_DIR / "crop_yield_random_forest.joblib"),
    )
)


# ==========================================
# Load Machine Learning Model
# ==========================================

if not MODEL_PATH.is_file():
    raise FileNotFoundError(
        f"Model file not found: {MODEL_PATH}. "
        "Check CROP_MODEL_PATH or place the model file "
        "beside api.py."
    )

artifact = joblib.load(MODEL_PATH)

model = artifact["model"]

feature_columns = artifact["feature_columns"]

season_columns = [
    name for name in feature_columns
    if name.startswith("season_")
]

season_names = [
    name.removeprefix("season_")
    for name in season_columns
]

numeric_columns = [
    name for name in feature_columns
    if name not in season_columns
]

if not season_names or not hasattr(model, "predict_proba"):
    raise ValueError(
        "The model artifact does not contain "
        "the expected classifier schema."
    )


# ==========================================
# Weather Information
# ==========================================

WEATHER_NOTE = (
    "For future-year forecasts, supply weather forecasts "
    "or climatology available at prediction time, "
    "not future observed weather."
)


# ==========================================
# Input Validation
# ==========================================

class PredictionInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False
    )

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

    soil_coarse_frag_pct_0_5cm: float = Field(
        ge=0,
        le=100
    )

    temp_mean_c: float
    temp_max_c: float
    temp_min_c: float

    humidity_pct: float = Field(ge=0, le=100)

    rainfall_mm: float = Field(ge=0)
    rain_days_proxy_mm_per_day: float = Field(ge=0)

    solar_mj_m2_day: float = Field(ge=0)
    wind_m_s: float = Field(ge=0)

    season: Literal[
        "Autumn",
        "Kharif",
        "Rabi",
        "Summer",
        "Whole Year",
        "Winter"
    ]


# ==========================================
# FastAPI Application
# ==========================================

app = FastAPI(
    title="Crop Prediction API",

    description=(
        "Predicts the most likely crop from the supplied "
        "soil, weather, location, year, and season features."
    ),

    version="1.0.0"
)


# ==========================================
# Health Check
# ==========================================

@app.get("/health")
def health():

    return {
        "status": "ok",
        "model": MODEL_PATH.name,
        "training_years": artifact["training_years"],
        "classes": len(model.classes_)
    }


# ==========================================
# Model Metadata
# ==========================================

@app.get("/metadata")
def metadata():

    return {
        "training_years": artifact["training_years"],
        "seasons": season_names,
        "required_numeric_fields": numeric_columns,
        "crop_classes": model.classes_.tolist()
    }


# ==========================================
# Crop Prediction
# ==========================================

@app.post("/predict")
def predict(
    payload: PredictionInput,
    top_n: int = Query(default=3, ge=1, le=10)
):

    # Convert input data
    values = payload.model_dump()

    # Extract season
    season = values.pop("season")

    # Prepare numeric features
    row = {
        name: values[name]
        for name in numeric_columns
    }

    # Encode season
    row.update({
        name: int(name == f"season_{season}")
        for name in season_columns
    })

    # Prepare model input
    model_input = pd.DataFrame([row]).reindex(
        columns=feature_columns,
        fill_value=0
    )

    # Predict probabilities
    probabilities = model.predict_proba(model_input)[0]

    # Get top predicted crops
    best_indices = np.argsort(probabilities)[::-1][:top_n]

    predictions = [
        {
            "crop": str(model.classes_[index]),

            "probability": float(probabilities[index]),

            "probability_percent": round(
                float(probabilities[index] * 100),
                2
            )
        }

        for index in best_indices
    ]

    # Training information
    training_years = [
        int(year)
        for year in artifact["training_years"]
    ]

    # Return prediction results directly
    return {

        "input_year": payload.crop_year,

        "top_predictions": predictions,

        "training_years": training_years,

        "weather_note": WEATHER_NOTE

    }


# ==========================================
# Serve Frontend
# ==========================================

STATIC_DIR = PROJECT_DIR / "static"

if STATIC_DIR.is_dir():

    app.mount(
        "/",
        StaticFiles(
            directory=STATIC_DIR,
            html=True
        ),
        name="web"
    )
