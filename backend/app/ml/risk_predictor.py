"""
OULAD At-Risk Prediction Service (Phase 5).

Loads the saved Joblib Scikit-learn pipeline trained on OULAD Day-60 features,
validates inputs, generates risk probabilities via predict_proba(),
and maps them to illustrative risk categories.
"""

import json
import math
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_MODEL_PATH = ROOT_DIR / "ml" / "artifacts" / "oulad_risk_model.joblib"
DEFAULT_EVAL_PATH = ROOT_DIR / "ml" / "results" / "oulad_evaluation.json"
DEFAULT_EXAMPLES_PATH = ROOT_DIR / "ml" / "results" / "oulad_demo_examples.json"
DEFAULT_BKT_EVAL_PATH = ROOT_DIR / "ml" / "results" / "bkt_assistments_evaluation.json"

FEATURE_COLUMNS = [
    "total_vle_clicks_60d",
    "active_vle_days_60d",
    "avg_daily_clicks_60d",
    "days_since_last_activity_60d",
    "assessments_submitted_60d",
    "avg_assessment_score_60d",
    "assessments_missed_due_60d",
]

# Illustrative prototype risk thresholds (not validated institutional cutoffs)
LOW_RISK_THRESHOLD = 0.40
HIGH_RISK_THRESHOLD = 0.70


class ModelArtifactNotFoundError(FileNotFoundError):
    """Raised when the trained OULAD Joblib model artifact is unavailable."""


def categorize_risk(probability: float) -> str:
    """Map predicted risk probability to Low, Moderate, or High Risk."""
    if probability < LOW_RISK_THRESHOLD:
        return "Low Risk"
    if probability < HIGH_RISK_THRESHOLD:
        return "Moderate Risk"
    return "High Risk"


def validate_oulad_features(raw_features: dict[str, Any]) -> pd.DataFrame:
    """
    Validate and coerce the 7 OULAD Day-60 input features into a 1-row DataFrame.
    Missing assessment scores or missing last-activity days are preserved as NaN
    so the trained pipeline's median imputer handles them properly.
    """
    row: dict[str, float] = {}
    non_negative_cols = {
        "total_vle_clicks_60d",
        "active_vle_days_60d",
        "avg_daily_clicks_60d",
        "assessments_submitted_60d",
        "assessments_missed_due_60d",
    }

    for col in FEATURE_COLUMNS:
        if col not in raw_features:
            raise ValueError(f"Missing required OULAD feature: '{col}'")

        val = raw_features[col]
        if val is None or (isinstance(val, float) and math.isnan(val)):
            if col in ("avg_assessment_score_60d", "days_since_last_activity_60d"):
                row[col] = float("nan")
                continue
            raise ValueError(f"Feature '{col}' cannot be null.")

        try:
            num = float(val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Feature '{col}' must be numeric.") from exc

        if col in non_negative_cols and num < 0:
            raise ValueError(f"Feature '{col}' must be non-negative.")

        if col == "days_since_last_activity_60d" and not (0 <= num <= 60):
            raise ValueError("days_since_last_activity_60d must be between 0 and 60.")

        if col == "avg_assessment_score_60d" and not (0 <= num <= 100):
            raise ValueError("avg_assessment_score_60d must be between 0 and 100.")

        row[col] = num

    return pd.DataFrame([row], columns=FEATURE_COLUMNS)


_MODEL_CACHE: dict[str, Any] = {}


def load_oulad_model(model_path: Path | None = None) -> dict[str, Any]:
    """Load the saved Joblib model bundle from disk, caching by resolved path."""
    path = model_path or DEFAULT_MODEL_PATH
    if not path.exists():
        raise ModelArtifactNotFoundError(
            f"Trained OULAD model artifact not found at {path}. "
            "Run ml/scripts/train_oulad.py first."
        )

    cache_key = str(path.resolve())
    if cache_key not in _MODEL_CACHE:
        _MODEL_CACHE[cache_key] = joblib.load(path)
    return _MODEL_CACHE[cache_key]


def clear_model_cache() -> None:
    """Clear the cached model (useful in tests)."""
    _MODEL_CACHE.clear()


def predict_oulad_risk(
    raw_features: dict[str, Any],
    model_path: Path | None = None,
) -> dict[str, Any]:
    """
    Validate features, run predict_proba() on the saved OULAD model,
    and return probability, category, and prototype disclaimer.
    """
    bundle = load_oulad_model(model_path)
    pipeline = bundle["pipeline"]
    df = validate_oulad_features(raw_features)

    prob = float(pipeline.predict_proba(df)[0][1])
    prob = max(0.0, min(1.0, prob))
    category = categorize_risk(prob)

    return {
        "model_name": bundle.get("model_name", "OULAD Risk Model"),
        "risk_probability": round(prob, 4),
        "risk_category": category,
        "disclaimer": (
            "Prototype academic risk estimate trained on OULAD Day-60 records. "
            "Not an institutional guarantee or validated for live platform student features."
        ),
    }


def load_evaluation_summary(eval_path: Path | None = None) -> dict[str, Any] | None:
    """Load saved OULAD evaluation JSON if available."""
    path = eval_path or DEFAULT_EVAL_PATH
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_demo_examples(examples_path: Path | None = None) -> list[dict[str, Any]]:
    """Load saved anonymised held-out OULAD examples if available."""
    path = examples_path or DEFAULT_EXAMPLES_PATH
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_bkt_evaluation_summary(bkt_eval_path: Path | None = None) -> dict[str, Any] | None:
    """Load saved offline BKT ASSISTments evaluation JSON if available."""
    path = bkt_eval_path or DEFAULT_BKT_EVAL_PATH
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

