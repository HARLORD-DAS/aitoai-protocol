from datetime import datetime, timezone
import re
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth import require_authenticated_user
from app.services.transaction_intelligence import (
    fetch_active_rules,
    fetch_rule_versions,
    fetch_user_profile,
    fetch_validation_history,
    fetch_validation_report_by_id,
    get_all_transactions,
    get_amount_ranges,
    get_reports_summary,
    get_transactions_by_range,
    run_four_agent_validation,
)
from app.engines.compatibility_engine import compare_agents
from app.engines.protocol_generator import generate_protocol
from app.engines.protocol_validator import validate_protocol
from app.ml.model_training import train_compatibility_model
from app.ml.prediction_service import get_ml_status, predict_compatibility
from app.schemas.models import (
    AgentCreate,
    AIGenerateRequest,
    CompatibilityRequest,
    GenerateRequest,
    MLPredictRequest,
    MLTrainRequest,
    SimulateRequest,
    ValidateRequest,
)
from app.services.agent_registry import create_agent, get_agent, list_agents
from app.services.hybrid_engine import run_hybrid_protocol_workflow
from app.services.llm_service import list_providers, llm_status
from app.services.repository import (
    get_last_persistence_warning,
    list_logs,
    list_predictions,
    list_protocols,
    save_compatibility_prediction,
    save_ml_training_run,
    save_protocol_record,
    save_simulation_log,
)
from app.services.simulator import run_simulation
from app.services.supabase_client import get_supabase_status

router = APIRouter()


@router.get("/health")
async def health(test_connections: bool = Query(default=False)):
    return {
        "status": "ok",
        "service": "National Indian Bank API",
        "version": "2.0.0",
        "llm": await llm_status(test_connection=test_connections),
        "ml": get_ml_status(),
        "persistence": {
            **get_supabase_status(test_connection=test_connections),
            "warning": get_last_persistence_warning(),
        },
    }


@router.get("/agents")
def agents():
    return list_agents()


@router.post("/agents")
def add_agent(body: AgentCreate):
    return create_agent(body)


