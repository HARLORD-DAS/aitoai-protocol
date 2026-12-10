import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Any
import httpx

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiAdapterError(Exception):
    """Structured error raised when a Gemini API call or JSON parse fails."""

    def __init__(self, message: str, status_code: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


def parse_json_response(raw_text: str) -> dict[str, Any]:
    """Parse JSON from a model response, stripping markdown code fences if present."""
    if not raw_text or not isinstance(raw_text, str):
        raise GeminiAdapterError("Empty response text from Gemini.")

    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as exc:
                raise GeminiAdapterError(f"Invalid JSON returned by Gemini: {exc.msg}") from exc
        else:
            raise GeminiAdapterError("Gemini response did not contain a valid JSON object.")

    if not isinstance(parsed, dict):
        raise GeminiAdapterError("Gemini response JSON must be an object.")
    return parsed


def _extract_candidate_text(payload: dict[str, Any]) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        block_reason = payload.get("promptFeedback", {}).get("blockReason")
        if block_reason:
            raise GeminiAdapterError(f"Gemini blocked the prompt: {block_reason}")
        raise GeminiAdapterError("Gemini returned no candidates.")

    parts = candidates[0].get("content", {}).get("parts") or []
    texts = [part.get("text", "") for part in parts if isinstance(part, dict) and part.get("text")]
    combined = "\n".join(texts).strip()
    if not combined:
        raise GeminiAdapterError("Gemini candidate contained no text parts.")
    return combined


async def test_gemini_connection(api_key: str, model: str, timeout: float = 10.0) -> dict[str, Any]:
    """Perform a live HTTP check against the Gemini model metadata endpoint."""
    tested_at = datetime.now(timezone.utc).isoformat()
    if not api_key:
        return {
            "connected": False,
            "status": "not_configured",
            "model": model,
            "tested_at": tested_at,
            "error": "GEMINI_API_KEY is not configured.",
        }

    url = f"{GEMINI_API_BASE}/models/{model}"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(url, params={"key": api_key})
        if resp.status_code == 200:
            data = resp.json()
            return {
                "connected": True,
                "status": "connected",
                "model": model,
                "display_name": data.get("displayName", model),
                "tested_at": tested_at,
                "error": None,
            }
        detail = _safe_error_message(resp)
        return {
            "connected": False,
            "status": "error",
            "model": model,
            "http_status": resp.status_code,
            "tested_at": tested_at,
            "error": detail,
        }
    except httpx.TimeoutException:
        return {
            "connected": False,
            "status": "error",
            "model": model,
            "tested_at": tested_at,
            "error": f"Connection timed out after {timeout}s.",
        }
    except Exception as exc:
        return {
            "connected": False,
            "status": "error",
            "model": model,
            "tested_at": tested_at,
            "error": str(exc),
        }


def _safe_error_message(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        err = data.get("error", {})
        if isinstance(err, dict) and err.get("message"):
            return f"HTTP {resp.status_code}: {err['message']}"
    except Exception:
        pass
    return f"HTTP {resp.status_code}: {resp.text[:240]}"


async def generate_structured_json(
    *,
    prompt: str,
    system_instruction: str,
    api_key: str,
    model: str,
    timeout: float = 20.0,
    max_retries: int = 2,
) -> dict[str, Any]:
    """Call Gemini generateContent and parse a structured JSON object with retries."""
    if not api_key:
        raise GeminiAdapterError("GEMINI_API_KEY is not configured.")

    url = f"{GEMINI_API_BASE}/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    last_error: GeminiAdapterError | None = None
    attempts = max(1, max_retries + 1)

    for attempt in range(attempts):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, params={"key": api_key}, json=body)

            if resp.status_code == 200:
                raw_text = _extract_candidate_text(resp.json())
                return parse_json_response(raw_text)

            retryable = resp.status_code in (429, 500, 502, 503, 504)
            last_error = GeminiAdapterError(
                _safe_error_message(resp),
                status_code=resp.status_code,
                retryable=retryable,
            )
            if not retryable or attempt >= attempts - 1:
                raise last_error
        except GeminiAdapterError as exc:
            last_error = exc
            if not exc.retryable or attempt >= attempts - 1:
                raise
        except httpx.TimeoutException as exc:
            last_error = GeminiAdapterError(
                f"Gemini request timed out after {timeout}s.", retryable=True
            )
            if attempt >= attempts - 1:
                raise last_error from exc
        except httpx.HTTPError as exc:
            last_error = GeminiAdapterError(f"Gemini HTTP error: {exc}", retryable=True)
            if attempt >= attempts - 1:
                raise last_error from exc

        await asyncio.sleep(min(2.0, 0.5 * (2**attempt)))

    raise last_error or GeminiAdapterError("Gemini request failed.")
