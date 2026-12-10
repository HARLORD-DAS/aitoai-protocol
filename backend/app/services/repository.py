from typing import Any

from app.core.config import get_supabase_config
from app.services.supabase_client import get_client

_PROTOCOLS: list[dict[str, Any]] = []
_LOGS: list[dict[str, Any]] = []
_PREDICTIONS: list[dict[str, Any]] = []
_ML_RUNS: list[dict[str, Any]] = []
_LAST_PERSISTENCE_WARNING: str | None = None


def _default_user_id() -> str | None:
    return get_supabase_config().get("default_user_id")


def _try_supabase_insert(table: str, row: dict[str, Any]) -> bool:
    global _LAST_PERSISTENCE_WARNING
    client = get_client()
    if client is None:
        return False
    payload = {k: v for k, v in row.items() if v is not None}
    user_id = _default_user_id()
    if user_id and "user_id" not in payload:
        payload["user_id"] = user_id
    try:
        client.table(table).insert(payload).execute()
        _LAST_PERSISTENCE_WARNING = None
        return True
    except Exception as exc:
        _LAST_PERSISTENCE_WARNING = f"Supabase insert to '{table}' failed: {exc}"
        return False


def save_agent_record(agent: dict[str, Any]) -> None:
    _try_supabase_insert(
        "agents",
        {
            "id": agent["id"],
            "name": agent["name"],
            "language": agent["language"],
            "framework": agent.get("framework"),
            "role": agent.get("role", "general"),
            "capabilities": agent.get("capabilities", []),
            "supported_formats": agent.get("supported_formats", ["application/json"]),
            "auth_scheme": agent.get("auth_scheme", "none"),
            "input_schema": agent.get("input_schema", {}),
            "output_schema": agent.get("output_schema", {}),
            "endpoint_url": agent.get("endpoint_url"),
            "created_at": agent.get("created_at"),
        },
    )


def save_protocol_record(record: dict[str, Any]) -> None:
    _PROTOCOLS.insert(0, record)
    protocol = record.get("protocol", {})
    _try_supabase_insert(
        "protocols",
        {
            "id": record["id"],
            "protocol_id": record["protocol_id"],
            "name": record["name"],
            "sender_agent_id": protocol.get("sender_agent", {}).get("id"),
            "receiver_agent_id": protocol.get("receiver_agent", {}).get("id"),
            "version": record["version"],
            "communication_method": protocol.get("communication_method", "http_json"),
            "generation_mode": record.get("generation_mode", "rule_based"),
            "explanation": record.get("explanation"),
            "missing_information": record.get("missing_information", []),
            "definition": protocol,
            "validation_status": record.get("validation_status", "not_validated"),
            "created_at": record.get("created_at"),
        },
    )


def list_protocols() -> list[dict[str, Any]]:
    return list(_PROTOCOLS)


def save_simulation_log(record: dict[str, Any], sender_id: str | None = None, receiver_id: str | None = None) -> None:
    _LOGS.insert(0, record)
    _try_supabase_insert(
        "simulation_logs",
        {
            "id": record["id"],
            "sender_agent_id": sender_id,
            "receiver_agent_id": receiver_id,
            "status": record["status"],
            "request_payload": record.get("request_payload"),
            "response_payload": record.get("response_payload"),
            "steps": record.get("steps", []),
            "created_at": record.get("created_at"),
        },
    )


def list_logs() -> list[dict[str, Any]]:
    return list(_LOGS)


def save_compatibility_prediction(record: dict[str, Any]) -> None:
    _PREDICTIONS.insert(0, record)
    _try_supabase_insert(
        "compatibility_predictions",
        {
            "id": record["id"],
            "sender_agent_id": record.get("sender_agent_id"),
            "receiver_agent_id": record.get("receiver_agent_id"),
            "deterministic_compatible": record.get("deterministic_compatible", False),
            "ml_model_trained": record.get("ml_model_trained", False),
            "predicted_category": record.get("predicted_category"),
            "compatibility_probability": record.get("compatibility_probability"),
            "risk_classification": record.get("risk_classification", "unknown"),
            "prediction_source": record.get("prediction_source", "deterministic_fallback"),
            "feature_summary": record.get("feature_summary", {}),
            "result": record.get("result", {}),
            "created_at": record.get("created_at"),
        },
    )


def list_predictions() -> list[dict[str, Any]]:
    return list(_PREDICTIONS)


def save_ml_training_run(report: dict[str, Any]) -> None:
    _ML_RUNS.insert(0, report)
    metrics = report.get("metrics") or {}
    _try_supabase_insert(
        "ml_training_metadata",
        {
            "model_version": report.get("model_version", "1.0.0"),
            "dataset_source": report.get("dataset_source", "synthetic_benchmark_v1"),
            "is_synthetic": bool(report.get("is_synthetic", True)),
            "sample_count": int(report.get("sample_count", 0)),
            "train_count": int(report.get("train_count", 0)),
            "test_count": int(report.get("test_count", 0)),
            "accuracy": float(metrics.get("accuracy", 0.0)),
            "precision_score": float(metrics.get("precision_weighted", 0.0)),
            "recall_score": float(metrics.get("recall_weighted", 0.0)),
            "f1_score": float(metrics.get("f1_weighted", 0.0)),
            "confusion_matrix": metrics.get("confusion_matrix", []),
            "feature_names": report.get("feature_names", []),
            "training_config": {
                "epochs_requested": report.get("epochs_requested"),
                "epochs_completed": report.get("epochs_completed"),
            },
            "status": report.get("status", "trained"),
        },
    )


def get_last_persistence_warning() -> str | None:
    return _LAST_PERSISTENCE_WARNING
