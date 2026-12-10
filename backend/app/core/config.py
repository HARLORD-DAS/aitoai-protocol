import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BACKEND_ROOT = Path(__file__).resolve().parents[2]
APP_ENV = os.getenv("APP_ENV", "development")
CORS_ORIGINS = [
    x.strip()
    for x in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if x.strip()
]


def get_llm_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()


def get_llm_model() -> str:
    return (os.getenv("GEMINI_MODEL") or os.getenv("LLM_MODEL") or "gemini-2.5-flash").strip()


def get_llm_provider() -> str:
    raw = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if raw and raw != "none":
        return raw
    return "gemini" if get_llm_api_key() else "none"


def get_llm_timeout() -> float:
    try:
        return max(1.0, float(os.getenv("LLM_TIMEOUT_SECONDS", "20")))
    except ValueError:
        return 20.0


def get_llm_max_retries() -> int:
    try:
        return max(0, min(5, int(os.getenv("LLM_MAX_RETRIES", "2"))))
    except ValueError:
        return 2


def get_ml_model_dir() -> Path:
    raw = os.getenv("ML_MODEL_DIR", "models").strip() or "models"
    path = Path(raw)
    if not path.is_absolute():
        path = BACKEND_ROOT / path
    return path


def get_supabase_config() -> dict:
    url = (os.getenv("SUPABASE_URL") or "").strip()
    service_key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    anon_key = (os.getenv("SUPABASE_ANON_KEY") or "").strip()
    default_user_id = (os.getenv("SUPABASE_DEFAULT_USER_ID") or "").strip() or None
    return {
        "url": url,
        "service_role_key": service_key,
        "anon_key": anon_key,
        "default_user_id": default_user_id,
        "configured": bool(url and service_key),
    }
