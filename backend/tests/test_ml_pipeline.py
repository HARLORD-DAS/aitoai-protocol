from app.ml.compatibility_model import check_ml_dependencies
from app.ml.dataset import LABEL_NAMES, generate_synthetic_dataset
from app.ml.feature_extractor import FEATURE_NAMES, extract_features
from app.ml.model_training import train_compatibility_model
from app.ml.prediction_service import get_ml_status, predict_compatibility


def test_ml_dependencies_and_feature_extractor():
    deps = check_ml_dependencies()
    assert deps["tensorflow_available"] is True
    assert deps["sklearn_available"] is True

    sender = {
        "language": "Python",
        "role": "producer",
        "capabilities": ["data_analysis", "statistical_summary"],
        "supported_formats": ["application/json"],
        "output_schema": {
            "type": "object",
            "properties": {"summary": {"type": "object"}, "count": {"type": "integer"}},
        },
    }
    receiver = {
        "language": "JavaScript",
        "role": "consumer",
        "capabilities": ["report_generation", "statistical_summary"],
        "supported_formats": ["application/json"],
        "auth_scheme": "bearer",
        "endpoint_url": "https://example.com/hook",
        "input_schema": {
            "type": "object",
            "properties": {"summary": {"type": "object"}, "count": {"type": "number"}},
        },
    }
    vec, fmap = extract_features(sender, receiver, "Summarize metrics with acknowledgement.", "http_json")
    assert len(vec) == len(FEATURE_NAMES)
    assert fmap["cross_language"] == 1.0
    assert fmap["widening_type_count"] == 1.0
    assert fmap["missing_receiver_field_count"] == 0.0
    assert fmap["expects_acknowledgement"] == 1.0


def test_missing_model_fallback_does_not_fake_ml(tmp_path):
    status = get_ml_status(model_dir=tmp_path)
    assert status["model_trained"] is False
    assert status["model_status"] == "ML model not trained"

    sender = {"language": "Python", "output_schema": {"properties": {"a": {"type": "string"}}}}
    receiver = {"language": "JavaScript", "input_schema": {"properties": {"a": {"type": "integer"}}}}
    pred = predict_compatibility(sender, receiver, model_dir=tmp_path)
    assert pred["model_trained"] is False
    assert pred["prediction_source"] == "deterministic_fallback"
    assert pred["predicted_category"] is None
    assert pred["compatibility_probability"] is None
    assert pred["hard_validation_passed"] is False


def test_training_pipeline_loading_prediction_and_hard_rule_guard(tmp_path):
    records, meta = generate_synthetic_dataset(num_samples=150, random_state=42)
    assert meta["is_synthetic"] is True
    assert len(records) == 150

    report = train_compatibility_model(
        num_samples=180,
        epochs=6,
        test_size=0.2,
        random_state=42,
        model_dir=tmp_path,
    )
    assert report["status"] == "trained"
    assert report["is_synthetic"] is True
    assert report["train_count"] + report["test_count"] == 180
    assert 0.0 <= report["metrics"]["accuracy"] <= 1.0
    assert len(report["metrics"]["confusion_matrix"]) == len(LABEL_NAMES)

    status = get_ml_status(model_dir=tmp_path)
    assert status["model_trained"] is True
    assert status["model_status"] == "trained"

    compatible_sender = {
        "language": "Python",
        "role": "producer",
        "capabilities": ["data_analysis"],
        "supported_formats": ["application/json"],
        "output_schema": {"properties": {"summary": {"type": "object"}}},
    }
    compatible_receiver = {
        "language": "JavaScript",
        "role": "consumer",
        "capabilities": ["report_generation"],
        "supported_formats": ["application/json"],
        "input_schema": {"properties": {"summary": {"type": "object"}}},
    }
    pred_ok = predict_compatibility(
        compatible_sender,
        compatible_receiver,
        "Send summary over http_json",
        "http_json",
        model_dir=tmp_path,
    )
    assert pred_ok["model_trained"] is True
    assert pred_ok["prediction_source"] == "tensorflow_keras"
    assert pred_ok["predicted_category"] in LABEL_NAMES
    assert 0.0 <= pred_ok["compatibility_probability"] <= 1.0

    # Hard validation failure must never be overridden by ML prediction
    bad_receiver = {
        "language": "JavaScript",
        "role": "consumer",
        "supported_formats": ["application/json"],
        "input_schema": {"properties": {"missing_required_field": {"type": "string"}}},
    }
    pred_bad = predict_compatibility(
        compatible_sender,
        bad_receiver,
        "Send summary",
        "http_json",
        model_dir=tmp_path,
    )
    assert pred_bad["hard_validation_passed"] is False
    assert pred_bad["effective_compatible"] is False
    assert pred_bad["risk_classification"] == "high"
