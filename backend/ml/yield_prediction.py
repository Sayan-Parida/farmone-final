import joblib
import os
import pandas as pd

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "models", "yield_rf.pkl")
MEANS_PATH = os.path.join(BASE_DIR, "models", "yield_means.pkl")

# Global cache
_model = None
_means = None

# Public API names accepted for the ten Item classes in the deployed model.
# Do not use every alias retained in the historical training script: several
# of those aliases silently substitute a different crop (for example,
# ``mungbean`` → ``Soybeans``), which is misleading at presentation time.
SUPPORTED_CROP_NAMES = {
    "rice": "Rice, paddy",
    "paddy": "Rice, paddy",
    "rice, paddy": "Rice, paddy",
    "maize": "Maize",
    "corn": "Maize",
    "wheat": "Wheat",
    "potato": "Potatoes",
    "potatoes": "Potatoes",
    "soybean": "Soybeans",
    "soybeans": "Soybeans",
    "sorghum": "Sorghum",
    "cassava": "Cassava",
    "yam": "Yams",
    "yams": "Yams",
    "sweet potato": "Sweet potatoes",
    "sweet potatoes": "Sweet potatoes",
    "plantain": "Plantains and others",
    "plantains": "Plantains and others",
    "plantains and others": "Plantains and others",
}


def load_resources():
    """Load model and inference config if not already loaded."""
    global _model, _means
    if _model is None:
        if os.path.exists(MODEL_PATH):
            try:
                _model = joblib.load(MODEL_PATH)
                print(f"Yield Model loaded from {MODEL_PATH}")
            except Exception as e:
                _model = None
                print(f"Failed to load yield model at {MODEL_PATH}: {e}")
        else:
            print(f"Yield Model not found at {MODEL_PATH}")

    if _means is None:
        if os.path.exists(MEANS_PATH):
            try:
                _means = joblib.load(MEANS_PATH)
                print(f"Yield Means loaded from {MEANS_PATH}")
            except Exception as e:
                _means = None
                print(f"Failed to load yield means at {MEANS_PATH}: {e}")
        else:
            print(f"Yield Means not found at {MEANS_PATH}")


def _resolve_item_enc(crop_name: str, means: dict) -> int | None:
    """Map a supported crop name to its dataset Item encoding."""
    if not crop_name:
        return None

    item_classes = means.get("_item_classes", [])

    normalised = SUPPORTED_CROP_NAMES.get(crop_name.lower().strip())

    if normalised and normalised in item_classes:
        return item_classes.index(normalised)

    # Try case-insensitive match against dataset labels directly
    for i, cls in enumerate(item_classes):
        if cls.lower() == crop_name.lower().strip():
            return i

    return None


def _resolve_area_enc(country: str, means: dict) -> int:
    """Map a country name to its encoded integer (defaults to India)."""
    if not country:
        return means.get("Area_enc", 0)

    area_classes = means.get("_area_classes", [])
    for i, cls in enumerate(area_classes):
        if cls.lower() == country.lower().strip():
            return i

    return means.get("Area_enc", 0)


def predict_yield(features: dict):
    """
    Predict crop yield.

    Args:
        features (dict): May contain:
            - temp_min, temp_max          (°C)   from live weather
            - rain_7d                     (mm)   displayed weather context; not a model feature
            - humidity                    (%)    unused by model but kept for API compat
            - soil_ph                            unused by model (no soil in training data)
            - organic_carbon_pct                 unused by model
            - crop_name    (str, optional) e.g. "rice", "maize"
            - country      (str, optional) e.g. "India"
            - year         (int, optional) defaults to 2024

    Returns:
        dict: { expected_yield_ton_per_hectare, confidence, note }
    """
    try:
        load_resources()
    except Exception as e:
        return {"error": f"Failed loading yield resources: {e}"}

    if _model is None or _means is None:
        return {"error": "Model or config not loaded"}

    # ── 1. Derive Temperature (°C) ─────────────────────────────────────────
    temp_min = features.get("temp_min")
    temp_max = features.get("temp_max")

    if temp_min is not None and temp_max is not None:
        temperature = (temp_min + temp_max) / 2.0
    elif temp_max is not None:
        temperature = temp_max
    elif temp_min is not None:
        temperature = temp_min
    else:
        temperature = _means["Temperature"]

    # ── 2. Annual rainfall (mm/year) ───────────────────────────────────────
    # The model was trained on annual rainfall. A short live observation is
    # not an annual measurement, so use the training-data annual mean rather
    # than extrapolating a 7-day value across a year.
    rain_7d = features.get("rain_7d")
    rainfall = _means["_rainfall_annual_mean"]

    # ── 3. Pesticides (default: dataset median) ────────────────────────────
    pesticides = _means["pesticides_tonnes"]

    # ── 4. Year ────────────────────────────────────────────────────────────
    year = int(features.get("year", _means["Year"]))

    # ── 5. Crop (Item) encoding ────────────────────────────────────────────
    crop_name = features.get("crop_name", "")
    item_enc  = _resolve_item_enc(crop_name, _means)
    if item_enc is None:
        return {
            "error": "Unsupported crop for yield prediction",
            "code": "UNSUPPORTED_CROP",
        }

    # ── 6. Country (Area) encoding ─────────────────────────────────────────
    country  = features.get("country", "")
    area_enc = _resolve_area_enc(country, _means)

    # ── 7. Confidence logic ────────────────────────────────────────────────
    has_weather = (temp_min is not None or temp_max is not None) and rain_7d is not None
    has_crop    = bool(crop_name)

    if has_weather and has_crop:
        confidence = "Medium"
    elif has_weather or has_crop:
        confidence = "Medium"
    else:
        confidence = "Low"

    # ── 8. Predict ─────────────────────────────────────────────────────────
    try:
        feature_order = [
            "Temperature",
            "Rainfall",
            "pesticides_tonnes",
            "Year",
            "Area_enc",
            "Item_enc",
        ]

        input_dict = {
            "Temperature":       temperature,
            "Rainfall":          rainfall,
            "pesticides_tonnes": pesticides,
            "Year":              year,
            "Area_enc":          area_enc,
            "Item_enc":          item_enc,
        }

        input_df = pd.DataFrame([input_dict])[feature_order]
        raw_yield = float(_model.predict(input_df)[0])

        # Convert hg/ha → ton/ha
        yield_ton = round(raw_yield / 10000, 2)

        # Agronomic soft cap — very high-yielding crops (potatoes) can legitimately
        # exceed 25 ton/ha but general field crops rarely exceed 15.
        yield_ton = min(yield_ton, 25.0)
        yield_ton = max(yield_ton, 0.1)

        crop_display = crop_name if crop_name else "selected crop"
        note = (
            f"Estimated for {crop_display} using temperature, crop type, and country-level training data. "
            f"Annual rainfall is the training-data mean ({rainfall:.0f} mm/year), not extrapolated from displayed weather."
        )

        return {
            "expected_yield_ton_per_hectare": yield_ton,
            "confidence": confidence,
            "note": note,
        }

    except Exception as e:
        print(f"Yield Prediction error: {e}")
        return {"error": str(e)}
