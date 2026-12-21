from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any
from uuid import UUID, uuid4
from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Response, UploadFile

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
from app.spreadsheet.agents import run_spreadsheet_four_agent_analysis
from app.spreadsheet.exporter import build_analysis_report_html, build_corrected_spreadsheet
from app.spreadsheet.parser import SpreadsheetParseError, parse_spreadsheet
from app.spreadsheet.store import (
    apply_user_corrections,
    delete_user_dataset,
    fetch_dataset_full,
    fetch_latest_report_for_dataset,
    fetch_spreadsheet_report,
    list_user_datasets,
    save_spreadsheet_report,
    save_uploaded_dataset,
    update_dataset_status,
)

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


# ---------------------------------------------------------------------------
# Module 2: Independent Spreadsheet Analytics Endpoints
# ---------------------------------------------------------------------------


def _validate_uuid_or_400(raw_id: str, label: str = "identifier") -> str:
    try:
        UUID(raw_id)
        return raw_id
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid {label}.") from exc


@router.post("/spreadsheet/upload")
async def upload_spreadsheet(
    file: UploadFile = File(...),
    user: dict = Depends(require_authenticated_user),
):
    content = await file.read()
    try:
        parsed = parse_spreadsheet(file.filename or "", content)
    except SpreadsheetParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        return await save_uploaded_dataset(
            user_id=user.get("id", "authenticated-demo-user"),
            user_jwt=user.get("access_token"),
            parsed=parsed,
            original_bytes=content,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/spreadsheet/datasets/{dataset_id}/analyze")
async def analyze_spreadsheet_dataset(
    dataset_id: str,
    user: dict = Depends(require_authenticated_user),
):
    _validate_uuid_or_400(dataset_id, "dataset identifier")
    uid = user.get("id", "authenticated-demo-user")
    jwt = user.get("access_token")

    dataset, _ = await fetch_dataset_full(dataset_id, uid, jwt)
    if not dataset:
        raise HTTPException(status_code=404, detail="Spreadsheet dataset not found.")

    await update_dataset_status(dataset_id, uid, jwt, "analyzing")
    try:
        analysis = await run_spreadsheet_four_agent_analysis(dataset)
        return await save_spreadsheet_report(user_id=uid, user_jwt=jwt, analysis=analysis)
    except Exception as exc:
        await update_dataset_status(dataset_id, uid, jwt, "failed")
        raise HTTPException(status_code=500, detail=f"Spreadsheet analysis failed: {exc}") from exc


@router.get("/spreadsheet/datasets")
async def list_spreadsheet_datasets(user: dict = Depends(require_authenticated_user)):
    try:
        return await list_user_datasets(
            user_id=user.get("id", "authenticated-demo-user"),
            user_jwt=user.get("access_token"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/spreadsheet/datasets/{dataset_id}")
async def get_spreadsheet_dataset(dataset_id: str, user: dict = Depends(require_authenticated_user)):
    _validate_uuid_or_400(dataset_id, "dataset identifier")
    uid = user.get("id", "authenticated-demo-user")
    jwt = user.get("access_token")

    dataset, _ = await fetch_dataset_full(dataset_id, uid, jwt)
    if not dataset:
        raise HTTPException(status_code=404, detail="Spreadsheet dataset not found.")

    latest_report = await fetch_latest_report_for_dataset(dataset_id, uid, jwt)
    return {
        "id": dataset["id"],
        "file_name": dataset["file_name"],
        "file_format": dataset["file_format"],
        "file_size_bytes": dataset["file_size_bytes"],
        "sheet_names": dataset.get("sheet_names") or [],
        "total_rows": dataset.get("total_rows", 0),
        "total_columns": dataset.get("total_columns", 0),
        "analysis_status": dataset.get("analysis_status", "uploaded"),
        "uploaded_at": dataset.get("uploaded_at"),
        "preview_data": dataset.get("preview_data") or {},
        "latest_report": latest_report,
    }


@router.delete("/spreadsheet/datasets/{dataset_id}")
async def remove_spreadsheet_dataset(dataset_id: str, user: dict = Depends(require_authenticated_user)):
    _validate_uuid_or_400(dataset_id, "dataset identifier")
    deleted = await delete_user_dataset(
        dataset_id=dataset_id,
        user_id=user.get("id", "authenticated-demo-user"),
        user_jwt=user.get("access_token"),
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Spreadsheet dataset not found.")
    return {"deleted": True, "id": dataset_id}


@router.get("/spreadsheet/reports/{report_id}")
async def get_spreadsheet_analysis_report(report_id: str, user: dict = Depends(require_authenticated_user)):
    _validate_uuid_or_400(report_id, "report identifier")
    report = await fetch_spreadsheet_report(
        report_id=report_id,
        user_id=user.get("id", "authenticated-demo-user"),
        user_jwt=user.get("access_token"),
    )
    if not report:
        raise HTTPException(status_code=404, detail="Spreadsheet analysis report not found.")
    return report


@router.post("/spreadsheet/reports/{report_id}/corrections")
async def save_spreadsheet_corrections(
    report_id: str,
    payload: dict[str, Any] = Body(...),
    user: dict = Depends(require_authenticated_user),
):
    _validate_uuid_or_400(report_id, "report identifier")
    decisions = payload.get("decisions")
    if not isinstance(decisions, list):
        raise HTTPException(status_code=422, detail="Correction decisions must be a list.")

    updated = await apply_user_corrections(
        report_id=report_id,
        user_id=user.get("id", "authenticated-demo-user"),
        user_jwt=user.get("access_token"),
        decisions=decisions,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Spreadsheet analysis report not found.")
    return updated


@router.get("/spreadsheet/datasets/{dataset_id}/download-original")
async def download_original_spreadsheet(dataset_id: str, user: dict = Depends(require_authenticated_user)):
    _validate_uuid_or_400(dataset_id, "dataset identifier")
    dataset, orig_bytes = await fetch_dataset_full(
        dataset_id,
        user.get("id", "authenticated-demo-user"),
        user.get("access_token"),
    )
    if not dataset:
        raise HTTPException(status_code=404, detail="Spreadsheet dataset not found.")

    if orig_bytes is None:
        # Rebuild from stored workbook_data if binary storage object is unavailable
        orig_bytes, out_name, media = build_corrected_spreadsheet(
            file_name=dataset["file_name"],
            file_format=dataset["file_format"],
            original_bytes=None,
            workbook_data=dataset.get("workbook_data") or {},
            issues=[],
        )
    else:
        out_name = Path(dataset["file_name"]).name
        ext = dataset["file_format"]
        media = (
            "text/csv"
            if ext == "csv"
            else (
                "application/vnd.ms-excel"
                if ext == "xls"
                else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        )

    safe_name = Path(out_name).name.replace('"', "")
    return Response(
        content=orig_bytes,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.get("/spreadsheet/reports/{report_id}/download-corrected")
async def download_corrected_spreadsheet(report_id: str, user: dict = Depends(require_authenticated_user)):
    _validate_uuid_or_400(report_id, "report identifier")
    uid = user.get("id", "authenticated-demo-user")
    jwt = user.get("access_token")

    report = await fetch_spreadsheet_report(report_id, uid, jwt)
    if not report:
        raise HTTPException(status_code=404, detail="Spreadsheet analysis report not found.")

    dataset, orig_bytes = await fetch_dataset_full(report["dataset_id"], uid, jwt)
    if not dataset:
        raise HTTPException(status_code=404, detail="Spreadsheet dataset not found.")

    out_bytes, out_name, media = build_corrected_spreadsheet(
        file_name=dataset["file_name"],
        file_format=dataset["file_format"],
        original_bytes=orig_bytes,
        workbook_data=dataset.get("workbook_data") or {},
        issues=report.get("issues") or [],
    )
    safe_name = Path(out_name).name.replace('"', "")
    return Response(
        content=out_bytes,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.get("/spreadsheet/reports/{report_id}/download-report")
async def download_spreadsheet_report_file(report_id: str, user: dict = Depends(require_authenticated_user)):
    _validate_uuid_or_400(report_id, "report identifier")
    report = await fetch_spreadsheet_report(
        report_id=report_id,
        user_id=user.get("id", "authenticated-demo-user"),
        user_jwt=user.get("access_token"),
    )
    if not report:
        raise HTTPException(status_code=404, detail="Spreadsheet analysis report not found.")

    html_bytes, out_name = build_analysis_report_html(report)
    safe_name = Path(out_name).name.replace('"', "")
    return Response(
        content=html_bytes,
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )
