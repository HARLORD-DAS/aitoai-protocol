from typing import Any

from app.engines.protocol_validator import validate_protocol
from app.ml.prediction_service import predict_compatibility
from app.services.llm_service import generate_protocol_with_ai


async def run_hybrid_protocol_workflow(
    *,
    task_description: str,
    agents: list[dict[str, Any]],
    sender_id: str | None = None,
    receiver_id: str | None = None,
    communication_method: str | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    """Execute the complete hybrid AI + Schema Validation + Deterministic + ML workflow."""
    ai_result = await generate_protocol_with_ai(
        task_description=task_description,
        agents=agents,
        sender_id=sender_id,
        receiver_id=receiver_id,
        communication_method=communication_method,
        use_llm=use_llm,
    )

    protocol = ai_result["protocol"]
    sender = ai_result["selected_sender"]
    receiver = ai_result["selected_receiver"]
    method = ai_result["communication_method"]

    validation = validate_protocol(protocol)
    ml_result = predict_compatibility(
        sender=sender,
        receiver=receiver,
        requirements=task_description,
        communication_method=method,
    )

    hard_valid = bool(validation["valid"] and ml_result["hard_validation_passed"])
    ready_for_simulation = bool(hard_valid and ml_result["effective_compatible"])

    return {
        "protocol": protocol,
        "selected_sender": {
            "id": sender["id"],
            "name": sender["name"],
            "language": sender["language"],
            "framework": sender.get("framework"),
        },
        "selected_receiver": {
            "id": receiver["id"],
            "name": receiver["name"],
            "language": receiver["language"],
            "framework": receiver.get("framework"),
        },
        "communication_method": method,
        "identified_capabilities": ai_result["identified_capabilities"],
        "identified_formats": ai_result["identified_formats"],
        "explanation": ai_result["explanation"],
        "missing_information": ai_result["missing_information"],
        "llm_metadata": ai_result["llm_metadata"],
        "validation": validation,
        "compatibility": ml_result["deterministic_check"],
        "ml_prediction": {
            "model_trained": ml_result["model_trained"],
            "model_status": ml_result["model_status"],
            "prediction_source": ml_result["prediction_source"],
            "predicted_category": ml_result["predicted_category"],
            "compatibility_probability": ml_result["compatibility_probability"],
            "class_probabilities": ml_result["class_probabilities"],
            "risk_classification": ml_result["risk_classification"],
            "mismatch_indicators": ml_result["mismatch_indicators"],
            "feature_explanations": ml_result["feature_explanations"],
            "notice": ml_result["notice"],
        },
        "hybrid_summary": {
            "schema_valid": validation["valid"],
            "hard_compatibility_passed": ml_result["hard_validation_passed"],
            "ready_for_simulation": ready_for_simulation,
            "rule_override_protection": (
                "Hard deterministic or schema validation failure blocks readiness regardless of ML output."
                if not hard_valid
                else "Hard validation and schema checks passed."
            ),
        },
    }
