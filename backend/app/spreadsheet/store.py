"""Supabase Storage + PostgREST persistence (with offline test fallback) for Spreadsheet Analytics."""
from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any
from uuid import uuid4

import httpx

from app.core.config import get_supabase_config

logger = logging.getLogger(__name__)

STORAGE_BUCKET = "spreadsheet-uploads"

# In-memory fallback used ONLY when Supabase is unconfigured (e.g., offline pytest runs)
_FALLBACK_DATASETS: dict[str, dict[str, Any]] = {}
_FALLBACK_FILES: dict[str, bytes] = {}
_FALLBACK_REPORTS: dict[str, dict[str, Any]] = {}
_FALLBACK_CORRECTIONS: dict[str, list[dict[str, Any]]] = {}


def _headers(user_jwt: str | None) -> dict[str, str] | None:
    cfg = get_supabase_config()
    if not cfg["url"] or not cfg["anon_key"] or not user_jwt:
        return None
    return {
        "apikey": cfg["anon_key"],
        "Authorization": f"Bearer {user_jwt}",
        "Content-Type": "application/json",
    }


def _rest_url(path: str) -> str:
    cfg = get_supabase_config()
    return f"{cfg['url'].rstrip('/')}/rest/v1/{path.lstrip('/')}"


def _storage_url(path: str) -> str:
    cfg = get_supabase_config()
    return f"{cfg['url'].rstrip('/')}/storage/v1/object/{STORAGE_BUCKET}/{path.lstrip('/')}"


