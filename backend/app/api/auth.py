"""Supabase JWT authentication dependency for FastAPI routes."""
import httpx
from fastapi import Header, HTTPException

from app.core.config import get_supabase_config


async def require_authenticated_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in is required.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Sign in is required.")

    config = get_supabase_config()
    if not config["url"] or not config["anon_key"]:
        raise HTTPException(status_code=503, detail="Supabase authentication is not configured on the backend.")

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.get(
                f"{config['url'].rstrip('/')}/auth/v1/user",
                headers={"apikey": config["anon_key"], "Authorization": f"Bearer {token}"},
            )
        if response.status_code != 200:
            raise HTTPException(
                status_code=401,
                detail="Your session is invalid or has expired. Please sign in again.",
            )
        user_payload = response.json()
        if not isinstance(user_payload, dict) or not user_payload.get("id"):
            raise HTTPException(status_code=401, detail="Invalid authentication session.")
        user_payload["access_token"] = token
        return user_payload
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Authentication service is temporarily unavailable.") from exc
