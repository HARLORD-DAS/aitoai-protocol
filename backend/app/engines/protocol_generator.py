from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.engines.intent_engine import extract_intent
from app.engines.schema_builder import build_message_schema


def generate_protocol(
    sender: dict[str, Any],
    receiver: dict[str, Any],
    requirements: str,
    method: str,
    llm_overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    intent = extract_intent(requirements)
    pid = f"aipg-{uuid4().hex[:12]}"
    overrides = llm_overrides or {}

    base_input_schema = build_message_schema(sender, receiver)
    custom_input_schema = overrides.get("input_schema")
    if isinstance(custom_input_schema, dict) and custom_input_schema.get("type") == "object":
        input_schema = custom_input_schema
    else:
        input_schema = base_input_schema

    custom_output_schema = overrides.get("output_schema")
    if isinstance(custom_output_schema, dict) and custom_output_schema.get("type"):
        output_schema = custom_output_schema
    else:
        output_schema = receiver.get("output_schema", {"type": "object"})

    auth_scheme = receiver.get("auth_scheme") or ("bearer" if receiver.get("endpoint_url") else "none")
    auth_required = bool(receiver.get("endpoint_url")) or auth_scheme != "none"
    override_auth = overrides.get("authentication")
    if isinstance(override_auth, dict) and "required" in override_auth and "scheme" in override_auth:
        authentication = {
            "required": bool(override_auth["required"]),
            "scheme": str(override_auth["scheme"]),
            "credential_reference": override_auth.get("credential_reference")
            or ("AIPG_RECEIVER_TOKEN" if override_auth.get("required") else None),
        }
    else:
        authentication = {
            "required": auth_required,
            "scheme": auth_scheme if auth_required else "none",
            "credential_reference": "AIPG_RECEIVER_TOKEN" if auth_required else None,
        }

    timeout_seconds = overrides.get("timeout_seconds", 30)
    if not isinstance(timeout_seconds, (int, float)) or not (1 <= timeout_seconds <= 600):
        timeout_seconds = 30

    retry_cfg = overrides.get("retry")
    if not isinstance(retry_cfg, dict) or not isinstance(retry_cfg.get("max_attempts"), int):
        retry_cfg = {"max_attempts": 2, "backoff_seconds": 1}

    merged_intent = {
        **intent,
        **(overrides.get("intent") if isinstance(overrides.get("intent"), dict) else {}),
    }

    return {
        "protocol_id": pid,
        "name": overrides.get("name") or f"{sender['name']} -> {receiver['name']}",
        "version": overrides.get("version") or "1.0.0",
        "sender_agent": {
            "id": sender["id"],
            "name": sender["name"],
            "language": sender["language"],
        },
        "receiver_agent": {
            "id": receiver["id"],
            "name": receiver["name"],
            "language": receiver["language"],
        },
        "communication_method": method,
        "message_format": overrides.get("message_format") or "application/json",
        "intent": merged_intent,
        "input_schema": input_schema,
        "output_schema": output_schema,
        "authentication": authentication,
        "timeout_seconds": int(timeout_seconds),
        "retry": retry_cfg,
        "error_handling": overrides.get("error_handling")
        or {
            "format": "application/problem+json",
            "retryable_status_codes": [408, 429, 500, 502, 503, 504],
        },
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
