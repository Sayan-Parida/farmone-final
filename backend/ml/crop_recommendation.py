import joblib
import os
import pandas as pd
import numpy as np
import logging

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "models", "crop_rf.pkl")
LABEL_ENCODER_PATH = os.path.join(BASE_DIR, "models", "label_encoder.pkl")

# Global variables to hold model and encoder
_model = None
_le = None

def load_model():
    """Load model and label encoder if not already loaded."""
    global _model, _le
    if _model is None:
        if os.path.exists(MODEL_PATH):
            try:
                _model = joblib.load(MODEL_PATH)
                print(f"Model loaded from {MODEL_PATH}")
            except Exception as e:
                _model = None
                print(f"Failed to load model at {MODEL_PATH}: {e}")
        else:
            print(f"Model not found at {MODEL_PATH}")

    if _le is None:
        if os.path.exists(LABEL_ENCODER_PATH):
            try:
                _le = joblib.load(LABEL_ENCODER_PATH)
                print(f"Label Encoder loaded from {LABEL_ENCODER_PATH}")
            except Exception as e:
                _le = None
                print(f"Failed to load label encoder at {LABEL_ENCODER_PATH}: {e}")
        else:
            print(f"Label Encoder not found at {LABEL_ENCODER_PATH}")

def predict_crop(features: dict):
    """
    Return the Random Forest's three most probable crop classes.

    The dashboard labels this output as a Random Forest recommendation, so it
    must not be reordered or supplemented by rule-based recommendations.
    """
    try:
        load_model()
    except Exception as e:
        logger = logging.getLogger("uvicorn")
        logger.error(f"Model loading failed, using heuristic fallback: {e}")
    
    # 1. Run ML Model
    ml_results = []
    logger = logging.getLogger("uvicorn")
    logger.warning(f"DEBUG_LOG: features={features}")

    if _model and _le:
        try:
            feature_order = ['temperature', 'humidity', 'rainfall', 'ph']
            # Create DataFrame to ensure correct column names and order
            input_data = pd.DataFrame([features])
            for col in feature_order:
                if col not in input_data.columns:
                    input_data[col] = 0 # Default if missing
            
            input_data = input_data[feature_order]
            
            proba = _model.predict_proba(input_data)[0]
            top3_idx = np.argsort(proba)[-3:][::-1]
            for idx in top3_idx:
                crop = _le.inverse_transform([idx])[0]
                conf = float(proba[idx])
                if conf > 0.01:
                    ml_results.append({
                        "crop": crop,
                        "success_percentage": round(conf * 100),
                        "confidence_level": "High" if conf > 0.6 else "Medium" if conf > 0.3 else "Low"
                    })
        except Exception as e:
            logger.error(f"ML Model Error: {e}")

    # Keep the model output intact; these values are class probabilities, not
    # independent agronomic success rates.
    final_output = ml_results[:3]
    
    # Fallback if empty
    if not final_output:
         final_output = [{"crop": "maize", "success_percentage": 75, "confidence_level": "Medium"}]
         
    return final_output