@router.post("/generate")
def generate(body: GenerateRequest):
    try:
        s = get_agent(body.sender_agent_id)
        r = get_agent(body.receiver_agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if s["id"] == r["id"]:
        raise HTTPException(status_code=422, detail="Sender and receiver must differ.")

    p = generate_protocol(s, r, body.requirements, body.communication_method)
    v = validate_protocol(p)
    save_protocol_record(
        {
            "id": str(uuid4()),
            "protocol_id": p["protocol_id"],
            "name": p["name"],
            "sender_name": s["name"],
            "receiver_name": r["name"],
            "version": p["version"],
            "generation_mode": "rule_based",
            "validation_status": "valid" if v["valid"] else "invalid",
            "created_at": p["created_at"],
            "protocol": p,
        }
    )
    return p


@router.post("/ai/generate")
async def ai_generate(body: AIGenerateRequest):
    registered = list_agents()
    if len(registered) < 2:
        raise HTTPException(
            status_code=422,
            detail="At least two registered agents are required to generate a protocol.",
        )

    try:
        result = await run_hybrid_protocol_workflow(
            task_description=body.task_description,
            agents=registered,
            sender_id=body.sender_agent_id,
            receiver_id=body.receiver_agent_id,
            communication_method=body.communication_method,
            use_llm=body.use_llm,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    protocol = result["protocol"]
    validation = result["validation"]
    save_protocol_record(
        {
            "id": str(uuid4()),
            "protocol_id": protocol["protocol_id"],
            "name": protocol["name"],
            "sender_name": result["selected_sender"]["name"],
            "receiver_name": result["selected_receiver"]["name"],
            "version": protocol["version"],
            "generation_mode": result["llm_metadata"]["provider"],
            "explanation": result["explanation"],
            "missing_information": result["missing_information"],
            "validation_status": "valid" if validation["valid"] else "invalid",
            "created_at": protocol["created_at"],
            "protocol": protocol,
        }
    )
    return result


@router.get("/ai/status")
async def ai_status(test_connection: bool = Query(default=False)):
    return await llm_status(test_connection=test_connection)


@router.get("/ai/providers")
def ai_providers():
    return {"providers": list_providers()}


@router.post("/validate")
def validate(body: ValidateRequest):
    return validate_protocol(body.protocol)


@router.post("/compatibility")
def compatibility(body: CompatibilityRequest):
    try:
        s = get_agent(body.sender_agent_id)
        r = get_agent(body.receiver_agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return compare_agents(s, r)


@router.post("/ml/predict-compatibility")
def ml_predict_compatibility(body: MLPredictRequest):
    try:
        s = get_agent(body.sender_agent_id)
        r = get_agent(body.receiver_agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if s["id"] == r["id"]:
        raise HTTPException(status_code=422, detail="Sender and receiver must differ.")

    prediction = predict_compatibility(
        sender=s,
        receiver=r,
        requirements=body.requirements,
        communication_method=body.communication_method,
    )
    save_compatibility_prediction(
        {
            "id": str(uuid4()),
            "sender_agent_id": s["id"],
            "receiver_agent_id": r["id"],
            "sender_name": s["name"],
            "receiver_name": r["name"],
            "deterministic_compatible": prediction["deterministic_check"]["compatible"],
            "ml_model_trained": prediction["model_trained"],
            "predicted_category": prediction["predicted_category"],
            "compatibility_probability": prediction["compatibility_probability"],
            "risk_classification": prediction["risk_classification"],
            "prediction_source": prediction["prediction_source"],
            "feature_summary": prediction["features"],
            "result": prediction,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return prediction


@router.get("/ml/status")
def ml_status():
    return get_ml_status()


@router.post("/ml/train")
def ml_train(body: MLTrainRequest):
    try:
        report = train_compatibility_model(
            num_samples=body.num_samples,
            epochs=body.epochs,
            test_size=body.test_size,
            random_state=body.random_state,
            custom_dataset=body.dataset,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Training failed: {exc}") from exc

    save_ml_training_run(report)
    return report


@router.get("/predictions")
def predictions():
    return list_predictions()


@router.post("/simulate")
async def simulate(body: SimulateRequest):
    try:
        result = await run_simulation(
            body.sender_agent_id,
            body.receiver_agent_id,
            protocol=body.protocol,
        )
        s = get_agent(body.sender_agent_id)
        r = get_agent(body.receiver_agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    created_at = datetime.now(timezone.utc).isoformat()
    save_simulation_log(
        {
            "id": result["simulation_id"],
            "event": "Agent message exchange",
            "sender_name": s["name"],
            "receiver_name": r["name"],
            "status": result["status"],
            "request_payload": result.get("message"),
            "response_payload": result.get("response"),
            "created_at": created_at,
            "steps": result["steps"],
        },
        sender_id=s["id"],
        receiver_id=r["id"],
    )

    if result.get("protocol") and not body.protocol:
        p = result["protocol"]
        save_protocol_record(
            {
                "id": str(uuid4()),
                "protocol_id": p["protocol_id"],
                "name": p["name"],
                "sender_name": s["name"],
                "receiver_name": r["name"],
                "version": p["version"],
                "generation_mode": "simulation_auto",
                "validation_status": "valid" if result["status"] == "success" else "invalid",
                "created_at": p["created_at"],
                "protocol": p,
            }
        )
    return result


@router.get("/protocols")
def protocols():
    return list_protocols()


@router.get("/logs")
def logs():
    return list_logs()


_TX_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
_RANGE_ID_PATTERN = re.compile(r"^\d{1,2}-\d{1,2}$")


@router.get("/auth/profile")
async def authenticated_user_profile(user: dict = Depends(require_authenticated_user)):
    return await fetch_user_profile(
        user_id=user.get("id", ""),
        email=user.get("email", ""),
        user_metadata=user.get("user_metadata"),
        user_jwt=user.get("access_token"),
    )


@router.get("/transactions")
async def all_demo_transactions(user: dict = Depends(require_authenticated_user)):
    return await get_all_transactions(user_jwt=user.get("access_token"))


@router.get("/transactions/ranges")
async def transaction_ranges(user: dict = Depends(require_authenticated_user)):
    return await get_amount_ranges(user_jwt=user.get("access_token"))


@router.get("/transactions/ranges/{range_id}")
async def transactions_in_range(range_id: str, user: dict = Depends(require_authenticated_user)):
    if not _RANGE_ID_PATTERN.match(range_id):
        raise HTTPException(status_code=400, detail="Invalid amount range identifier.")
    try:
        return await get_transactions_by_range(range_id, user_jwt=user.get("access_token"))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/transactions/{transaction_id}/validate")
async def validate_demo_transaction(transaction_id: str, user: dict = Depends(require_authenticated_user)):
    if not _TX_ID_PATTERN.match(transaction_id):
        raise HTTPException(status_code=400, detail="Invalid transaction identifier.")
    try:
        return await run_four_agent_validation(
            transaction_id=transaction_id,
            user_id=user.get("id", "authenticated-demo-user"),
            user_jwt=user.get("access_token"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/transactions/history")
async def transaction_validation_history(
    limit: int = Query(default=50, ge=1, le=200),
    user: dict = Depends(require_authenticated_user),
):
    try:
        return await fetch_validation_history(
            user_id=user.get("id", "authenticated-demo-user"),
            user_jwt=user.get("access_token"),
            limit=limit,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/transactions/validations/{report_id}")
async def get_transaction_validation_report(report_id: str, user: dict = Depends(require_authenticated_user)):
    try:
        UUID(report_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid validation report identifier.") from exc
    try:
        report = await fetch_validation_report_by_id(
            report_id=report_id,
            user_id=user.get("id", "authenticated-demo-user"),
            user_jwt=user.get("access_token"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not report:
        raise HTTPException(status_code=404, detail="Validation report not found.")
    return report


@router.get("/transactions/reports-summary")
async def transaction_reports_summary(user: dict = Depends(require_authenticated_user)):
    try:
        return await get_reports_summary(
            user_id=user.get("id", "authenticated-demo-user"),
            user_jwt=user.get("access_token"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/transactions/rules")
async def banking_rules(user: dict = Depends(require_authenticated_user)):
    rules, source = await fetch_active_rules(user_jwt=user.get("access_token"))
    versions, _ = await fetch_rule_versions(user_jwt=user.get("access_token"))
    return {"rules": rules, "versions": versions, "source": source}
