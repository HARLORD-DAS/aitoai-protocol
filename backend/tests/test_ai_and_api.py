import json
import pytest
from fastapi.testclient import TestClient

from app.adapters.gemini_adapter import GeminiAdapterError, parse_json_response
from app.main import app
from app.services import llm_service


def test_parse_json_response_handles_fences_and_invalid_json():
    fenced = '```json\n{"sender_agent_id": "a", "receiver_agent_id": "b"}\n```'
    parsed = parse_json_response(fenced)
    assert parsed["sender_agent_id"] == "a"

    with pytest.raises(GeminiAdapterError):
        parse_json_response("not valid json at all")


def test_health_and_ai_status_do_not_fake_connection(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-untested-key")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    llm_service._LAST_TEST_RESULT = None

    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["llm"]["configured"] is True
    assert body["llm"]["connection_tested"] is False
    assert body["llm"]["connection_verified"] is False
    assert body["llm"]["connection_status"] == "untested"


def test_ai_providers_and_rule_based_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "none")
    llm_service._LAST_TEST_RESULT = None

    client = TestClient(app)
    providers = client.get("/ai/providers").json()["providers"]
    assert any(p["id"] == "gemini" for p in providers)
    assert any(p["id"] == "rule_based_fallback" for p in providers)

    gen_resp = client.post(
        "/ai/generate",
        json={
            "task_description": "Send structured statistical summary and metrics over HTTP JSON with acknowledgement.",
            "use_llm": True,
        },
    )
    assert gen_resp.status_code == 200
    data = gen_resp.json()
    assert data["llm_metadata"]["used_fallback"] is True
    assert data["llm_metadata"]["provider"] == "rule_based_fallback"
    assert data["validation"]["valid"] is True
    assert data["protocol"]["communication_method"] == "http_json"
    assert data["ml_prediction"]["model_trained"] is False
    assert data["ml_prediction"]["model_status"] == "ML model not trained"


def test_ai_generate_with_mocked_gemini_and_invalid_json_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    llm_service._LAST_TEST_RESULT = None

    agents = TestClient(app).get("/agents").json()
    s_id, r_id = agents[0]["id"], agents[1]["id"]

    async def fake_gemini_success(**kwargs):
        return {
            "sender_agent_id": s_id,
            "receiver_agent_id": r_id,
            "communication_method": "http_json",
            "identified_capabilities": ["data_analysis", "report_generation"],
            "input_format": "application/json",
            "output_format": "application/json",
            "explanation": "Gemini connected the research producer to the report consumer.",
            "missing_information": ["Rate limit SLA not specified."],
            "protocol_overrides": {"timeout_seconds": 45},
        }

    monkeypatch.setattr(llm_service, "generate_structured_json", fake_gemini_success)
    client = TestClient(app)
    ok_resp = client.post(
        "/ai/generate",
        json={"task_description": "Transfer research metrics for report formatting."},
    )
    assert ok_resp.status_code == 200
    ok_data = ok_resp.json()
    assert ok_data["llm_metadata"]["used_fallback"] is False
    assert ok_data["llm_metadata"]["provider"] == "gemini"
    assert ok_data["protocol"]["timeout_seconds"] == 45
    assert ok_data["validation"]["valid"] is True

    async def fake_gemini_failure(**kwargs):
        raise GeminiAdapterError("Invalid JSON returned by Gemini")

    monkeypatch.setattr(llm_service, "generate_structured_json", fake_gemini_failure)
    fb_resp = client.post(
        "/ai/generate",
        json={"task_description": "Transfer research metrics for report formatting."},
    )
    assert fb_resp.status_code == 200
    fb_data = fb_resp.json()
    assert fb_data["llm_metadata"]["used_fallback"] is True
    assert "Invalid JSON" in fb_data["llm_metadata"]["fallback_reason"]


