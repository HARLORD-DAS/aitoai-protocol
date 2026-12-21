"""Spreadsheet export & detailed analysis report generator."""
from __future__ import annotations

import csv
import html
import io
from pathlib import Path
from typing import Any

import openpyxl


def build_corrected_spreadsheet(
    *,
    file_name: str,
    file_format: str,
    original_bytes: bytes | None,
    workbook_data: dict[str, Any],
    issues: list[dict[str, Any]],
) -> tuple[bytes, str, str]:
    """
    Build a corrected spreadsheet containing ONLY user-approved modifications
    while preserving original structure and untouched cells.
    """
    approved_edits: dict[tuple[str, int, str], Any] = {}
    for issue in issues:
        if issue.get("status") in {"approved", "manual_resolved"}:
            row_num = issue.get("row_number")
            col_name = issue.get("column_name")
            new_val = issue.get("corrected_value")
            if row_num and row_num > 1 and col_name and new_val is not None:
                approved_edits[(issue["sheet_name"], int(row_num), col_name)] = new_val

    stem = Path(file_name).stem

    if file_format == "csv":
        sheets = workbook_data.get("sheets") or []
        sheet = sheets[0] if sheets else {"headers": [], "rows": []}
        headers = sheet.get("headers") or []
        col_index = {h: idx for idx, h in enumerate(headers)}
        delimiter = workbook_data.get("delimiter", ",")

        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
        writer.writerow(sheet.get("raw_headers") or headers)
        sname = sheet.get("sheet_name", "Sheet1")
        for row in sheet.get("rows", []):
            rnum = row["row_number"]
            vals = list(row["values"])
            for col_name, idx in col_index.items():
                key = (sname, rnum, col_name)
                if key in approved_edits and idx < len(vals):
                    vals[idx] = approved_edits[key]
            writer.writerow(["" if v is None else v for v in vals])

        return (
            buf.getvalue().encode("utf-8-sig"),
            f"{stem}_corrected.csv",
            "text/csv",
        )

    # For .xlsx: load original workbook if bytes available to preserve formatting & sheets
    if file_format == "xlsx" and original_bytes:
        wb = openpyxl.load_workbook(io.BytesIO(original_bytes))
        try:
            for sheet in workbook_data.get("sheets", []):
                sname = sheet["sheet_name"]
                if sname not in wb.sheetnames:
                    continue
                ws = wb[sname]
                headers = sheet.get("headers") or []
                col_index = {h: idx + 1 for idx, h in enumerate(headers)}
                for (e_sheet, e_row, e_col), new_val in approved_edits.items():
                    if e_sheet == sname and e_col in col_index:
                        ws.cell(row=e_row, column=col_index[e_col], value=new_val)
            out = io.BytesIO()
            wb.save(out)
            return (
                out.getvalue(),
                f"{stem}_corrected.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        finally:
            wb.close()

    # Fallback / .xls -> produce clean .xlsx preserving all sheets, headers, and rows
    wb = openpyxl.Workbook()
    default_ws = wb.active
    sheets = workbook_data.get("sheets", [])
    for idx, sheet in enumerate(sheets):
        ws = default_ws if idx == 0 else wb.create_sheet(title=sheet["sheet_name"][:31])
        if idx == 0:
            ws.title = sheet["sheet_name"][:31]
        headers = sheet.get("headers") or []
        ws.append(sheet.get("raw_headers") or headers)
        col_index = {h: c_i for c_i, h in enumerate(headers)}
        sname = sheet["sheet_name"]
        for row in sheet.get("rows", []):
            rnum = row["row_number"]
            vals = list(row["values"])
            for col_name, c_i in col_index.items():
                key = (sname, rnum, col_name)
                if key in approved_edits and c_i < len(vals):
                    vals[c_i] = approved_edits[key]
            ws.append(vals)

    out = io.BytesIO()
    wb.save(out)
    wb.close()
    return (
        out.getvalue(),
        f"{stem}_corrected.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def build_analysis_report_html(report: dict[str, Any]) -> tuple[bytes, str]:
    """Generate a clean printable HTML report for a spreadsheet analysis run."""
    overview = report.get("dataset_overview") or {}
    counts = report.get("summary_counts") or {}
    agents = report.get("agent_findings") or []
    issues = report.get("issues") or []
    fname = html.escape(str(report.get("file_name") or "spreadsheet"))
    stem = Path(str(report.get("file_name") or "report")).stem

    agent_html = "".join(
        f"""
        <div class="agent-box">
          <h3>{idx + 1}. {html.escape(str(a.get('name')))} <span class="badge">{html.escape(str(a.get('engine')))}</span></h3>
          <p><strong>Assessment:</strong> {html.escape(str(a.get('assessment')))}</p>
          <p>{html.escape(str(a.get('summary')))}</p>
        </div>
        """
        for idx, a in enumerate(agents)
    )

    issue_rows = "".join(
        f"""
        <tr>
          <td>{html.escape(str(i.get('issue_type')))}</td>
          <td>{html.escape(str(i.get('sheet_name')))}</td>
          <td>{html.escape(str(i.get('row_number') or '—'))}</td>
          <td>{html.escape(str(i.get('column_name') or '—'))}</td>
          <td>{html.escape('' if i.get('original_value') is None else str(i.get('original_value')))}</td>
          <td>{html.escape(str(i.get('explanation')))}</td>
          <td>{html.escape('—' if i.get('corrected_value') is None else str(i.get('corrected_value')))}</td>
          <td>{html.escape(str(i.get('status', 'pending')).upper())}</td>
        </tr>
        """
        for i in issues
    )

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>NATIONAL INDIAN BANK — Spreadsheet Analysis Report ({fname})</title>
  <style>
    body {{ font-family: Arial, sans-serif; color: #0b1f3a; margin: 32px; line-height: 1.5; }}
    header {{ border-bottom: 3px solid #f96302; padding-bottom: 12px; margin-bottom: 24px; }}
    h1 {{ margin: 0 0 6px; font-size: 22px; }}
    .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 16px 0 24px; }}
    .stat {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px; background: #f8fafc; }}
    .stat strong {{ display: block; font-size: 20px; margin-top: 4px; }}
    .agent-box {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; margin-bottom: 12px; }}
    .badge {{ background: #e8f2ff; color: #102a4c; padding: 2px 8px; border-radius: 999px; font-size: 11px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 12px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 8px; text-align: left; vertical-align: top; }}
    th {{ background: #0b1f3a; color: #ffffff; }}
  </style>
</head>
<body>
  <header>
    <h1>NATIONAL INDIAN BANK — Spreadsheet Analysis Report</h1>
    <div><strong>File:</strong> {fname} | <strong>Rows:</strong> {overview.get('total_rows', 0)} | <strong>Columns:</strong> {overview.get('total_columns', 0)} | <strong>Quality Assessment:</strong> {html.escape(str(report.get('quality_assessment')))}</div>
  </header>
  <section class="grid">
    <div class="stat">Total Issues<strong>{counts.get('total_issues', 0)}</strong></div>
    <div class="stat">Missing Values<strong>{counts.get('missing_values', 0)}</strong></div>
    <div class="stat">Duplicate Records<strong>{counts.get('duplicate_records', 0)}</strong></div>
    <div class="stat">Invalid Entries<strong>{counts.get('invalid_entries', 0)}</strong></div>
    <div class="stat">Structural Issues<strong>{counts.get('structural_inconsistencies', 0)}</strong></div>
    <div class="stat">Statistical Outliers<strong>{counts.get('statistical_outliers', 0)}</strong></div>
    <div class="stat">Verified Corrections<strong>{counts.get('verified_corrections', 0)}</strong></div>
    <div class="stat">Manual Attention<strong>{counts.get('manual_attention_items', 0)}</strong></div>
  </section>
  <h2>Four-Agent Findings</h2>
  {agent_html}
  <h2>Identified Issues &amp; Corrections</h2>
  <table>
    <thead>
      <tr>
        <th>Issue Type</th><th>Sheet</th><th>Row</th><th>Column</th><th>Original Value</th><th>Explanation</th><th>Suggested Correction</th><th>Status</th>
      </tr>
    </thead>
    <tbody>
      {issue_rows or '<tr><td colspan="8">No issues identified.</td></tr>'}
    </tbody>
  </table>
</body>
</html>"""
    return doc.encode("utf-8"), f"{stem}_analysis_report.html"