async def save_uploaded_dataset(
    *,
    user_id: str,
    user_jwt: str | None,
    parsed: dict[str, Any],
    original_bytes: bytes,
) -> dict[str, Any]:
    dataset_id = str(uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    storage_path = f"{user_id}/{dataset_id}/{parsed['file_name']}"

    row = {
        "id": dataset_id,
        "user_id": user_id,
        "file_name": parsed["file_name"],
        "file_format": parsed["file_format"],
        "file_size_bytes": parsed["file_size_bytes"],
        "storage_path": storage_path,
        "sheet_names": parsed["sheet_names"],
        "total_rows": parsed["total_rows"],
        "total_columns": parsed["total_columns"],
        "preview_data": parsed["preview_data"],
        "workbook_data": parsed["workbook_data"],
        "analysis_status": "uploaded",
        "uploaded_at": now_iso,
    }

    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                # Upload original binary to private Supabase Storage bucket
                up_resp = await client.post(
                    _storage_url(storage_path),
                    headers={
                        "apikey": headers["apikey"],
                        "Authorization": headers["Authorization"],
                        "Content-Type": "application/octet-stream",
                        "x-upsert": "true",
                    },
                    content=original_bytes,
                )
                if up_resp.status_code not in (200, 201):
                    logger.warning("Supabase storage upload HTTP %s: %s", up_resp.status_code, up_resp.text[:200])
                    row["storage_path"] = None

                db_resp = await client.post(
                    _rest_url("spreadsheet_datasets"),
                    headers={**headers, "Prefer": "return=representation"},
                    json=row,
                )
                if db_resp.status_code not in (200, 201):
                    raise RuntimeError(f"spreadsheet_datasets HTTP {db_resp.status_code}: {db_resp.text[:240]}")
                saved = db_resp.json()[0]
                return _public_dataset_summary(saved, include_preview=True)
        except Exception as exc:
            logger.error("Failed to save dataset to Supabase: %s", exc)
            raise RuntimeError(f"Dataset upload persistence failed: {exc}") from exc

    _FALLBACK_DATASETS[dataset_id] = row
    _FALLBACK_FILES[dataset_id] = original_bytes
    return _public_dataset_summary(row, include_preview=True)


def _public_dataset_summary(row: dict[str, Any], include_preview: bool = False) -> dict[str, Any]:
    out = {
        "id": row["id"],
        "file_name": row["file_name"],
        "file_format": row["file_format"],
        "file_size_bytes": row["file_size_bytes"],
        "sheet_names": row.get("sheet_names") or [],
        "total_rows": row.get("total_rows", 0),
        "total_columns": row.get("total_columns", 0),
        "analysis_status": row.get("analysis_status", "uploaded"),
        "uploaded_at": row.get("uploaded_at"),
    }
    if include_preview:
        out["preview_data"] = row.get("preview_data") or {}
    return out


async def list_user_datasets(user_id: str, user_jwt: str | None) -> list[dict[str, Any]]:
    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                ds_resp = await client.get(
                    _rest_url("spreadsheet_datasets"),
                    headers=headers,
                    params={
                        "select": "id,file_name,file_format,file_size_bytes,sheet_names,total_rows,total_columns,analysis_status,uploaded_at",
                        "user_id": f"eq.{user_id}",
                        "order": "uploaded_at.desc",
                    },
                )
                if ds_resp.status_code != 200:
                    raise RuntimeError(f"Failed to load datasets HTTP {ds_resp.status_code}")
                datasets = ds_resp.json()

                rep_resp = await client.get(
                    _rest_url("spreadsheet_analysis_reports"),
                    headers=headers,
                    params={
                        "select": "id,dataset_id,quality_assessment,summary_counts,created_at",
                        "user_id": f"eq.{user_id}",
                        "order": "created_at.desc",
                    },
                )
                reports = rep_resp.json() if rep_resp.status_code == 200 else []
            latest_by_ds: dict[str, dict[str, Any]] = {}
            for r in reports:
                latest_by_ds.setdefault(r["dataset_id"], r)
            for ds in datasets:
                rep = latest_by_ds.get(ds["id"])
                ds["latest_report_id"] = rep["id"] if rep else None
                ds["quality_assessment"] = rep["quality_assessment"] if rep else None
                ds["summary_counts"] = rep["summary_counts"] if rep else None
            return datasets
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Could not load spreadsheet datasets: {exc}") from exc

    rows = [
        _public_dataset_summary(d)
        for d in sorted(
            _FALLBACK_DATASETS.values(),
            key=lambda x: x["uploaded_at"],
            reverse=True,
        )
        if d["user_id"] == user_id
    ]
    for ds in rows:
        rep = next(
            (r for r in reversed(list(_FALLBACK_REPORTS.values())) if r["dataset_id"] == ds["id"] and r["user_id"] == user_id),
            None,
        )
        ds["latest_report_id"] = rep["id"] if rep else None
        ds["quality_assessment"] = rep["quality_assessment"] if rep else None
        ds["summary_counts"] = rep["summary_counts"] if rep else None
    return rows


async def fetch_dataset_full(dataset_id: str, user_id: str, user_jwt: str | None) -> tuple[dict[str, Any] | None, bytes | None]:
    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    _rest_url("spreadsheet_datasets"),
                    headers=headers,
                    params={"id": f"eq.{dataset_id}", "user_id": f"eq.{user_id}"},
                )
                if resp.status_code != 200 or not resp.json():
                    return None, None
                ds = resp.json()[0]
                orig_bytes = None
                if ds.get("storage_path"):
                    dl = await client.get(
                        _storage_url(ds["storage_path"]),
                        headers={"apikey": headers["apikey"], "Authorization": headers["Authorization"]},
                    )
                    if dl.status_code == 200:
                        orig_bytes = dl.content
                return ds, orig_bytes
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Could not load dataset: {exc}") from exc

    ds = _FALLBACK_DATASETS.get(dataset_id)
    if not ds or ds["user_id"] != user_id:
        return None, None
    return ds, _FALLBACK_FILES.get(dataset_id)


async def update_dataset_status(dataset_id: str, user_id: str, user_jwt: str | None, status: str) -> None:
    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                await client.patch(
                    _rest_url("spreadsheet_datasets"),
                    headers=headers,
                    params={"id": f"eq.{dataset_id}", "user_id": f"eq.{user_id}"},
                    json={"analysis_status": status},
                )
        except Exception:
            pass
        return
    if dataset_id in _FALLBACK_DATASETS and _FALLBACK_DATASETS[dataset_id]["user_id"] == user_id:
        _FALLBACK_DATASETS[dataset_id]["analysis_status"] = status


