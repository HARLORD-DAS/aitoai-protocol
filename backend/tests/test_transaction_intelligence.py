import pytest
from fastapi.testclient import TestClient

from app.adapters.gemini_adapter import GeminiAdapterError
from app.agents import common as agent_common
from app.api import auth as api_auth
from app.main import app
from app.services import banking_store


@pytest.fixture(autouse=True)
def _isolated_offline_env(monkeypatch):
    """Default to offline deterministic fixture mode unless a test mocks Supabase or Gemini."""
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "none")
    banking_store._FALLBACK_REPORTS.clear()
    banking_store._FALLBACK_HISTORY.clear()


def _mock_auth_user(monkeypatch, user_id: str = "user-alpha", email: str = "analyst@demo.in"):
    async def _fake_dep():
        return {"id": user_id, "email": email, "access_token": ""}

    app.dependency_overrides[api_auth.require_authenticated_user] = _fake_dep


def test_transaction_endpoints_require_authentication(monkeypatch):
    app.dependency_overrides.clear()
    client = TestClient(app)

    assert client.get("/transactions/ranges").status_code == 401
    assert client.get("/transactions/ranges/1-2").status_code == 401
    assert client.post("/transactions/DEMO-TXN-01-1/validate").status_code == 401
    assert client.get("/transactions/history").status_code == 401

    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "dummy-anon-key")

    class _ExpiredResp:
        status_code = 401

        def json(self):
            return {"message": "JWT expired"}

    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, *args, **kwargs):
            return _ExpiredResp()

    monkeypatch.setattr(api_auth.httpx, "AsyncClient", _FakeAsyncClient)
    expired = client.get("/transactions/ranges", headers={"Authorization": "Bearer expired-token"})
    assert expired.status_code == 401
    assert "expired" in expired.json()["detail"].lower()


def test_all_19_ranges_and_combined_payment_modes(monkeypatch):
    _mock_auth_user(monkeypatch)
    client = TestClient(app)

    ranges_resp = client.get("/transactions/ranges")
    assert ranges_resp.status_code == 200
    ranges = ranges_resp.json()
    assert len(ranges) == 19
    assert ranges[0]["label"] == "₹1–2 lakh"
    assert ranges[-1]["label"] == "₹19–20 lakh"
    assert all(r["transaction_count"] >= 2 for r in ranges)

    # Combined table in range 1-2 contains UPI, RTGS, IMPS together
    band1 = client.get("/transactions/ranges/1-2").json()
    modes = {t["payment_mode"] for t in band1}
    assert {"UPI", "RTGS", "IMPS"}.issubset(modes)

    # Input validation on range & transaction ids
    assert client.get("/transactions/ranges/bad-id").status_code == 400
    assert client.get("/transactions/ranges/20-21").status_code == 404
    assert client.post("/transactions/bad$id/validate").status_code == 400
    assert client.post("/transactions/DOES-NOT-EXIST/validate").status_code == 404


def test_payment_limit_rules_missing_bank_info_and_high_amount_not_fraud(monkeypatch):
    _mock_auth_user(monkeypatch)
    client = TestClient(app)

    # 1. UPI P2P exceeding ₹1L -> exceeds_limit, NEEDS REVIEW (NOT automatically fraud)
    r_upi_p2p = client.post("/transactions/DEMO-TXN-01-1/validate").json()
    assert r_upi_p2p["payment_limit"]["status"] == "exceeds_limit"
    assert r_upi_p2p["payment_limit"]["applicable_max"] == 100000.0
    assert r_upi_p2p["outcome"] == "NEEDS REVIEW"
    assert len(r_upi_p2p["agents"]) == 4

    # 2. UPI P2M verified eligible hospital category -> within_limit, CLEAR
    r_upi_p2m = client.post("/transactions/DEMO-TXN-01-2/validate").json()
    assert r_upi_p2m["payment_limit"]["status"] == "within_limit"
    assert r_upi_p2m["payment_limit"]["applicable_max"] == 500000.0
    assert r_upi_p2m["outcome"] == "CLEAR"

    # 3. UPI P2M unverified merchant > ₹1L -> exceeds_limit, NEEDS REVIEW
    r_upi_unverified = client.post("/transactions/DEMO-TXN-02-1/validate").json()
    assert r_upi_unverified["payment_limit"]["status"] == "exceeds_limit"
    assert r_upi_unverified["payment_limit"]["applicable_max"] == 100000.0
    assert r_upi_unverified["outcome"] == "NEEDS REVIEW"

    # 4. RTGS below ₹2L RBI minimum -> below_minimum, NEEDS REVIEW
    r_rtgs_min = client.post("/transactions/DEMO-TXN-01-3/validate").json()
    assert r_rtgs_min["payment_limit"]["status"] == "below_minimum"
    assert r_rtgs_min["payment_limit"]["applicable_min"] == 200000.0
    assert r_rtgs_min["outcome"] == "NEEDS REVIEW"

    # 5. NEFT with missing bank limit -> cannot_verify, NEEDS REVIEW
    r_neft_missing = client.post("/transactions/DEMO-TXN-03-1/validate").json()
    assert r_neft_missing["payment_limit"]["status"] == "cannot_verify"
    assert r_neft_missing["payment_limit"]["applicable_max"] is None
    assert r_neft_missing["outcome"] == "NEEDS REVIEW"

    # 6. Net Banking with missing underlying rail -> cannot_verify, NEEDS REVIEW
    r_nb_missing = client.post("/transactions/DEMO-TXN-04-2/validate").json()
    assert r_nb_missing["payment_limit"]["status"] == "cannot_verify"
    assert "Unknown" in r_nb_missing["payment_limit"]["underlying_rail"]
    assert r_nb_missing["outcome"] == "NEEDS REVIEW"

    # 7. Account-to-Account with missing underlying rail -> cannot_verify
    r_a2a_missing = client.post("/transactions/DEMO-TXN-07-2/validate").json()
    assert r_a2a_missing["payment_limit"]["status"] == "cannot_verify"
    assert r_a2a_missing["outcome"] == "NEEDS REVIEW"

    # 8. High-value ₹19.4L RTGS with valid profile & bank limits -> CLEAR (not fraud due to high amount!)
    r_high_clean = client.post("/transactions/DEMO-TXN-19-1/validate").json()
    assert r_high_clean["payment_limit"]["status"] == "within_limit"
    assert r_high_clean["outcome"] == "CLEAR"

    # 9. Splitting & velocity spike -> POTENTIALLY SUSPICIOUS
    r_split = client.post("/transactions/DEMO-TXN-02-3/validate").json()
    assert r_split["outcome"] == "POTENTIALLY SUSPICIOUS"
    fraud_agent = next(a for a in r_split["agents"] if a["agent_key"] == "fraud_detection")
    assert any("splitting" in f["title"].lower() for f in fraud_agent["findings"])


