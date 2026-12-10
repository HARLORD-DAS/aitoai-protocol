from datetime import datetime, timezone
from typing import Any

from app.core.config import get_supabase_config

_LAST_DB_TEST: dict[str, Any] | None = None


def get_client():
    cfg = get_supabase_config()
    if not cfg["configured"]:
        return None
    from supabase import create_client

    return create_client(cfg["url"], cfg["service_role_key"])


def test_supabase_connection() -> dict[str, Any]:
    """Perform a live select check on the agents table to verify Supabase connectivity."""
    global _LAST_DB_TEST
    cfg = get_supabase_config()
    tested_at = datetime.now(timezone.utc).isoformat()
    if not cfg["configured"]:
        _LAST_DB_TEST = {
            "connected": False,
            "status": "not_configured",
            "tested_at": tested_at,
            "error": "SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is not configured.",
        }
        return _LAST_DB_TEST

    try:
        client = get_client()
        client.table("agents").select("id").limit(1).execute()
        _LAST_DB_TEST = {
            "connected": True,
            "status": "connected",
            "tested_at": tested_at,
            "error": None,
        }
    except Exception as exc:
        _LAST_DB_TEST = {
            "connected": False,
            "status": "error",
            "tested_at": tested_at,
            "error": str(exc),
        }
    return _LAST_DB_TEST


def get_supabase_status(test_connection: bool = False) -> dict[str, Any]:
    cfg = get_supabase_config()
    if test_connection:
        test_supabase_connection()

    configured = cfg["configured"]
    verified = bool(_LAST_DB_TEST and _LAST_DB_TEST.get("connected"))
    return {
        "configured": configured,
        "mode": "supabase" if configured else "local-demo",
        "connection_tested": _LAST_DB_TEST is not None,
        "connection_verified": verified,
        "last_test": _LAST_DB_TEST,
    }
