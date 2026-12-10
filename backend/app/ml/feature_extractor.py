from typing import Any
import numpy as np

FEATURE_NAMES: list[str] = [
    "sender_capability_count",
    "receiver_capability_count",
    "capability_overlap_count",
    "capability_jaccard",
    "same_language",
    "cross_language",
    "sender_has_role",
    "receiver_has_role",
    "distinct_roles",
    "sender_output_field_count",
    "receiver_input_field_count",
    "matching_field_count",
    "missing_receiver_field_count",
    "extra_sender_field_count",
    "exact_type_match_ratio",
    "compatible_type_ratio",
    "type_mismatch_count",
    "widening_type_count",
    "method_http_json",
    "method_webhook_json",
    "method_in_process_json",
    "shared_format_json",
    "receiver_has_endpoint",
    "auth_required",
    "auth_scheme_configured",
    "task_length_norm",
    "task_capability_overlap_ratio",
    "expects_acknowledgement",
]

FEATURE_DESCRIPTIONS: dict[str, str] = {
    "sender_capability_count": "Number of declared capabilities on the sender agent.",
    "receiver_capability_count": "Number of declared capabilities on the receiver agent.",
    "capability_overlap_count": "Shared capability tokens between sender and receiver.",
    "capability_jaccard": "Jaccard similarity of sender and receiver capability sets.",
    "same_language": "1.0 if sender and receiver share the same implementation language.",
    "cross_language": "1.0 if sender and receiver use different implementation languages.",
    "sender_has_role": "1.0 if sender declares a specialized role.",
    "receiver_has_role": "1.0 if receiver declares a specialized role.",
    "distinct_roles": "1.0 if sender and receiver have distinct roles.",
    "sender_output_field_count": "Number of output schema properties emitted by sender.",
    "receiver_input_field_count": "Number of input schema properties expected by receiver.",
    "matching_field_count": "Count of receiver input fields present in sender output.",
    "missing_receiver_field_count": "Count of receiver input fields missing from sender output.",
    "extra_sender_field_count": "Count of sender output fields not declared in receiver input.",
    "exact_type_match_ratio": "Share of compared fields with identical JSON Schema types.",
    "compatible_type_ratio": "Share of compared fields with compatible JSON Schema types.",
    "type_mismatch_count": "Number of shared fields whose JSON Schema types conflict.",
    "widening_type_count": "Number of integer->number widening conversions.",
    "method_http_json": "1.0 if communication method is http_json.",
    "method_webhook_json": "1.0 if communication method is webhook_json.",
    "method_in_process_json": "1.0 if communication method is in_process_json.",
    "shared_format_json": "1.0 if both agents support application/json.",
    "receiver_has_endpoint": "1.0 if receiver declares an external endpoint URL.",
    "auth_required": "1.0 if authentication is required for the receiver endpoint.",
    "auth_scheme_configured": "1.0 if a non-empty authentication scheme is configured.",
    "task_length_norm": "Normalized natural-language requirement length (0 to 1).",
    "task_capability_overlap_ratio": "Fraction of agent capabilities mentioned in the task text.",
    "expects_acknowledgement": "1.0 if task description requests delivery confirmation/ack.",
}


def _tokenize_capabilities(caps: list[str]) -> set[str]:
    tokens: set[str] = set()
    for cap in caps:
        for part in str(cap).lower().replace("-", "_").split("_"):
            if part.strip():
                tokens.add(part.strip())
    return tokens