async def save_spreadsheet_report(
    *,
    user_id: str,
    user_jwt: str | None,
    analysis: dict[str, Any],
) -> dict[str, Any]:
    report_id = str(uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    row = {
        "id": report_id,
        "dataset_id": analysis["dataset_id"],
        "user_id": user_id,
        "file_name": analysis["file_name"],
        "engine_mode": analysis["engine_mode"],
        "quality_assessment": analysis["quality_assessment"],
        "dataset_overview": analysis["dataset_overview"],
        "summary_counts": analysis["summary_counts"],
        "issues": analysis["issues"],
        "agent_findings": analysis["agent_findings"],
        "created_at": now_iso,
    }

    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    _rest_url("spreadsheet_analysis_reports"),
                    headers={**headers, "Prefer": "return=representation"},
                    json=row,
                )
                if resp.status_code not in (200, 201):
                    raise RuntimeError(f"spreadsheet_analysis_reports HTTP {resp.status_code}: {resp.text[:240]}")
                saved = resp.json()[0]
            await update_dataset_status(analysis["dataset_id"], user_id, user_jwt, "completed")
            return saved
        except Exception as exc:
            raise RuntimeError(f"Failed to persist spreadsheet report: {exc}") from exc

    _FALLBACK_REPORTS[report_id] = row
    await update_dataset_status(analysis["dataset_id"], user_id, user_jwt, "completed")
    return row


async def fetch_spreadsheet_report(report_id: str, user_id: str, user_jwt: str | None) -> dict[str, Any] | None:
    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                resp = await client.get(
                    _rest_url("spreadsheet_analysis_reports"),
                    headers=headers,
                    params={"id": f"eq.{report_id}", "user_id": f"eq.{user_id}"},
                )
                if resp.status_code != 200 or not resp.json():
                    return None
                rep = resp.json()[0]
                corr_resp = await client.get(
                    _rest_url("spreadsheet_correction_history"),
                    headers=headers,
                    params={"report_id": f"eq.{report_id}", "user_id": f"eq.{user_id}", "order": "applied_at.desc"},
                )
                rep["correction_history"] = corr_resp.json() if corr_resp.status_code == 200 else []
                return rep
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Failed to load spreadsheet report: {exc}") from exc

    rep = _FALLBACK_REPORTS.get(report_id)
    if not rep or rep["user_id"] != user_id:
        return None
    return {**rep, "correction_history": list(_FALLBACK_CORRECTIONS.get(report_id, []))}


async def fetch_latest_report_for_dataset(dataset_id: str, user_id: str, user_jwt: str | None) -> dict[str, Any] | None:
    headers = _headers(user_jwt)
    if headers:
        async with httpx.AsyncClient(timeout=12) as client:
            resp = await client.get(
                _rest_url("spreadsheet_analysis_reports"),
                headers=headers,
                params={
                    "dataset_id": f"eq.{dataset_id}",
                    "user_id": f"eq.{user_id}",
                    "order": "created_at.desc",
                    "limit": "1",
                },
            )
            if resp.status_code != 200 or not resp.json():
                return None
            return await fetch_spreadsheet_report(resp.json()[0]["id"], user_id, user_jwt)

    matches = [r for r in _FALLBACK_REPORTS.values() if r["dataset_id"] == dataset_id and r["user_id"] == user_id]
    if not matches:
        return None
    return await fetch_spreadsheet_report(matches[-1]["id"], user_id, user_jwt)