def test_gemini_success_and_fallback_plus_history_isolation(monkeypatch):
    _mock_auth_user(monkeypatch, user_id="user-alpha")
    client = TestClient(app)

    # First run deterministic fallback (no GEMINI_API_KEY)
    fb_resp = client.post("/transactions/DEMO-TXN-06-1/validate")
    assert fb_resp.status_code == 200
    fb_data = fb_resp.json()
    assert fb_data["engine_mode"] == "deterministic_fallback"
    assert all(a["engine"] == "deterministic_fallback" for a in fb_data["agents"])
    report_id = fb_data["validation_id"]

    # History & report retrieval for user-alpha
    hist = client.get("/transactions/history").json()
    assert len(hist) == 1
    assert hist[0]["report_id"] == report_id
    assert hist[0]["transaction_code"] == "DEMO-TXN-06-1"

    saved_rep = client.get(f"/transactions/validations/{report_id}")
    assert saved_rep.status_code == 200
    assert saved_rep.json()["validation_id"] == report_id

    # Cross-user access prevention: user-beta cannot view user-alpha's report
    _mock_auth_user(monkeypatch, user_id="user-beta", email="other@demo.in")
    assert client.get("/transactions/history").json() == []
    assert client.get(f"/transactions/validations/{report_id}").status_code == 404

    # Test mocked Gemini success
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")

    async def fake_gemini(**kwargs):
        return {
            "summary": "Structured Gemini review completed using supplied facts.",
            "assessment": "Verified",
            "findings": [],
            "missing_information": [],
            "challenged_claims": [],
        }

    monkeypatch.setattr(agent_common, "generate_structured_json", fake_gemini)
    ai_resp = client.post("/transactions/DEMO-TXN-14-1/validate")
    assert ai_resp.status_code == 200
    ai_data = ai_resp.json()
    assert ai_data["engine_mode"] == "gemini"
    assert all(a["engine"] == "gemini" for a in ai_data["agents"])

    # Test Gemini failure -> transparent deterministic fallback
    async def failing_gemini(**kwargs):
        raise GeminiAdapterError("Simulated Gemini outage", status_code=503, retryable=True)

    monkeypatch.setattr(agent_common, "generate_structured_json", failing_gemini)
    outage_resp = client.post("/transactions/DEMO-TXN-15-2/validate")
    assert outage_resp.status_code == 200
    outage_data = outage_resp.json()
    assert outage_data["engine_mode"] == "deterministic_fallback"
    assert all(a["engine"] == "deterministic_fallback" for a in outage_data["agents"])
    assert "National Indian Bank" in outage_data["disclaimer"]

    app.dependency_overrides.clear()


def test_profile_all_transactions_rules_versions_and_reports_summary(monkeypatch):
    app.dependency_overrides.clear()
    client = TestClient(app)

    assert client.get("/auth/profile").status_code == 401
    assert client.get("/transactions").status_code == 401
    assert client.get("/transactions/reports-summary").status_code == 401
    assert client.get("/transactions/rules").status_code == 401

    health = client.get("/health").json()
    assert health["service"] == "National Indian Bank API"

    _mock_auth_user(monkeypatch, user_id="user-nib", email="meena.krishnan@nib.in")

    prof = client.get("/auth/profile").json()
    assert prof["email"] == "meena.krishnan@nib.in"
    assert prof["full_name"]

    all_tx = client.get("/transactions").json()
    assert len(all_tx) >= 38

    rules_resp = client.get("/transactions/rules").json()
    assert len(rules_resp["rules"]) >= 11
    assert len(rules_resp["versions"]) >= 1
    assert rules_resp["versions"][0]["version_code"] == "2026.1"

    # Run two distinct validations and verify reports summary counts
    client.post("/transactions/DEMO-TXN-01-2/validate")  # CLEAR
    client.post("/transactions/DEMO-TXN-02-3/validate")  # POTENTIALLY SUSPICIOUS
    summary = client.get("/transactions/reports-summary").json()
    assert summary["total_validations"] == 2
    assert summary["outcomes"]["CLEAR"] == 1
    assert summary["outcomes"]["POTENTIALLY SUSPICIOUS"] == 1
    assert len(summary["by_payment_mode"]) >= 1

    app.dependency_overrides.clear()
