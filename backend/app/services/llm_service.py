import json
from typing import Any

from app.adapters.gemini_adapter import (
    GeminiAdapterError,
    generate_structured_json,
    test_gemini_connection,
)
from app.core.config import (
    get_llm_api_key,
    get_llm_max_retries,
    get_llm_model,
    get_llm_provider,
    get_llm_timeout,
)
from app.engines.intent_engine import extract_intent
from app.engines.protocol_generator import generate_protocol

_LAST_TEST_RESULT: dict[str, Any] | None = None


async def llm_status(test_connection: bool = False) -> dict[str, Any]:
    """Return honest LLM status. Never reports connected unless a live test succeeded."""
    global _LAST_TEST_RESULT
    api_key = get_llm_api_key()
    provider = get_llm_provider()
    model = get_llm_model()
    configured = bool(api_key and provider != "none")

    if test_connection:
        _LAST_TEST_RESULT = await test_gemini_connection(
            api_key=api_key,
            model=model,
            timeout=min(10.0, get_llm_timeout()),
        )

    verified = bool(_LAST_TEST_RESULT and _LAST_TEST_RESULT.get("connected"))
    if not configured:
        conn_status = "not_configured"
        mode = "rule-based-fallback"
    elif _LAST_TEST_RESULT is None:
        conn_status = "untested"
        mode = "gemini-configured-untested"
    elif verified:
        conn_status = "connected"
        mode = "gemini-connected"
    else:
        conn_status = "error"
        mode = "rule-based-fallback"

    return {
        "configured": configured,
        "provider": provider if configured else "none",
        "model": model,
        "mode": mode,
        "connection_tested": _LAST_TEST_RESULT is not None,
        "connection_verified": verified,
        "connection_status": conn_status,
        "last_test": _LAST_TEST_RESULT,
        "timeout_seconds": get_llm_timeout(),
        "max_retries": get_llm_max_retries(),
    }


def list_providers() -> list[dict[str, Any]]:
    api_key = get_llm_api_key()
    active_provider = get_llm_provider()
    return [
        {
            "id": "gemini",
            "name": "Google Gemini API",
            "configured": bool(api_key),
            "active": active_provider == "gemini" and bool(api_key),
            "selected_model": get_llm_model(),
            "supported_models": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
            "supports_json_mode": True,
        },
        {
            "id": "rule_based_fallback",
            "name": "Deterministic Rule-Based Engine",
            "configured": True,
            "active": not bool(api_key) or active_provider == "none",
            "selected_model": "aipg-deterministic-v1",
            "supported_models": ["aipg-deterministic-v1"],
            "supports_json_mode": True,
        },
    ]