async def apply_user_corrections(
    *,
    report_id: str,
    user_id: str,
    user_jwt: str | None,
    decisions: list[dict[str, Any]],
) -> dict[str, Any] | None:
    report = await fetch_spreadsheet_report(report_id, user_id, user_jwt)
    if not report:
        return None

    dec_map = {d["issue_id"]: d for d in decisions if d.get("issue_id")}
    updated_issues = []
    approved_count = 0
    rejected_count = 0
    manual_count = 0
    snapshot = []

    for issue in report.get("issues", []):
        copy_issue = dict(issue)
        dec = dec_map.get(copy_issue["id"])
        if dec:
            status = dec.get("status", "pending")
            if status in {"approved", "rejected", "manual_resolved", "pending"}:
                copy_issue["status"] = status
            if "corrected_value" in dec and dec["corrected_value"] is not None:
                copy_issue["corrected_value"] = dec["corrected_value"]

        if copy_issue["status"] == "approved":
            approved_count += 1
            snapshot.append({
                "issue_id": copy_issue["id"],
                "sheet_name": copy_issue["sheet_name"],
                "row_number": copy_issue["row_number"],
                "column_name": copy_issue["column_name"],
                "original_value": copy_issue["original_value"],
                "corrected_value": copy_issue["corrected_value"],
                "status": "approved",
            })
        elif copy_issue["status"] == "manual_resolved":
            manual_count += 1
            snapshot.append({
                "issue_id": copy_issue["id"],
                "sheet_name": copy_issue["sheet_name"],
                "row_number": copy_issue["row_number"],
                "column_name": copy_issue["column_name"],
                "original_value": copy_issue["original_value"],
                "corrected_value": copy_issue["corrected_value"],
                "status": "manual_resolved",
            })
        elif copy_issue["status"] == "rejected":
            rejected_count += 1

        updated_issues.append(copy_issue)

    history_entry = {
        "id": str(uuid4()),
        "report_id": report_id,
        "dataset_id": report["dataset_id"],
        "user_id": user_id,
        "approved_count": approved_count,
        "rejected_count": rejected_count,
        "manual_count": manual_count,
        "corrections_snapshot": snapshot,
        "applied_at": datetime.now(timezone.utc).isoformat(),
    }

    headers = _headers(user_jwt)
    if headers:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                up_resp = await client.patch(
                    _rest_url("spreadsheet_analysis_reports"),
                    headers=headers,
                    params={"id": f"eq.{report_id}", "user_id": f"eq.{user_id}"},
                    json={"issues": updated_issues},
                )
                if up_resp.status_code not in (200, 204):
                    raise RuntimeError(f"Update issues HTTP {up_resp.status_code}")

                h_resp = await client.post(
                    _rest_url("spreadsheet_correction_history"),
                    headers=headers,
                    json=history_entry,
                )
                if h_resp.status_code not in (200, 201):
                    raise RuntimeError(f"Correction history HTTP {h_resp.status_code}")
            return await fetch_spreadsheet_report(report_id, user_id, user_jwt)
        except Exception as exc:
            raise RuntimeError(f"Failed to save corrections: {exc}") from exc

    _FALLBACK_REPORTS[report_id]["issues"] = updated_issues
    _FALLBACK_CORRECTIONS.setdefault(report_id, []).insert(0, history_entry)
    return await fetch_spreadsheet_report(report_id, user_id, user_jwt)


async def delete_user_dataset(dataset_id: str, user_id: str, user_jwt: str | None) -> bool:
    ds, _ = await fetch_dataset_full(dataset_id, user_id, user_jwt)
    if not ds:
        return False

    headers = _headers(user_jwt)
    if headers:
        async with httpx.AsyncClient(timeout=12) as client:
            if ds.get("storage_path"):
                await client.delete(
                    _storage_url(ds["storage_path"]),
                    headers={"apikey": headers["apikey"], "Authorization": headers["Authorization"]},
                )
            del_resp = await client.delete(
                _rest_url("spreadsheet_datasets"),
                headers=headers,
                params={"id": f"eq.{dataset_id}", "user_id": f"eq.{user_id}"},
            )
            return del_resp.status_code in (200, 204)

    _FALLBACK_DATASETS.pop(dataset_id, None)
    _FALLBACK_FILES.pop(dataset_id, None)
    for rid in [k for k, v in _FALLBACK_REPORTS.items() if v["dataset_id"] == dataset_id]:
        _FALLBACK_REPORTS.pop(rid, None)
        _FALLBACK_CORRECTIONS.pop(rid, None)
    return True
