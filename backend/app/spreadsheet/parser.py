"""Real file parser for .xlsx, .xls, and .csv spreadsheets."""
from __future__ import annotations

import csv
import datetime as dt
import io
from pathlib import Path
from typing import Any

import openpyxl
import xlrd

ALLOWED_EXTENSIONS = {"xlsx", "xls", "csv"}
MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
PREVIEW_ROW_LIMIT = 50


class SpreadsheetParseError(ValueError):
    """Raised when an uploaded spreadsheet is invalid, unsupported, or corrupted."""


def _serialize_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        # Normalize whole floats from Excel if safe, keep floats intact
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    if isinstance(value, dt.datetime):
        if value.hour == 0 and value.minute == 0 and value.second == 0:
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    text = str(value)
    return text if text != "" else None


def _normalize_headers(raw_headers: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
    headers: list[str] = []
    header_notes: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    for idx, raw in enumerate(raw_headers, start=1):
        raw_str = "" if raw is None else str(raw)
        trimmed = raw_str.strip()
        if not trimmed:
            col_name = f"Column_{idx}"
            header_notes.append({"col_index": idx, "issue": "blank_header", "raw": raw_str, "assigned": col_name})
        else:
            if raw_str != trimmed:
                header_notes.append({"col_index": idx, "issue": "whitespace_header", "raw": raw_str, "assigned": trimmed})
            col_name = trimmed

        lower_key = col_name.lower()
        if lower_key in seen:
            seen[lower_key] += 1
            deduped = f"{col_name}_{seen[lower_key]}"
            header_notes.append({"col_index": idx, "issue": "duplicate_header", "raw": col_name, "assigned": deduped})
            headers.append(deduped)
        else:
            seen[lower_key] = 1
            headers.append(col_name)
    return headers, header_notes


def _parse_csv(content: bytes) -> dict[str, Any]:
    text: str | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise SpreadsheetParseError("Unable to decode CSV file as UTF-8 or Latin-1.")

    sample = text[:4096]
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows = [row for row in reader]
    if not all_rows:
        raise SpreadsheetParseError("The uploaded CSV file is empty.")

    raw_headers = all_rows[0]
    headers, header_notes = _normalize_headers(raw_headers)
    col_count = len(headers)

    rows_data: list[dict[str, Any]] = []
    ragged_rows: list[dict[str, Any]] = []
    for row_idx, raw_row in enumerate(all_rows[1:], start=2):
        if len(raw_row) != col_count:
            ragged_rows.append({"row_number": row_idx, "expected_cols": col_count, "actual_cols": len(raw_row)})
        cells = []
        for c_idx in range(col_count):
            val = raw_row[c_idx] if c_idx < len(raw_row) else None
            cells.append(_serialize_cell(val))
        rows_data.append({"row_number": row_idx, "values": cells, "raw_cell_count": len(raw_row)})

    return {
        "delimiter": delimiter,
        "sheets": [
            {
                "sheet_name": "Sheet1",
                "headers": headers,
                "raw_headers": ["" if h is None else str(h) for h in raw_headers],
                "header_notes": header_notes,
                "ragged_rows": ragged_rows,
                "rows": rows_data,
                "row_count": len(rows_data),
                "column_count": col_count,
            }
        ],
    }


def _parse_xlsx(content: bytes) -> dict[str, Any]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except Exception as exc:
        raise SpreadsheetParseError(f"Invalid or corrupted .xlsx file: {exc}") from exc

    sheets: list[dict[str, Any]] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            raw_rows = [list(r) for r in ws.iter_rows(values_only=True)]
            if not raw_rows:
                sheets.append({
                    "sheet_name": sheet_name,
                    "headers": [],
                    "raw_headers": [],
                    "header_notes": [],
                    "ragged_rows": [],
                    "rows": [],
                    "row_count": 0,
                    "column_count": 0,
                })
                continue

            raw_headers = raw_rows[0]
            headers, header_notes = _normalize_headers(raw_headers)
            col_count = len(headers)
            rows_data: list[dict[str, Any]] = []
            for row_idx, raw_row in enumerate(raw_rows[1:], start=2):
                cells = [_serialize_cell(raw_row[c] if c < len(raw_row) else None) for c in range(col_count)]
                rows_data.append({"row_number": row_idx, "values": cells, "raw_cell_count": len(raw_row)})

            sheets.append({
                "sheet_name": sheet_name,
                "headers": headers,
                "raw_headers": ["" if h is None else str(h) for h in raw_headers],
                "header_notes": header_notes,
                "ragged_rows": [],
                "rows": rows_data,
                "row_count": len(rows_data),
                "column_count": col_count,
            })
    finally:
        wb.close()

    if not sheets or all(s["column_count"] == 0 and s["row_count"] == 0 for s in sheets):
        raise SpreadsheetParseError("The uploaded Excel workbook contains no readable data.")

    return {"sheets": sheets}


def _parse_xls(content: bytes) -> dict[str, Any]:
    try:
        book = xlrd.open_workbook(file_contents=content)
    except Exception as exc:
        raise SpreadsheetParseError(f"Invalid or corrupted .xls file: {exc}") from exc

    sheets: list[dict[str, Any]] = []
    for sheet_idx in range(book.nsheets):
        sh = book.sheet_by_index(sheet_idx)
        if sh.nrows == 0:
            sheets.append({
                "sheet_name": sh.name,
                "headers": [],
                "raw_headers": [],
                "header_notes": [],
                "ragged_rows": [],
                "rows": [],
                "row_count": 0,
                "column_count": 0,
            })
            continue

        raw_headers = [sh.cell_value(0, c) for c in range(sh.ncols)]
        headers, header_notes = _normalize_headers(raw_headers)
        rows_data: list[dict[str, Any]] = []
        for r in range(1, sh.nrows):
            cells: list[Any] = []
            for c in range(sh.ncols):
                cell = sh.cell(r, c)
                val = cell.value
                if cell.ctype == xlrd.XL_CELL_DATE:
                    try:
                        tup = xlrd.xldate_as_tuple(val, book.datemode)
                        val = dt.datetime(*tup)
                    except Exception:
                        pass
                elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                    val = bool(val)
                elif cell.ctype == xlrd.XL_CELL_EMPTY:
                    val = None
                cells.append(_serialize_cell(val))
            rows_data.append({"row_number": r + 1, "values": cells, "raw_cell_count": sh.ncols})

        sheets.append({
            "sheet_name": sh.name,
            "headers": headers,
            "raw_headers": ["" if h is None else str(h) for h in raw_headers],
            "header_notes": header_notes,
            "ragged_rows": [],
            "rows": rows_data,
            "row_count": len(rows_data),
            "column_count": sh.ncols,
        })

    if not sheets or all(s["column_count"] == 0 and s["row_count"] == 0 for s in sheets):
        raise SpreadsheetParseError("The uploaded .xls workbook contains no readable data.")

    return {"sheets": sheets}


def parse_spreadsheet(filename: str, content: bytes) -> dict[str, Any]:
    """Validate and parse an uploaded .xlsx, .xls, or .csv file into structured sheets + preview."""
    if not filename:
        raise SpreadsheetParseError("Missing filename.")
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise SpreadsheetParseError("Unsupported file format. Only .xlsx, .xls, and .csv files are supported.")
    if not content:
        raise SpreadsheetParseError("Uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise SpreadsheetParseError("Uploaded file exceeds the 15 MB limit.")

    if ext == "csv":
        parsed = _parse_csv(content)
    elif ext == "xlsx":
        parsed = _parse_xlsx(content)
    else:
        parsed = _parse_xls(content)

    sheets = parsed["sheets"]
    sheet_names = [s["sheet_name"] for s in sheets]
    total_rows = sum(s["row_count"] for s in sheets)
    total_columns = max((s["column_count"] for s in sheets), default=0)

    preview_sheets = [
        {
            "sheet_name": s["sheet_name"],
            "headers": s["headers"],
            "row_count": s["row_count"],
            "column_count": s["column_count"],
            "rows": s["rows"][:PREVIEW_ROW_LIMIT],
            "truncated": s["row_count"] > PREVIEW_ROW_LIMIT,
        }
        for s in sheets
    ]

    return {
        "file_name": Path(filename).name,
        "file_format": ext,
        "file_size_bytes": len(content),
        "sheet_names": sheet_names,
        "total_rows": total_rows,
        "total_columns": total_columns,
        "preview_data": {"sheets": preview_sheets, "preview_limit": PREVIEW_ROW_LIMIT},
        "workbook_data": parsed,
    }
