"""Shared helpers for Gemini AI reasoning with transparent deterministic fallback."""
from __future__ import annotations

import json
import logging
from typing import Any

from app.adapters.gemini_adapter import GeminiAdapterError, generate_structured_json
from app.core.config import (
    get_llm_api_key,
    get_llm_max_retries,
    get_llm_model,
    get_llm_provider,
    get_llm_timeout,
)

logger = logging.getLogger(__name__)


def format_inr(amount: float | int | None) -> str:
    if amount is None:
        return "Not specified"
    return f"₹{amount:,.0f}"


def sanitize_findings(raw_findings: Any) -> list[dict[str, str]]:
    if not isinstance(raw_findings, list):
        return []
    cleaned: list[dict[str, str]] = []
    for item in raw_findings:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        severity = str(item.get("severity") or "medium").lower().strip()
        if severity not in {"low", "medium", "high"}:
            severity = "medium"
        if title and explanation:
            cleaned.append({"title": title, "explanation": explanation, "severity": severity})
    return cleaned


def sanitize_string_list(raw_items: Any) -> list[str]:
    if not isinstance(raw_items, list):
        return []
    return [str(x).strip() for x in raw_items if isinstance(x, (str, int, float)) and str(x).strip()]


async def invoke_gemini_specialist(
    *,
    agent_name: str,
    responsibility: str,
    facts: dict[str, Any],
    extra_instructions: str = "",
) -> dict[str, Any] | None:
    """Invoke Gemini structured JSON reasoning if configured; return None on unavailability/failure."""
    api_key = get_llm_api_key()
    provider = get_llm_provider()
    if not api_key or provider == "none":
        return None

    system_instruction = (
        f"You are {agent_name} inside National Indian Bank, a banking transaction intelligence decision-support prototype. "
        "Strict rules: Use ONLY the supplied transaction facts, history, and configured rules. "
        "Never invent bank-specific limits, regulatory caps, account history, or evidence. "
        "Never declare fraud based only on a high transaction amount. "
        "Never pretend missing information is known. "
        "Do not output raw JSON inside prose fields. "
        f"{extra_instructions} "
        "Return a JSON object with keys: "
        "summary (concise 1-3 sentence string), "
        "assessment (short status phrase string), "
        "findings (array of {title, explanation, severity: low|medium|high}), "
        "missing_information (array of strings), "
        "challenged_claims (array of strings, empty unless cross-checking)."
    )

    try:
        prompt = (
            f"Agent: {agent_name}\n"
            f"Responsibility: {responsibility}\n"
            f"Supplied Facts:\n{json.dumps(facts, default=str)}"
        )
        data = await generate_structured_json(
            prompt=prompt,
            system_instruction=system_instruction,
            api_key=api_key,
            model=get_llm_model(),
            timeout=get_llm_timeout(),
            max_retries=get_llm_max_retries(),
        )
        summary = str(data.get("summary") or "").strip()
        assessment = str(data.get("assessment") or "").strip()
        if not summary:
            return None
        return {
            "summary": summary,
            "assessment": assessment or "Review completed",
            "findings": sanitize_findings(data.get("findings")),
            "missing_information": sanitize_string_list(data.get("missing_information")),
            "challenged_claims": sanitize_string_list(data.get("challenged_claims")),
        }
    except (GeminiAdapterError, Exception) as exc:
        logger.warning("Gemini specialist fallback triggered for %s: %s", agent_name, exc)
        return None