def select_agents_rule_based(
    task_description: str,
    agents: list[dict[str, Any]],
    sender_id: str | None = None,
    receiver_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if len(agents) < 2:
        raise ValueError("At least two registered agents are required to generate a protocol.")

    by_id = {a["id"]: a for a in agents}
    sender = by_id.get(sender_id) if sender_id else None
    receiver = by_id.get(receiver_id) if receiver_id else None
    if sender_id and sender is None:
        raise KeyError(f"Agent '{sender_id}' was not found.")
    if receiver_id and receiver is None:
        raise KeyError(f"Agent '{receiver_id}' was not found.")

    low = task_description.lower()

    def _score_sender(agent: dict[str, Any]) -> int:
        score = 0
        out_props = (agent.get("output_schema") or {}).get("properties") or {}
        score += len(out_props) * 2
        for cap in agent.get("capabilities") or []:
            if any(tok in low for tok in str(cap).lower().split("_")):
                score += 3
        if any(w in agent["name"].lower() for w in ("research", "data", "producer", "extract")):
            score += 2
        return score

    def _score_receiver(agent: dict[str, Any]) -> int:
        score = 0
        in_props = (agent.get("input_schema") or {}).get("properties") or {}
        score += len(in_props) * 2
        for cap in agent.get("capabilities") or []:
            if any(tok in low for tok in str(cap).lower().split("_")):
                score += 3
        if any(w in agent["name"].lower() for w in ("report", "consumer", "writer", "notify")):
            score += 2
        return score

    if sender is None:
        candidates = [a for a in agents if not receiver or a["id"] != receiver["id"]]
        sender = max(candidates, key=_score_sender)

    if receiver is None:
        candidates = [a for a in agents if a["id"] != sender["id"]]
        receiver = max(candidates, key=_score_receiver)

    if sender["id"] == receiver["id"]:
        raise ValueError("Sender and receiver agents must differ.")

    return sender, receiver


def _build_rule_based_explanation(
    sender: dict[str, Any],
    receiver: dict[str, Any],
    method: str,
    intent: dict[str, Any],
    protocol: dict[str, Any],
) -> str:
    in_fields = list((sender.get("output_schema") or {}).get("properties", {}).keys())
    out_fields = list((receiver.get("output_schema") or {}).get("properties", {}).keys())
    return (
        f"Generated a {method} communication protocol ({protocol['version']}) connecting "
        f"{sender['name']} ({sender['language']}) to {receiver['name']} ({receiver['language']}). "
        f"The message envelope carries sender payload fields ({', '.join(in_fields) or 'custom object'}) "
        f"with a {protocol['timeout_seconds']}s timeout and {protocol['retry']['max_attempts']} retry attempts. "
        f"Receiver output contract expects {', '.join(out_fields) or 'an acknowledgment object'}. "
        f"Acknowledgement required: {'yes' if intent.get('expects_acknowledgement') else 'no'}."
    )


async def generate_protocol_with_ai(
    *,
    task_description: str,
    agents: list[dict[str, Any]],
    sender_id: str | None = None,
    receiver_id: str | None = None,
    communication_method: str | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    """Use Gemini to interpret natural language & build protocol, falling back cleanly to rules."""
    global _LAST_TEST_RESULT
    intent = extract_intent(task_description)
    default_sender, default_receiver = select_agents_rule_based(
        task_description, agents, sender_id=sender_id, receiver_id=receiver_id
    )
    chosen_method = communication_method or intent["suggested_communication_method"]

    api_key = get_llm_api_key()
    provider = get_llm_provider()
    model = get_llm_model()
    can_call_llm = bool(use_llm and api_key and provider == "gemini")

    used_fallback = not can_call_llm
    fallback_reason = None if can_call_llm else (
        "LLM disabled by request." if not use_llm else "GEMINI_API_KEY is not configured."
    )

    llm_data: dict[str, Any] | None = None
    if can_call_llm:
        compact_agents = [
            {
                "id": a["id"],
                "name": a["name"],
                "language": a["language"],
                "framework": a.get("framework"),
                "capabilities": a.get("capabilities", []),
                "input_schema": a.get("input_schema", {}),
                "output_schema": a.get("output_schema", {}),
                "endpoint_url": a.get("endpoint_url"),
            }
            for a in agents
        ]
        system_instruction = (
            "You are AIPG, an AI-to-AI communication protocol architect. "
            "Given a natural-language task and registered agents, return a single JSON object with keys: "
            "sender_agent_id (string), receiver_agent_id (string), communication_method "
            "(one of http_json, webhook_json, in_process_json), identified_capabilities (list of strings), "
            "input_format (string), output_format (string), explanation (string), "
            "missing_information (list of strings), and protocol_overrides (object with optional name, "
            "timeout_seconds, retry {max_attempts, backoff_seconds}, authentication {required, scheme}, "
            "intent {summary, expects_acknowledgement, data_flow}). "
            "Only choose sender_agent_id and receiver_agent_id from the provided agent IDs, and ensure they differ."
        )
        user_prompt = json.dumps(
            {
                "task_description": task_description,
                "preferred_sender_agent_id": sender_id,
                "preferred_receiver_agent_id": receiver_id,
                "preferred_communication_method": communication_method,
                "registered_agents": compact_agents,
            },
            indent=2,
        )
        try:
            llm_data = await generate_structured_json(
                prompt=user_prompt,
                system_instruction=system_instruction,
                api_key=api_key,
                model=model,
                timeout=get_llm_timeout(),
                max_retries=get_llm_max_retries(),
            )
            _LAST_TEST_RESULT = {
                "connected": True,
                "status": "connected",
                "model": model,
                "error": None,
            }
        except GeminiAdapterError as exc:
            used_fallback = True
            fallback_reason = exc.message
            _LAST_TEST_RESULT = {
                "connected": False,
                "status": "error",
                "model": model,
                "error": exc.message,
            }

    by_id = {a["id"]: a for a in agents}
    sender = default_sender
    receiver = default_receiver
    if llm_data:
        cand_s = by_id.get(str(llm_data.get("sender_agent_id") or ""))
        cand_r = by_id.get(str(llm_data.get("receiver_agent_id") or ""))
        if not sender_id and cand_s:
            sender = cand_s
        if not receiver_id and cand_r:
            receiver = cand_r
        if sender["id"] == receiver["id"]:
            sender, receiver = default_sender, default_receiver

        cand_method = str(llm_data.get("communication_method") or "")
        if not communication_method and cand_method in ("http_json", "webhook_json", "in_process_json"):
            chosen_method = cand_method

    overrides = (llm_data or {}).get("protocol_overrides")
    if not isinstance(overrides, dict):
        overrides = {}

    protocol = generate_protocol(
        sender,
        receiver,
        task_description,
        chosen_method,
        llm_overrides=overrides if llm_data else None,
    )

    if llm_data:
        capabilities = [
            str(x) for x in (llm_data.get("identified_capabilities") or []) if str(x).strip()
        ] or intent["identified_capabilities"]
        input_format = str(llm_data.get("input_format") or "application/json")
        output_format = str(llm_data.get("output_format") or "application/json")
        explanation = str(llm_data.get("explanation") or "").strip() or _build_rule_based_explanation(
            sender, receiver, chosen_method, intent, protocol
        )
        missing_info = [
            str(x) for x in (llm_data.get("missing_information") or []) if str(x).strip()
        ]
    else:
        capabilities = intent["identified_capabilities"] or list(
            dict.fromkeys((sender.get("capabilities") or []) + (receiver.get("capabilities") or []))
        )
        input_format = "application/json"
        output_format = "application/json"
        explanation = _build_rule_based_explanation(sender, receiver, chosen_method, intent, protocol)
        missing_info = intent["missing_information"]

    return {
        "protocol": protocol,
        "selected_sender": sender,
        "selected_receiver": receiver,
        "communication_method": chosen_method,
        "identified_capabilities": capabilities,
        "identified_formats": {
            "input_format": input_format,
            "output_format": output_format,
        },
        "explanation": explanation,
        "missing_information": missing_info,
        "llm_metadata": {
            "provider": "gemini" if (llm_data and not used_fallback) else "rule_based_fallback",
            "model": model if (llm_data and not used_fallback) else "aipg-deterministic-v1",
            "used_fallback": used_fallback,
            "fallback_reason": fallback_reason,
        },
    }
