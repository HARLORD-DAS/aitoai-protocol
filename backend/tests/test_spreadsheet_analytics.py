import io
import openpyxl
import pytest
import xlrd
from fastapi.testclient import TestClient

from app.api import auth as api_auth
from app.main import app
from app.spreadsheet import parser as sp_parser
from app.spreadsheet import store as sp_store


@pytest.fixture(autouse=True)
def _isolated_spreadsheet_env(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "none")
    sp_store._FALLBACK_DATASETS.clear()
    sp_store._FALLBACK_FILES.clear()
    sp_store._FALLBACK_REPORTS.clear()
    sp_store._FALLBACK_CORRECTIONS.clear()


def _mock_user(user_id: str = "user-alpha", email: str = "analyst@nib.in"):
    async def _fake():
        return {"id": user_id, "email": email, "access_token": ""}

    app.dependency_overrides[api_auth.require_authenticated_user] = _fake


def _build_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.append(["Record_ID", "Customer", "Amount", "Mode", "Tx_Date"])
    ws.append(["R1", "Arjun Nair", "₹1,250.00", " neft ", "2026/12/15"])
    ws.append(["R2", "Meena Krishnan", 2400, "NEFT", "2026-12-16"])
    ws.append(["R3", "Suresh Kumar", 2600, "NEFT", "2026-12-17"])
    ws.append(["R4", "Ananya Pillai", 2500, "neft", "03/04/2026"])
    ws.append(["R5", "Karthik Raj", None, "NEFT", "2026-12-18"])
    ws.append(["R2", "Meena Krishnan", 2400, "NEFT", "2026-12-16"])  # exact duplicate of R2
    ws.append(["R6", "Rahul Menon", 950000, "NEFT", "2026-12-19"])  # statistical outlier
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_spreadsheet_endpoints_require_auth_and_reject_invalid_files():
    app.dependency_overrides.clear()
    client = TestClient(app)

    assert client.get("/spreadsheet/datasets").status_code == 401
    assert client.post("/spreadsheet/upload", files={"file": ("a.csv", b"a,b\n1,2", "text/csv")}).status_code == 401

    _mock_user()
    # Unsupported format
    bad_ext = client.post("/spreadsheet/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert bad_ext.status_code == 400

    # Corrupted xlsx
    bad_xlsx = client.post("/spreadsheet/upload", files={"file": ("broken.xlsx", b"not-a-zip", "application/octet-stream")})
    assert bad_xlsx.status_code == 400

    # Empty file
    empty_csv = client.post("/spreadsheet/upload", files={"file": ("empty.csv", b"", "text/csv")})
    assert empty_csv.status_code == 400

    app.dependency_overrides.clear()


def test_xlsx_upload_preview_manual_analysis_corrections_downloads_and_history():
    _mock_user("user-alpha")
    client = TestClient(app)

    xlsx_bytes = _build_xlsx_bytes()
    up = client.post(
        "/spreadsheet/upload",
        files={"file": ("nib_records.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up.status_code == 200
    ds = up.json()
    assert ds["file_name"] == "nib_records.xlsx"
    assert ds["file_format"] == "xlsx"
    assert ds["analysis_status"] == "uploaded"  # Never auto-analyzed on upload
    assert ds["total_rows"] == 7
    assert ds["total_columns"] == 5
    assert ds["preview_data"]["sheets"][0]["headers"] == ["Record_ID", "Customer", "Amount", "Mode", "Tx_Date"]

    ds_id = ds["id"]

    # Manual Start Analysis
    an = client.post(f"/spreadsheet/datasets/{ds_id}/analyze")
    assert an.status_code == 200
    report = an.json()
    assert len(report["agent_findings"]) == 4
    assert [a["agent_key"] for a in report["agent_findings"]] == [
        "data_structure",
        "data_quality",
        "statistical_anomaly",
        "independent_verification",
    ]
    counts = report["summary_counts"]
    assert counts["missing_values"] >= 1
    assert counts["duplicate_records"] >= 1
    assert counts["invalid_entries"] >= 3  # formatted currency, casing, ISO date, ambiguous date
    assert counts["statistical_outliers"] >= 1

    issues = report["issues"]
    # Missing value & statistical outlier must require manual verification and NOT guess corrected_value
    missing_issue = next(i for i in issues if i["category"] == "missing_value")
    assert missing_issue["manual_verification_required"] is True
    assert missing_issue["corrected_value"] is None

    outlier_issue = next(i for i in issues if i["category"] == "statistical_outlier")
    assert outlier_issue["manual_verification_required"] is True
    assert outlier_issue["corrected_value"] is None

    # Unambiguous currency string ₹1,250.00 -> 1250
    num_fix = next(i for i in issues if i["issue_type"] == "Formatted Numeric String")
    assert num_fix["auto_fixable"] is True
    assert num_fix["corrected_value"] == 1250
    assert num_fix["row_number"] == 2
    assert num_fix["column_name"] == "Amount"

    # Unambiguous date 2026/12/15 -> 2026-12-15
    date_fix = next(i for i in issues if i["issue_type"] == "Inconsistent Date Format")
    assert date_fix["corrected_value"] == "2026-12-15"

    # Ambiguous date 03/04/2026 -> requires manual verification
    ambig_date = next(i for i in issues if i["issue_type"] == "Ambiguous Date Format")
    assert ambig_date["manual_verification_required"] is True
    assert ambig_date["corrected_value"] is None

    report_id = report["id"]

    # Approve ONLY num_fix; leave date_fix pending/unapproved to verify untouched preservation!
    corr_resp = client.post(
        f"/spreadsheet/reports/{report_id}/corrections",
        json={"decisions": [{"issue_id": num_fix["id"], "status": "approved"}]},
    )
    assert corr_resp.status_code == 200
    assert len(corr_resp.json()["correction_history"]) == 1
    assert corr_resp.json()["correction_history"][0]["approved_count"] == 1

    # Download original -> untouched
    orig_dl = client.get(f"/spreadsheet/datasets/{ds_id}/download-original")
    assert orig_dl.status_code == 200
    assert orig_dl.content == xlsx_bytes

    # Download corrected -> ONLY approved cell modified, unapproved cell retained as original
    corr_dl = client.get(f"/spreadsheet/reports/{report_id}/download-corrected")
    assert corr_dl.status_code == 200
    wb_corr = openpyxl.load_workbook(io.BytesIO(corr_dl.content), data_only=True)
    ws_corr = wb_corr["Transactions"]
    assert ws_corr.cell(row=2, column=3).value == 1250  # Approved Amount fix applied
    assert ws_corr.cell(row=2, column=5).value == "2026/12/15"  # Unapproved Date stayed original
    wb_corr.close()

    # Download HTML analysis report
    rep_dl = client.get(f"/spreadsheet/reports/{report_id}/download-report")
    assert rep_dl.status_code == 200
    assert "NATIONAL INDIAN BANK" in rep_dl.text
    assert "nib_records.xlsx" in rep_dl.text

    # Reopen via history & enforce cross-user isolation
    hist = client.get("/spreadsheet/datasets").json()
    assert len(hist) == 1
    assert hist[0]["latest_report_id"] == report_id

    _mock_user("user-beta", "other@nib.in")
    assert client.get("/spreadsheet/datasets").json() == []
    assert client.get(f"/spreadsheet/reports/{report_id}").status_code == 404
    assert client.delete(f"/spreadsheet/datasets/{ds_id}").status_code == 404

    # Authorized deletion by owner
    _mock_user("user-alpha")
    assert client.delete(f"/spreadsheet/datasets/{ds_id}").status_code == 200
    assert client.get("/spreadsheet/datasets").json() == []

    app.dependency_overrides.clear()


def test_csv_upload_and_xls_parser_support(monkeypatch):
    _mock_user("user-csv")
    client = TestClient(app)

    csv_payload = (
        "Account,Balance,Channel,Date\n"
        "A101,5000,UPI,2026-12-01\n"
        "A102,\"12,500\", upi ,2026-12-02\n"
        "A103,N/A,UPI,2026-12-03\n"
    ).encode("utf-8")
    up_csv = client.post("/spreadsheet/upload", files={"file": ("ledger.csv", csv_payload, "text/csv")})
    assert up_csv.status_code == 200
    ds = up_csv.json()
    an = client.post(f"/spreadsheet/datasets/{ds['id']}/analyze")
    assert an.status_code == 200
    rep = an.json()
    assert rep["summary_counts"]["total_issues"] >= 2

    # Approve all auto_fixable and verify CSV export preserves structure
    auto_decisions = [
        {"issue_id": i["id"], "status": "approved"}
        for i in rep["issues"]
        if i["auto_fixable"]
    ]
    client.post(f"/spreadsheet/reports/{rep['id']}/corrections", json={"decisions": auto_decisions})
    dl = client.get(f"/spreadsheet/reports/{rep['id']}/download-corrected")
    assert dl.status_code == 200
    assert "12500" in dl.text

    # Verify .xls parsing path using a mocked xlrd book structure
    class _FakeCell:
        def __init__(self, value, ctype=xlrd.XL_CELL_TEXT):
            self.value = value
            self.ctype = ctype

    class _FakeSheet:
        name = "LegacySheet"
        nrows = 3
        ncols = 2
        _grid = [
            [_FakeCell("ID"), _FakeCell("Amount")],
            [_FakeCell("X1"), _FakeCell(100.0, xlrd.XL_CELL_NUMBER)],
            [_FakeCell("X2"), _FakeCell(200.0, xlrd.XL_CELL_NUMBER)],
        ]

        def cell_value(self, r, c):
            return self._grid[r][c].value

        def cell(self, r, c):
            return self._grid[r][c]

    class _FakeBook:
        nsheets = 1
        datemode = 0

        def sheet_by_index(self, idx):
            return _FakeSheet()

    monkeypatch.setattr(sp_parser.xlrd, "open_workbook", lambda **kwargs: _FakeBook())
    up_xls = client.post(
        "/spreadsheet/upload",
        files={"file": ("legacy.xls", b"D0CF11E0A1B11AE1", "application/vnd.ms-excel")},
    )
    assert up_xls.status_code == 200
    assert up_xls.json()["file_format"] == "xls"
    assert up_xls.json()["sheet_names"] == ["LegacySheet"]

    app.dependency_overrides.clear()
