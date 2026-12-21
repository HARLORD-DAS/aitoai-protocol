"""Four-Agent Spreadsheet Analytics Workflow (independent of Transaction Intelligence)."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
import logging
import math
import re
from statistics import median
from typing import Any
from uuid import uuid4

from app.adapters.gemini_adapter import GeminiAdapterError, generate_structured_json
from app.core.config import (
    get_llm_api_key,
    get_llm_max_retries,
    get_llm_model,
    get_llm_provider,
    get_llm_timeout,
)

logger = logging.getLogger(__name__)

_NUMERIC_CLEAN_RE = re.compile(r"^[\s₹$€£]*([+-]?\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*$")
_PLAIN_NUM_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_ISO_DATE_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$")
_DMY_MONTH_NAME_RE = re.compile(
    r"^(\d{1,2})[-\s]([A-Za-z]{3,9})[-\s,]+\s*(\d{4})$"
)
_SLASH_DATE_RE = re.compile(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})$")
_MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MISSING_SENTINELS = {"", "na", "n/a", "null", "none", "nan", "-", "--", "missing"}


def _is_blank(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, str) and val.strip() == "":
        return True
    return False


def _try_parse_number(val: Any) -> tuple[bool, float | int | None, bool]:
    """Return (is_numeric, parsed_number, had_formatting_noise)."""
    if isinstance(val, bool) or val is None:
        return False, None, False
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return False, None, False
        return True, val, False
    s = str(val).strip()
    if not s:
        return False, None, False
    if _PLAIN_NUM_RE.match(s):
        num = float(s) if "." in s else int(s)
        return True, num, s != str(val)
    cleaned = s.replace(",", "").replace("₹", "").replace("$", "").replace("€", "").replace("£", "").strip()
    if _PLAIN_NUM_RE.match(cleaned) and any(ch in s for ch in (",", "₹", "$", "€", "£", " ")):
        num = float(cleaned) if "." in cleaned else int(cleaned)
        return True, num, True
    return False, None, False


def _try_parse_date(val: Any) -> tuple[str, str | None]:
    """Return (kind: 'iso' | 'unambiguous' | 'ambiguous' | 'invalid', normalized_iso_or_none)."""
    if val is None or isinstance(val, (bool, int, float)):
        return "invalid", None
    s = str(val).strip()
    if not s:
        return "invalid", None

    # ISO YYYY-MM-DD or YYYY/MM/DD
    m_iso = _ISO_DATE_RE.match(s)
    if m_iso:
        y, m, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        try:
            iso = datetime(y, m, d).date().isoformat()
            return ("iso" if s == iso else "unambiguous"), iso
        except ValueError:
            return "invalid", None

    # DD-Mon-YYYY
    m_mon = _DMY_MONTH_NAME_RE.match(s)
    if m_mon:
        d, mon_str, y = int(m_mon.group(1)), m_mon.group(2).lower(), int(m_mon.group(3))
        m = _MONTH_MAP.get(mon_str)
        if m:
            try:
                return "unambiguous", datetime(y, m, d).date().isoformat()
            except ValueError:
                return "invalid", None

    # DD/MM/YYYY vs MM/DD/YYYY
    m_slash = _SLASH_DATE_RE.match(s)
    if m_slash:
        p1, p2, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
        if y < 100:
            y += 2000
        if p1 > 12 and 1 <= p2 <= 12:
            try:
                return "unambiguous", datetime(y, p2, p1).date().isoformat()
            except ValueError:
                return "invalid", None
        if p2 > 12 and 1 <= p1 <= 12:
            try:
                return "unambiguous", datetime(y, p1, p2).date().isoformat()
            except ValueError:
                return "invalid", None
        if 1 <= p1 <= 12 and 1 <= p2 <= 12:
            # Ambiguous DD/MM vs MM/DD when p1 != p2
            if p1 == p2:
                try:
                    return "unambiguous", datetime(y, p1, p2).date().isoformat()
                except ValueError:
                    return "invalid", None
            return "ambiguous", None
        return "invalid", None

    return "invalid", None


def _looks_like_date_header(header: str) -> bool:
    h = header.lower()
    return any(tok in h for tok in ("date", "time", "dob", "timestamp", "created", "updated", "on"))


def _infer_column_type(header: str, values: list[Any]) -> str:
    non_blank = [v for v in values if not _is_blank(v) and str(v).strip().lower() not in _MISSING_SENTINELS]
    if not non_blank:
        return "empty"

    num_hits = sum(1 for v in non_blank if _try_parse_number(v)[0])
    date_hits = sum(1 for v in non_blank if _try_parse_date(v)[0] in {"iso", "unambiguous", "ambiguous"})
    bool_hits = sum(1 for v in non_blank if isinstance(v, bool) or str(v).strip().lower() in {"true", "false", "yes", "no"})

    n = len(non_blank)
    if num_hits / n >= 0.65:
        all_int = all(
            isinstance(_try_parse_number(v)[1], int) or (isinstance(_try_parse_number(v)[1], float) and float(_try_parse_number(v)[1]).is_integer())
            for v in non_blank if _try_parse_number(v)[0]
        )
        return "integer" if all_int else "numeric"
    if date_hits / n >= 0.6 or (_looks_like_date_header(header) and date_hits >= 1):
        return "date"
    if bool_hits / n >= 0.8:
        return "boolean"

    distinct = {str(v).strip().lower() for v in non_blank}
    if len(distinct) <= max(12, int(n * 0.45)):
        return "categorical"
    return "text"


async def _invoke_gemini_spreadsheet_agent(
    *,
    agent_name: str,
    responsibility: str,
    facts: dict[str, Any],
) -> dict[str, Any] | None:
    api_key = get_llm_api_key()
    provider = get_llm_provider()
    if not api_key or provider == "none":
        return None

    system_instruction = (
        f"You are {agent_name} inside National Indian Bank Spreadsheet Analytics. "
        "Strict rules: Use ONLY the supplied dataset statistics, cell examples, and deterministic findings. "
        "Never invent row numbers, column names, or replacement values for missing data. "
        "Return JSON with keys: summary (1-3 sentence string), assessment (short phrase string), "
        "notes (array of concise strings)."
    )
    try:
        data = await generate_structured_json(
            prompt=f"Agent: {agent_name}\nResponsibility: {responsibility}\nFacts:\n{json.dumps(facts, default=str)[:14000]}",
            system_instruction=system_instruction,
            api_key=api_key,
            model=get_llm_model(),
            timeout=get_llm_timeout(),
            max_retries=get_llm_max_retries(),
        )
        summary = str(data.get("summary") or "").strip()
        if not summary:
            return None
        return {
            "summary": summary,
            "assessment": str(data.get("assessment") or "Completed").strip(),
            "notes": [str(x).strip() for x in (data.get("notes") or []) if isinstance(x, str) and x.strip()],
        }
    except (GeminiAdapterError, Exception) as exc:
        logger.warning("Gemini fallback triggered for spreadsheet %s: %s", agent_name, exc)
        return None


def _make_issue(
    *,
    agent_key: str,
    issue_type: str,
    category: str,
    sheet_name: str,
    row_number: int | None,
    column_name: str | None,
    original_value: Any,
    explanation: str,
    why_attention: str,
    recommended_correction: str,
    corrected_value: Any,
    correction_reason: str,
    manual_verification_required: bool,
    auto_fixable: bool,
) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "source_agent": agent_key,
        "issue_type": issue_type,
        "category": category,
        "sheet_name": sheet_name,
        "row_number": row_number,
        "column_name": column_name,
        "original_value": original_value,
        "explanation": explanation,
        "why_attention": why_attention,
        "recommended_correction": recommended_correction,
        "corrected_value": corrected_value,
        "correction_reason": correction_reason,
        "manual_verification_required": manual_verification_required,
        "auto_fixable": auto_fixable,
        "status": "pending",
    }


async def _run_agent_1_structure(workbook: dict[str, Any], file_meta: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    sheets = workbook.get("sheets", [])
    overview_sheets: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    inferred_types_map: dict[str, dict[str, str]] = {}

    for sheet in sheets:
        sname = sheet["sheet_name"]
        headers = sheet["headers"]
        rows = sheet["rows"]
        col_types: dict[str, str] = {}
        blank_columns: list[str] = []

        for c_idx, col_name in enumerate(headers):
            col_vals = [r["values"][c_idx] if c_idx < len(r["values"]) else None for r in rows]
            ctype = _infer_column_type(col_name, col_vals)
            col_types[col_name] = ctype
            if ctype == "empty" and rows:
                blank_columns.append(col_name)
                issues.append(_make_issue(
                    agent_key="data_structure",
                    issue_type="Blank Column",
                    category="structural_inconsistency",
                    sheet_name=sname,
                    row_number=1,
                    column_name=col_name,
                    original_value=None,
                    explanation=f"Column '{col_name}' contains no populated values across {len(rows)} rows.",
                    why_attention="Unused or unpopulated columns can indicate export alignment or missing data extraction.",
                    recommended_correction="Verify whether this column should be populated or removed from downstream processing.",
                    corrected_value=None,
                    correction_reason="Structural column removal requires user confirmation.",
                    manual_verification_required=True,
                    auto_fixable=False,
                ))

        inferred_types_map[sname] = col_types

        # Header naming checks
        for note in sheet.get("header_notes", []):
            issues.append(_make_issue(
                agent_key="data_structure",
                issue_type="Header Naming Inconsistency",
                category="structural_inconsistency",
                sheet_name=sname,
                row_number=1,
                column_name=note["assigned"],
                original_value=note["raw"],
                explanation=f"Column {note['col_index']} header issue ({note['issue'].replace('_', ' ')}): '{note['raw']}'.",
                why_attention="Inconsistent or duplicate headers break automated field mapping and formulas.",
                recommended_correction=f"Standardize header name to '{note['assigned']}'.",
                corrected_value=None,
                correction_reason="Header renaming affects sheet schema and requires confirmation.",
                manual_verification_required=True,
                auto_fixable=False,
            ))

        # Blank rows
        blank_rows = [r["row_number"] for r in rows if all(_is_blank(v) for v in r["values"])]
        for rnum in blank_rows:
            issues.append(_make_issue(
                agent_key="data_structure",
                issue_type="Blank Row",
                category="structural_inconsistency",
                sheet_name=sname,
                row_number=rnum,
                column_name=None,
                original_value="",
                explanation=f"Row {rnum} in '{sname}' is completely blank.",
                why_attention="Blank separator rows can interrupt table ranges, aggregations, and record counts.",
                recommended_correction="Verify whether row should be populated or removed.",
                corrected_value=None,
                correction_reason="Deleting rows requires manual confirmation.",
                manual_verification_required=True,
                auto_fixable=False,
            ))

        # Ragged CSV rows
        for rag in sheet.get("ragged_rows", []):
            issues.append(_make_issue(
                agent_key="data_structure",
                issue_type="Column Count Mismatch",
                category="structural_inconsistency",
                sheet_name=sname,
                row_number=rag["row_number"],
                column_name=None,
                original_value=f"{rag['actual_cols']} cells",
                explanation=f"Row {rag['row_number']} has {rag['actual_cols']} cell(s), expected {rag['expected_cols']}.",
                why_attention="Misaligned delimiters shift values into incorrect columns.",
                recommended_correction="Inspect delimiter escaping or trailing commas on this row.",
                corrected_value=None,
                correction_reason="Row alignment must be verified manually.",
                manual_verification_required=True,
                auto_fixable=False,
            ))

        overview_sheets.append({
            "sheet_name": sname,
            "row_count": sheet["row_count"],
            "column_count": sheet["column_count"],
            "headers": headers,
            "column_types": col_types,
            "blank_rows": blank_rows,
            "blank_columns": blank_columns,
        })

    overview = {
        "file_name": file_meta["file_name"],
        "file_format": file_meta["file_format"],
        "file_size_bytes": file_meta["file_size_bytes"],
        "total_rows": file_meta["total_rows"],
        "total_columns": file_meta["total_columns"],
        "sheet_names": file_meta["sheet_names"],
        "column_types": inferred_types_map,
        "sheets": overview_sheets,
        "analysis_status": "completed",
    }

    det_summary = (
        f"Inspected {len(sheets)} sheet(s) totaling {file_meta['total_rows']} data row(s) and "
        f"{file_meta['total_columns']} column(s). Identified column data types and {len(issues)} structural finding(s)."
    )
    ai = await _invoke_gemini_spreadsheet_agent(
        agent_name="Data Structure Analysis Agent",
        responsibility="Analyze spreadsheet structure, column names, data types, blank rows/columns, and structural inconsistencies.",
        facts={"overview": overview, "structural_issue_count": len(issues)},
    )
    agent_output = {
        "agent_key": "data_structure",
        "name": "Data Structure Analysis Agent",
        "engine": "gemini" if ai else "deterministic_fallback",
        "assessment": ai["assessment"] if ai else ("Structural inconsistencies detected" if issues else "Clean tabular structure"),
        "summary": ai["summary"] if ai else det_summary,
        "issue_count": len(issues),
        "notes": ai["notes"] if ai else [],
    }
    return agent_output, overview, issues


async def _run_agent_2_quality(workbook: dict[str, Any], overview: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    issues: list[dict[str, Any]] = []
    sheets = workbook.get("sheets", [])
    types_by_sheet = overview.get("column_types", {})

    for sheet in sheets:
        sname = sheet["sheet_name"]
        headers = sheet["headers"]
        rows = sheet["rows"]
        col_types = types_by_sheet.get(sname, {})

        # 1. Duplicate records across non-blank rows
        seen_rows: dict[tuple[Any, ...], int] = {}
        for r in rows:
            if all(_is_blank(v) for v in r["values"]):
                continue
            sig = tuple("" if v is None else str(v).strip() for v in r["values"])
            if sig in seen_rows:
                first_row = seen_rows[sig]
                issues.append(_make_issue(
                    agent_key="data_quality",
                    issue_type="Duplicate Record",
                    category="duplicate_record",
                    sheet_name=sname,
                    row_number=r["row_number"],
                    column_name=headers[0] if headers else None,
                    original_value=str(r["values"][0]) if r["values"] else "",
                    explanation=f"Row {r['row_number']} is an exact duplicate of row {first_row}.",
                    why_attention="Duplicate records inflate totals, counts, and reconciliation figures.",
                    recommended_correction=f"Verify whether row {r['row_number']} is an unintended duplicate of row {first_row}.",
                    corrected_value=None,
                    correction_reason="Deleting duplicate rows requires manual confirmation.",
                    manual_verification_required=True,
                    auto_fixable=False,
                ))
            else:
                seen_rows[sig] = r["row_number"]

        # 2. Per-column quality checks
        for c_idx, col_name in enumerate(headers):
            ctype = col_types.get(col_name, "text")
            if ctype == "empty":
                continue

            col_vals = [r["values"][c_idx] if c_idx < len(r["values"]) else None for r in rows]
            non_empty_count = sum(1 for v in col_vals if not _is_blank(v))

            # Determine canonical categorical case when categorical
            cat_canonical: dict[str, str] = {}
            if ctype == "categorical":
                raw_counts = Counter(str(v).strip() for v in col_vals if not _is_blank(v))
                by_lower: dict[str, Counter] = {}
                for raw_s, cnt in raw_counts.items():
                    by_lower.setdefault(raw_s.lower(), Counter())[raw_s] += cnt
                for low_k, variants in by_lower.items():
                    if len(variants) > 1:
                        cat_canonical[low_k] = variants.most_common(1)[0][0]

            for r in rows:
                if all(_is_blank(v) for v in r["values"]):
                    continue
                rnum = r["row_number"]
                val = r["values"][c_idx] if c_idx < len(r["values"]) else None

                # Missing values / sentinel missing strings
                if _is_blank(val) or (isinstance(val, str) and val.strip().lower() in _MISSING_SENTINELS):
                    if non_empty_count > 0:
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Missing Value",
                            category="missing_value",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Missing value in '{col_name}' at row {rnum}.",
                            why_attention="Blank or sentinel ('N/A'/'-') entries cause incomplete calculations or dropped records.",
                            recommended_correction="Supply the verified value manually from source records.",
                            corrected_value=None,
                            correction_reason="Missing values are never guessed automatically.",
                            manual_verification_required=True,
                            auto_fixable=False,
                        ))
                    continue

                # Numeric column checks
                if ctype in {"numeric", "integer"}:
                    is_num, parsed_num, had_noise = _try_parse_number(val)
                    if is_num and had_noise:
                        clean_val = int(parsed_num) if isinstance(parsed_num, float) and parsed_num.is_integer() and ctype == "integer" else parsed_num
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Formatted Numeric String",
                            category="invalid_entry",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Value '{val}' in numeric column '{col_name}' contains currency symbols, commas, or extra whitespace.",
                            why_attention="Formatted strings prevent numeric formulas and statistical aggregation.",
                            recommended_correction=f"Normalize to numeric value {clean_val}.",
                            corrected_value=clean_val,
                            correction_reason="Unambiguous removal of currency symbol/thousand separators.",
                            manual_verification_required=False,
                            auto_fixable=True,
                        ))
                    elif not is_num:
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Invalid Numeric Value",
                            category="invalid_entry",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Non-numeric entry '{val}' found in {ctype} column '{col_name}' at row {rnum}.",
                            why_attention="Invalid text in a numeric column causes formula errors and skewed calculations.",
                            recommended_correction="Replace with a valid number after verifying the original document.",
                            corrected_value=None,
                            correction_reason="Uncertain text-to-number conversion requires manual verification.",
                            manual_verification_required=True,
                            auto_fixable=False,
                        ))
                    continue

                # Date column checks
                if ctype == "date":
                    dkind, norm_iso = _try_parse_date(val)
                    if dkind == "unambiguous" and norm_iso:
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Inconsistent Date Format",
                            category="invalid_entry",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Date '{val}' at row {rnum} uses a non-ISO format.",
                            why_attention="Mixed date formats lead to sorting mistakes and parsing failures.",
                            recommended_correction=f"Standardize date to ISO format '{norm_iso}'.",
                            corrected_value=norm_iso,
                            correction_reason="Unambiguous date converted to standard YYYY-MM-DD format.",
                            manual_verification_required=False,
                            auto_fixable=True,
                        ))
                    elif dkind == "ambiguous":
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Ambiguous Date Format",
                            category="invalid_entry",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Date '{val}' at row {rnum} is ambiguous between DD/MM and MM/DD ordering.",
                            why_attention="Misinterpreting day vs month corrupts chronological reporting.",
                            recommended_correction="Confirm DD/MM vs MM/DD convention and enter YYYY-MM-DD.",
                            corrected_value=None,
                            correction_reason="Day/month ordering cannot be reliably inferred without context.",
                            manual_verification_required=True,
                            auto_fixable=False,
                        ))
                    elif dkind == "invalid":
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Invalid Date Entry",
                            category="invalid_entry",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Entry '{val}' in date column '{col_name}' is not a valid calendar date.",
                            why_attention="Invalid dates break chronological filtering and compliance logs.",
                            recommended_correction="Verify and correct the date value manually.",
                            corrected_value=None,
                            correction_reason="Calendar date could not be parsed.",
                            manual_verification_required=True,
                            auto_fixable=False,
                        ))
                    continue

                # Categorical & Text formatting checks
                if isinstance(val, str):
                    trimmed = val.strip()
                    collapsed = re.sub(r"\s{2,}", " ", trimmed)
                    if ctype == "categorical" and collapsed.lower() in cat_canonical:
                        target = cat_canonical[collapsed.lower()]
                        if val != target:
                            issues.append(_make_issue(
                                agent_key="data_quality",
                                issue_type="Inconsistent Categorical Value",
                                category="invalid_entry",
                                sheet_name=sname,
                                row_number=rnum,
                                column_name=col_name,
                                original_value=val,
                                explanation=f"Category '{val}' differs in casing/spacing from majority label '{target}'.",
                                why_attention="Inconsistent category labels split group-by summaries and pivot counts.",
                                recommended_correction=f"Standardize to '{target}'.",
                                corrected_value=target,
                                correction_reason="Unambiguous normalization to dominant exact-match category casing.",
                                manual_verification_required=False,
                                auto_fixable=True,
                            ))
                            continue

                    if val != collapsed:
                        issues.append(_make_issue(
                            agent_key="data_quality",
                            issue_type="Extraneous Whitespace",
                            category="invalid_entry",
                            sheet_name=sname,
                            row_number=rnum,
                            column_name=col_name,
                            original_value=val,
                            explanation=f"Value '{val}' contains leading, trailing, or repeated spaces.",
                            why_attention="Hidden whitespace causes lookup mismatches and duplicate category splits.",
                            recommended_correction=f"Trim whitespace to '{collapsed}'.",
                            corrected_value=collapsed,
                            correction_reason="Unambiguous whitespace cleanup.",
                            manual_verification_required=False,
                            auto_fixable=True,
                        ))

    det_summary = f"Scanned all cells for missing values, duplicate rows, invalid numbers/dates, and formatting inconsistencies; detected {len(issues)} data quality issue(s)."
    ai = await _invoke_gemini_spreadsheet_agent(
        agent_name="Data Quality & Validation Agent",
        responsibility="Summarize missing values, duplicates, invalid numeric/date values, and suggested deterministic fixes without guessing missing data.",
        facts={"quality_issue_count": len(issues), "sample_issues": issues[:15]},
    )
    agent_output = {
        "agent_key": "data_quality",
        "name": "Data Quality & Validation Agent",
        "engine": "gemini" if ai else "deterministic_fallback",
        "assessment": ai["assessment"] if ai else (f"{len(issues)} quality issue(s) found" if issues else "No data quality issues found"),
        "summary": ai["summary"] if ai else det_summary,
        "issue_count": len(issues),
        "notes": ai["notes"] if ai else [],
    }
    return agent_output, issues


async def _run_agent_3_statistics(workbook: dict[str, Any], overview: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    stats_summary: dict[str, dict[str, Any]] = {}
    sheets = workbook.get("sheets", [])
    types_by_sheet = overview.get("column_types", {})

    for sheet in sheets:
        sname = sheet["sheet_name"]
        headers = sheet["headers"]
        rows = sheet["rows"]
        col_types = types_by_sheet.get(sname, {})
        sheet_stats: dict[str, Any] = {}

        for c_idx, col_name in enumerate(headers):
            if col_types.get(col_name) not in {"numeric", "integer"}:
                continue

            points: list[tuple[int, float, Any]] = []
            for r in rows:
                val = r["values"][c_idx] if c_idx < len(r["values"]) else None
                ok, num, _ = _try_parse_number(val)
                if ok and num is not None:
                    points.append((r["row_number"], float(num), val))

            if len(points) < 4:
                continue

            nums = sorted(p[1] for p in points)
            n = len(nums)
            q1 = nums[n // 4]
            q3 = nums[(3 * n) // 4]
            iqr = q3 - q1
            med = median(nums)
            mean_val = sum(nums) / n
            variance = sum((x - mean_val) ** 2 for x in nums) / n
            std_dev = math.sqrt(variance)

            sheet_stats[col_name] = {
                "count": n,
                "min": nums[0],
                "max": nums[-1],
                "mean": round(mean_val, 2),
                "median": round(med, 2),
                "q1": round(q1, 2),
                "q3": round(q3, 2),
                "std_dev": round(std_dev, 2),
            }

            low_fence = q1 - 1.5 * iqr
            high_fence = q3 + 1.5 * iqr

            is_non_negative_col = any(
                kw in col_name.lower()
                for kw in ("amount", "price", "qty", "quantity", "total", "balance", "age", "salary", "revenue", "fee")
            )

            for rnum, num, orig in points:
                if is_non_negative_col and num < 0:
                    issues.append(_make_issue(
                        agent_key="statistical_anomaly",
                        issue_type="Unexpected Negative Value",
                        category="statistical_outlier",
                        sheet_name=sname,
                        row_number=rnum,
                        column_name=col_name,
                        original_value=orig,
                        explanation=f"Negative value ({num}) recorded in '{col_name}' at row {rnum} where non-negative amounts are normally expected.",
                        why_attention="Negative values may represent reversals/refunds or accidental sign-entry errors.",
                        recommended_correction="Verify whether this entry is a legitimate reversal or a sign-entry mistake.",
                        corrected_value=None,
                        correction_reason="Sign reversal could be intentional; manual confirmation required.",
                        manual_verification_required=True,
                        auto_fixable=False,
                    ))
                elif (iqr > 0 and (num < low_fence or num > high_fence)) or (
                    iqr == 0 and std_dev > 0 and abs(num - mean_val) >= 3.0 * std_dev
                ):
                    ratio_note = f"{num / med:.1f}x median ({med:,.2f})" if med not in (0, 0.0) else f"mean {mean_val:,.2f}"
                    issues.append(_make_issue(
                        agent_key="statistical_anomaly",
                        issue_type="Statistical Outlier",
                        category="statistical_outlier",
                        sheet_name=sname,
                        row_number=rnum,
                        column_name=col_name,
                        original_value=orig,
                        explanation=(
                            f"Value {orig} in '{col_name}' at row {rnum} is a statistical outlier "
                            f"({ratio_note}; IQR bounds [{low_fence:,.2f}, {high_fence:,.2f}])."
                        ),
                        why_attention="Extreme values may reflect valid high-value records or an extra-digit typing error.",
                        recommended_correction="Verify against source record; statistical outliers are not automatically treated as errors.",
                        corrected_value=None,
                        correction_reason="Outliers require human context before any modification.",
                        manual_verification_required=True,
                        auto_fixable=False,
                    ))

        # Cross-column consistency: start_date vs end_date
        lower_headers = {h.lower(): idx for idx, h in enumerate(headers)}
        if "start_date" in lower_headers and "end_date" in lower_headers:
            si, ei = lower_headers["start_date"], lower_headers["end_date"]
            for r in rows:
                s_ok, s_iso = _try_parse_date(r["values"][si])
                e_ok, e_iso = _try_parse_date(r["values"][ei])
                if s_iso and e_iso and e_iso < s_iso:
                    issues.append(_make_issue(
                        agent_key="statistical_anomaly",
                        issue_type="Cross-Column Date Inconsistency",
                        category="statistical_outlier",
                        sheet_name=sname,
                        row_number=r["row_number"],
                        column_name=headers[ei],
                        original_value=r["values"][ei],
                        explanation=f"end_date ({e_iso}) precedes start_date ({s_iso}) at row {r['row_number']}.",
                        why_attention="Reversed start/end dates indicate swapped entry or reporting period errors.",
                        recommended_correction="Verify start_date and end_date values manually.",
                        corrected_value=None,
                        correction_reason="Requires manual verification of which date is accurate.",
                        manual_verification_required=True,
                        auto_fixable=False,
                    ))

        stats_summary[sname] = sheet_stats

    det_summary = (
        f"Evaluated numerical distributions and cross-column relationships across {len(sheets)} sheet(s); "
        f"flagged {len(issues)} statistical outlier(s) or unusual pattern(s) for verification."
    )
    ai = await _invoke_gemini_spreadsheet_agent(
        agent_name="Statistical Analysis & Anomaly Detection Agent",
        responsibility="Review numerical distributions, statistical outliers, and cross-column anomalies without assuming every outlier is an error.",
        facts={"distribution_stats": stats_summary, "anomaly_count": len(issues), "sample_anomalies": issues[:10]},
    )
    agent_output = {
        "agent_key": "statistical_anomaly",
        "name": "Statistical Analysis & Anomaly Detection Agent",
        "engine": "gemini" if ai else "deterministic_fallback",
        "assessment": ai["assessment"] if ai else (f"{len(issues)} anomaly/outlier item(s) flagged" if issues else "Distributions within expected ranges"),
        "summary": ai["summary"] if ai else det_summary,
        "issue_count": len(issues),
        "notes": ai["notes"] if ai else [],
    }
    return agent_output, issues, stats_summary


async def _run_agent_4_verification(
    *,
    workbook: dict[str, Any],
    overview: dict[str, Any],
    prior_agents: list[dict[str, Any]],
    candidate_issues: list[dict[str, Any]],
    stats_summary: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, int], str]:
    """Cross-check every finding against original workbook cells, remove unsupported/duplicate claims, and consolidate."""
    sheet_lookup: dict[str, dict[str, Any]] = {}
    for s in workbook.get("sheets", []):
        row_map = {r["row_number"]: r["values"] for r in s["rows"]}
        col_map = {h: idx for idx, h in enumerate(s["headers"])}
        sheet_lookup[s["sheet_name"]] = {"rows": row_map, "cols": col_map}

    verified_issues: list[dict[str, Any]] = []
    seen_keys: set[tuple[Any, ...]] = set()
    removed_duplicates = 0
    challenged_claims = 0

    for item in candidate_issues:
        sname = item["sheet_name"]
        rnum = item["row_number"]
        cname = item["column_name"]

        # Verify against original uploaded cells
        s_info = sheet_lookup.get(sname)
        if not s_info:
            challenged_claims += 1
            continue

        if rnum is not None and rnum > 1:
            row_vals = s_info["rows"].get(rnum)
            if row_vals is None:
                challenged_claims += 1
                continue
            if cname is not None and cname in s_info["cols"]:
                c_idx = s_info["cols"][cname]
                actual_orig = row_vals[c_idx] if c_idx < len(row_vals) else None
                if actual_orig != item["original_value"] and str(actual_orig) != str(item["original_value"]):
                    item["original_value"] = actual_orig

        # Challenge any guessed correction for missing values or outliers
        if item["category"] in {"missing_value", "statistical_outlier"} and item["corrected_value"] is not None:
            item["corrected_value"] = None
            item["manual_verification_required"] = True
            item["auto_fixable"] = False
            challenged_claims += 1

        dedup_key = (sname, rnum, cname, item["category"], item["issue_type"])
        if dedup_key in seen_keys:
            removed_duplicates += 1
            continue
        seen_keys.add(dedup_key)

        item["verified_by_agent4"] = True
        verified_issues.append(item)

    counts = {
        "total_issues": len(verified_issues),
        "missing_values": sum(1 for i in verified_issues if i["category"] == "missing_value"),
        "duplicate_records": sum(1 for i in verified_issues if i["category"] == "duplicate_record"),
        "invalid_entries": sum(1 for i in verified_issues if i["category"] == "invalid_entry"),
        "structural_inconsistencies": sum(1 for i in verified_issues if i["category"] == "structural_inconsistency"),
        "statistical_outliers": sum(1 for i in verified_issues if i["category"] == "statistical_outlier"),
        "verified_corrections": sum(1 for i in verified_issues if i["auto_fixable"] and i["corrected_value"] is not None),
        "manual_attention_items": sum(1 for i in verified_issues if i["manual_verification_required"]),
    }

    if counts["total_issues"] == 0:
        quality_assessment = "Clean — No data quality, structural, or statistical anomalies detected."
    elif counts["missing_values"] == 0 and counts["duplicate_records"] == 0 and counts["structural_inconsistencies"] == 0 and counts["verified_corrections"] > 0 and counts["manual_attention_items"] == 0:
        quality_assessment = "Minor Formatting Issues — Deterministic corrections are ready for approval."
    elif counts["total_issues"] <= 5 and counts["manual_attention_items"] <= 3:
        quality_assessment = "Moderate Issues — Review suggested corrections and verify flagged entries."
    else:
        quality_assessment = "Significant Data Quality Issues — Manual review and cleanup recommended."

    det_summary = (
        f"Independently verified {len(verified_issues)} finding(s) against original spreadsheet cells "
        f"({removed_duplicates} duplicate finding(s) merged, {challenged_claims} unsupported claim(s) adjusted). "
        f"Confirmed {counts['verified_corrections']} deterministic correction(s) and "
        f"{counts['manual_attention_items']} item(s) requiring manual verification."
    )
    ai = await _invoke_gemini_spreadsheet_agent(
        agent_name="Independent Verification & Reporting Agent",
        responsibility="Cross-check Agents 1–3 against original data, remove unsupported/duplicate claims, and consolidate final quality assessment.",
        facts={
            "overview": overview,
            "summary_counts": counts,
            "quality_assessment": quality_assessment,
            "stats_summary": stats_summary,
            "prior_agents": [{"name": a["name"], "assessment": a["assessment"], "issue_count": a["issue_count"]} for a in prior_agents],
        },
    )

    verifier_agent = {
        "agent_key": "independent_verification",
        "name": "Independent Verification & Reporting Agent",
        "engine": "gemini" if ai else "deterministic_fallback",
        "assessment": ai["assessment"] if ai else quality_assessment,
        "summary": ai["summary"] if ai else det_summary,
        "issue_count": len(verified_issues),
        "notes": ai["notes"] if ai else [],
    }
    return verifier_agent, verified_issues, counts, quality_assessment


async def run_spreadsheet_four_agent_analysis(dataset: dict[str, Any]) -> dict[str, Any]:
    """Execute the 4-agent Spreadsheet Analytics workflow sequentially over an uploaded dataset."""
    workbook = dataset.get("workbook_data") or {}
    file_meta = {
        "file_name": dataset["file_name"],
        "file_format": dataset["file_format"],
        "file_size_bytes": dataset["file_size_bytes"],
        "total_rows": dataset["total_rows"],
        "total_columns": dataset["total_columns"],
        "sheet_names": dataset["sheet_names"],
    }

    agent1, overview, struct_issues = await _run_agent_1_structure(workbook, file_meta)
    agent2, quality_issues = await _run_agent_2_quality(workbook, overview)
    agent3, stat_issues, stats_summary = await _run_agent_3_statistics(workbook, overview)
    agent4, verified_issues, summary_counts, quality_assessment = await _run_agent_4_verification(
        workbook=workbook,
        overview=overview,
        prior_agents=[agent1, agent2, agent3],
        candidate_issues=[*struct_issues, *quality_issues, *stat_issues],
        stats_summary=stats_summary,
    )

    all_agents = [agent1, agent2, agent3, agent4]
    engines = {a["engine"] for a in all_agents}
    if engines == {"gemini"}:
        engine_mode = "gemini"
    elif engines == {"deterministic_fallback"}:
        engine_mode = "deterministic_fallback"
    else:
        engine_mode = "mixed"

    return {
        "dataset_id": dataset["id"],
        "file_name": dataset["file_name"],
        "engine_mode": engine_mode,
        "quality_assessment": quality_assessment,
        "dataset_overview": {**overview, "statistical_summary": stats_summary},
        "summary_counts": summary_counts,
        "issues": verified_issues,
        "agent_findings": all_agents,
    }