def extract_features(
    sender: dict[str, Any],
    receiver: dict[str, Any],
    requirements: str = "",
    communication_method: str = "http_json",
) -> tuple[np.ndarray, dict[str, float]]:
    """Extract deterministic numeric ML features for a (sender, receiver, task) tuple."""
    s_caps = [str(c).lower() for c in (sender.get("capabilities") or [])]
    r_caps = [str(c).lower() for c in (receiver.get("capabilities") or [])]
    s_tokens = _tokenize_capabilities(s_caps)
    r_tokens = _tokenize_capabilities(r_caps)
    cap_union = s_tokens | r_tokens
    cap_inter = s_tokens & r_tokens
    cap_jaccard = len(cap_inter) / len(cap_union) if cap_union else 0.0

    s_lang = str(sender.get("language") or "").strip().lower()
    r_lang = str(receiver.get("language") or "").strip().lower()
    same_lang = 1.0 if s_lang and s_lang == r_lang else 0.0
    cross_lang = 1.0 if s_lang and r_lang and s_lang != r_lang else 0.0

    s_role = str(sender.get("role") or "general").strip().lower()
    r_role = str(receiver.get("role") or "general").strip().lower()
    s_has_role = 1.0 if s_role and s_role != "general" else 0.0
    r_has_role = 1.0 if r_role and r_role != "general" else 0.0
    distinct_roles = 1.0 if s_role != r_role else 0.0

    out_props = (sender.get("output_schema") or {}).get("properties") or {}
    in_props = (receiver.get("input_schema") or {}).get("properties") or {}
    out_keys = set(out_props.keys())
    in_keys = set(in_props.keys())
    shared_keys = out_keys & in_keys
    missing_count = len(in_keys - out_keys)
    extra_count = len(out_keys - in_keys)

    exact_matches = 0
    compatible_matches = 0
    type_mismatches = 0
    widening_count = 0

    for key in shared_keys:
        st = (out_props.get(key) or {}).get("type")
        rt = (in_props.get(key) or {}).get("type")
        if rt is None or st == rt:
            exact_matches += 1
            compatible_matches += 1
        elif rt == "number" and st == "integer":
            widening_count += 1
            compatible_matches += 1
        else:
            type_mismatches += 1

    denom = max(1, len(in_keys | out_keys))
    exact_ratio = exact_matches / denom
    compat_ratio = compatible_matches / max(1, len(in_keys)) if in_keys else (1.0 if not shared_keys else 0.5)

    method = (communication_method or "http_json").strip().lower()
    s_formats = {str(x).lower() for x in (sender.get("supported_formats") or ["application/json"])}
    r_formats = {str(x).lower() for x in (receiver.get("supported_formats") or ["application/json"])}
    shared_json = 1.0 if ("application/json" in s_formats and "application/json" in r_formats) else 0.0

    has_endpoint = 1.0 if bool(receiver.get("endpoint_url")) else 0.0
    auth_scheme = str(receiver.get("auth_scheme") or ("bearer" if has_endpoint else "none")).lower()
    auth_required = 1.0 if (has_endpoint or auth_scheme != "none") else 0.0
    auth_configured = 1.0 if (not auth_required or auth_scheme != "none") else 0.0

    req_text = (requirements or "").strip().lower()
    req_len_norm = min(1.0, len(req_text) / 400.0)
    all_caps = cap_union
    req_overlap = (
        sum(1 for tok in all_caps if tok in req_text) / len(all_caps)
        if (all_caps and req_text)
        else 0.0
    )
    expects_ack = 1.0 if any(w in req_text for w in ("acknowledge", "confirmation", "receipt", "verify")) else 0.0

    feature_map: dict[str, float] = {
        "sender_capability_count": float(len(s_caps)),
        "receiver_capability_count": float(len(r_caps)),
        "capability_overlap_count": float(len(cap_inter)),
        "capability_jaccard": round(cap_jaccard, 4),
        "same_language": same_lang,
        "cross_language": cross_lang,
        "sender_has_role": s_has_role,
        "receiver_has_role": r_has_role,
        "distinct_roles": distinct_roles,
        "sender_output_field_count": float(len(out_keys)),
        "receiver_input_field_count": float(len(in_keys)),
        "matching_field_count": float(len(shared_keys)),
        "missing_receiver_field_count": float(missing_count),
        "extra_sender_field_count": float(extra_count),
        "exact_type_match_ratio": round(exact_ratio, 4),
        "compatible_type_ratio": round(compat_ratio, 4),
        "type_mismatch_count": float(type_mismatches),
        "widening_type_count": float(widening_count),
        "method_http_json": 1.0 if method == "http_json" else 0.0,
        "method_webhook_json": 1.0 if method == "webhook_json" else 0.0,
        "method_in_process_json": 1.0 if method == "in_process_json" else 0.0,
        "shared_format_json": shared_json,
        "receiver_has_endpoint": has_endpoint,
        "auth_required": auth_required,
        "auth_scheme_configured": auth_configured,
        "task_length_norm": round(req_len_norm, 4),
        "task_capability_overlap_ratio": round(req_overlap, 4),
        "expects_acknowledgement": expects_ack,
    }

    vector = np.array([feature_map[name] for name in FEATURE_NAMES], dtype=np.float32)
    return vector, feature_map


def explain_features(feature_map: dict[str, float]) -> list[dict[str, Any]]:
    """Build ranked human-readable feature explanations for UI & API transparency."""
    highlights: list[dict[str, Any]] = []
    priority_keys = [
        ("missing_receiver_field_count", lambda v: "risk" if v > 0 else "healthy"),
        ("type_mismatch_count", lambda v: "risk" if v > 0 else "healthy"),
        ("compatible_type_ratio", lambda v: "healthy" if v >= 0.99 else "risk"),
        ("exact_type_match_ratio", lambda v: "healthy" if v >= 0.7 else "neutral"),
        ("shared_format_json", lambda v: "healthy" if v == 1.0 else "risk"),
        ("auth_scheme_configured", lambda v: "healthy" if v == 1.0 else "risk"),
        ("capability_jaccard", lambda v: "healthy" if v > 0 else "neutral"),
        ("cross_language", lambda v: "neutral"),
        ("widening_type_count", lambda v: "neutral"),
    ]
    for key, classifier in priority_keys:
        val = feature_map.get(key, 0.0)
        highlights.append(
            {
                "feature": key,
                "value": val,
                "impact": classifier(val),
                "description": FEATURE_DESCRIPTIONS.get(key, ""),
            }
        )
    return highlights