def test_agent_registration_legacy_generate_and_simulation():
    client = TestClient(app)
    a1 = client.post(
        "/agents",
        json={
            "name": "Test Producer Agent",
            "language": "Python",
            "framework": "FastAPI",
            "role": "producer",
            "capabilities": ["data_analysis"],
            "output_schema": {"type": "object", "properties": {"summary": {"type": "object"}}},
        },
    )
    assert a1.status_code == 200
    a1_id = a1.json()["id"]

    a2 = client.post(
        "/agents",
        json={
            "name": "Test Consumer Agent",
            "language": "JavaScript",
            "framework": "Node.js",
            "role": "consumer",
            "capabilities": ["report_generation"],
            "input_schema": {"type": "object", "properties": {"summary": {"type": "object"}}},
        },
    )
    assert a2.status_code == 200
    a2_id = a2.json()["id"]

    gen = client.post(
        "/generate",
        json={
            "sender_agent_id": a1_id,
            "receiver_agent_id": a2_id,
            "requirements": "Deliver summary payload over HTTP JSON.",
            "communication_method": "http_json",
        },
    )
    assert gen.status_code == 200
    assert gen.json()["sender_agent"]["id"] == a1_id

    agents = client.get("/agents").json()
    research = next(a for a in agents if "Research" in a["name"])
    report = next(a for a in agents if "Report" in a["name"])
    sim = client.post(
        "/simulate",
        json={"sender_agent_id": research["id"], "receiver_agent_id": report["id"]},
    )
    assert sim.status_code == 200
    assert sim.json()["status"] == "success"
    assert len(client.get("/protocols").json()) >= 1
    assert len(client.get("/logs").json()) >= 1


def test_supabase_status_unconfigured(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    client = TestClient(app)
    resp = client.get("/health?test_connections=true")
    assert resp.status_code == 200
    pers = resp.json()["persistence"]
    assert pers["configured"] is False
    assert pers["mode"] == "local-demo"
    assert pers["connection_verified"] is False


def test_supabase_status_configured_mocked(monkeypatch):
    from app.services import supabase_client

    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "dummy-service-key")

    class _DummyQuery:
        def select(self, *args, **kwargs):
            return self

        def limit(self, *args, **kwargs):
            return self

        def execute(self):
            return {"data": []}

    class _DummyClient:
        def table(self, name):
            assert name == "agents"
            return _DummyQuery()

    monkeypatch.setattr(supabase_client, "get_client", lambda: _DummyClient())
    client = TestClient(app)
    resp = client.get("/health?test_connections=true")
    assert resp.status_code == 200
    pers = resp.json()["persistence"]
    assert pers["configured"] is True
    assert pers["mode"] == "supabase"
    assert pers["connection_verified"] is True


def test_ml_endpoints_untrained_and_trained(monkeypatch, tmp_path):
    monkeypatch.setenv("ML_MODEL_DIR", str(tmp_path))
    client = TestClient(app)

    status_before = client.get("/ml/status").json()
    assert status_before["model_trained"] is False
    assert status_before["model_status"] == "ML model not trained"

    agents = client.get("/agents").json()
    s_id, r_id = agents[0]["id"], agents[1]["id"]

    pred_before = client.post(
        "/ml/predict-compatibility",
        json={"sender_agent_id": s_id, "receiver_agent_id": r_id},
    )
    assert pred_before.status_code == 200
    assert pred_before.json()["model_trained"] is False
    assert pred_before.json()["prediction_source"] == "deterministic_fallback"

    train_resp = client.post("/ml/train", json={"num_samples": 150, "epochs": 5})
    assert train_resp.status_code == 200
    train_data = train_resp.json()
    assert train_data["status"] == "trained"
    assert train_data["is_synthetic"] is True

    pred_after = client.post(
        "/ml/predict-compatibility",
        json={"sender_agent_id": s_id, "receiver_agent_id": r_id},
    )
    assert pred_after.status_code == 200
    assert pred_after.json()["model_trained"] is True
    assert pred_after.json()["prediction_source"] == "tensorflow_keras"
    assert len(client.get("/predictions").json()) >= 2
