from pathlib import Path
from typing import Any
import numpy as np

from app.core.config import get_ml_model_dir
from app.engines.compatibility_engine import compare_agents
from app.ml.compatibility_model import (
    artifacts_exist,
    check_ml_dependencies,
    load_model_artifacts,
    load_model_metadata,
)
from app.ml.dataset import LABEL_NAMES
from app.ml.feature_extractor import FEATURE_NAMES, explain_features, extract_features


def get_ml_status(model_dir: Path | None = None) -> dict[str, Any]:
    """Return honest runtime status for TensorFlow, scikit-learn, and trained model artifacts."""
    target_dir = model_dir or get_ml_model_dir()
    deps = check_ml_dependencies()
    has_artifacts = artifacts_exist(target_dir)
    metadata = load_model_metadata(target_dir) if has_artifacts else None

    model_trained = bool(deps["tensorflow_available"] and has_artifacts and metadata is not None)
    return {
        "tensorflow_available": deps["tensorflow_available"],
        "tensorflow_version": deps["tensorflow_version"],
        "tensorflow_error": deps["tensorflow_error"],
        "sklearn_available": deps["sklearn_available"],
        "sklearn_version": deps["sklearn_version"],
        "model_trained": model_trained,
        "model_status": "trained" if model_trained else "ML model not trained",
        "model_dir": str(target_dir),
        "feature_count": len(FEATURE_NAMES),
        "feature_names": FEATURE_NAMES,
        "is_synthetic_data": bool(metadata.get("is_synthetic")) if metadata else None,
        "dataset_source": metadata.get("dataset_source") if metadata else None,
        "trained_at": metadata.get("trained_at") if metadata else None,
        "metrics": metadata.get("metrics") if metadata else None,
        "disclaimer": (
            metadata.get("disclaimer")
            if metadata
            else "No trained TensorFlow model is present. Deterministic compatibility rules are active as fallback."
        ),
    }


def _collect_mismatch_indicators(
    deterministic_check: dict[str, Any],
    feature_map: dict[str, float],
) -> list[str]:
    indicators: list[str] = []
    if not deterministic_check.get("compatible"):
        indicators.extend(deterministic_check.get("suggestions") or ["Schema field mismatch detected."])
    if feature_map.get("shared_format_json", 1.0) == 0.0:
        indicators.append("Sender and receiver do not share application/json format support.")
    if feature_map.get("auth_required", 0.0) == 1.0 and feature_map.get("auth_scheme_configured", 1.0) == 0.0:
        indicators.append("Receiver declares an endpoint requiring authentication without a configured auth scheme.")
    if feature_map.get("cross_language", 0.0) == 1.0:
        indicators.append("Cross-language boundary requires strict JSON Schema serialization.")
    if feature_map.get("widening_type_count", 0.0) > 0:
        indicators.append("Integer-to-number type widening detected on shared fields.")
    return indicators


def _risk_from_category(category: str, deterministic_ok: bool) -> str:
    if not deterministic_ok or category == "incompatible":
        return "high"
    if category == "conditional_risk":
        return "medium"
    return "low"


def predict_compatibility(
    sender: dict[str, Any],
    receiver: dict[str, Any],
    requirements: str = "",
    communication_method: str = "http_json",
    model_dir: Path | None = None,
) -> dict[str, Any]:
    """Combine deterministic compatibility rules with TensorFlow ML prediction when trained."""
    target_dir = model_dir or get_ml_model_dir()
    deterministic_check = compare_agents(sender, receiver)
    vector, feature_map = extract_features(sender, receiver, requirements, communication_method)
    explanations = explain_features(feature_map)
    mismatch_indicators = _collect_mismatch_indicators(deterministic_check, feature_map)
    status = get_ml_status(target_dir)

    hard_ok = bool(deterministic_check["compatible"]) and feature_map.get("shared_format_json", 1.0) == 1.0

    if not status["model_trained"]:
        return {
            "model_trained": False,
            "model_status": "ML model not trained",
            "prediction_source": "deterministic_fallback",
            "predicted_category": None,
            "compatibility_probability": None,
            "class_probabilities": None,
            "risk_classification": "high" if not hard_ok else "low_deterministic_only",
            "hard_validation_passed": hard_ok,
            "effective_compatible": hard_ok,
            "mismatch_indicators": mismatch_indicators,
            "feature_explanations": explanations,
            "features": feature_map,
            "deterministic_check": deterministic_check,
            "is_synthetic_model": None,
            "notice": (
                "ML model not trained. Showing deterministic rule-based compatibility check as fallback; "
                "this is not a TensorFlow prediction."
            ),
        }

    model, mean, scale, metadata = load_model_artifacts(target_dir)
    safe_scale = np.where(scale == 0.0, 1.0, scale)
    scaled = ((vector - mean) / safe_scale).reshape(1, -1)
    probs = model.predict(scaled, verbose=0)[0]
    class_probs = {label: round(float(probs[idx]), 4) for idx, label in enumerate(LABEL_NAMES)}
    best_idx = int(np.argmax(probs))
    predicted_category = LABEL_NAMES[best_idx]
    compat_prob = round(float(class_probs.get("compatible", 0.0)), 4)

    # Hard validation failures must never be overridden by an ML prediction.
    effective_compatible = bool(hard_ok and predicted_category != "incompatible")
    risk = _risk_from_category(predicted_category, hard_ok)

    return {
        "model_trained": True,
        "model_status": "trained",
        "prediction_source": "tensorflow_keras",
        "predicted_category": predicted_category,
        "compatibility_probability": compat_prob,
        "class_probabilities": class_probs,
        "risk_classification": risk,
        "hard_validation_passed": hard_ok,
        "effective_compatible": effective_compatible,
        "mismatch_indicators": mismatch_indicators,
        "feature_explanations": explanations,
        "features": feature_map,
        "deterministic_check": deterministic_check,
        "is_synthetic_model": bool(metadata.get("is_synthetic", False)),
        "model_metrics": metadata.get("metrics"),
        "notice": (
            "TensorFlow prediction generated using a model trained on synthetic benchmark data; "
            "hard deterministic validation rules remain authoritative."
            if metadata.get("is_synthetic")
            else "TensorFlow prediction generated; hard deterministic validation rules remain authoritative."
        ),
    }
