from typing import Any

_CAPABILITY_KEYWORDS = {
    "data_analysis": ("analysis", "analyze", "dataset", "statistics", "statistical", "metrics"),
    "statistical_summary": ("summary", "summarize", "aggregate", "mean", "average"),
    "report_generation": ("report", "document", "markdown", "pdf", "summary"),
    "visualization": ("chart", "graph", "plot", "visual", "dashboard"),
    "anomaly_detection": ("anomaly", "outlier", "fraud", "alert"),
    "notification_delivery": ("notify", "email", "slack", "webhook", "alert"),
    "schema_validation": ("validate", "schema", "verify", "contract"),
}


def extract_intent(requirements: str) -> dict[str, Any]:
    text = requirements.strip()
    low = text.lower()

    identified_capabilities = [
        cap
        for cap, words in _CAPABILITY_KEYWORDS.items()
        if any(w in low for w in words)
    ]

    if "webhook" in low or "callback" in low or "event" in low:
        suggested_method = "webhook_json"
    elif "in-process" in low or "in process" in low or "local" in low:
        suggested_method = "in_process_json"
    else:
        suggested_method = "http_json"

    missing_info: list[str] = []
    if len(text) < 20:
        missing_info.append("Task description is brief; specify payload fields and error-handling expectations.")
    if not any(w in low for w in ("auth", "token", "bearer", "key", "public", "internal")):
        missing_info.append("Authentication requirement is not specified (defaulting to endpoint-based policy).")
    if not any(w in low for w in ("timeout", "retry", "latency", "sla")):
        missing_info.append("Timeout and retry SLA thresholds were not specified (using 30s timeout, 2 retries).")

    return {
        "summary": text,
        "data_flow": "sender_to_receiver",
        "expects_acknowledgement": any(x in low for x in ("acknowledge", "confirmation", "receipt", "ack")),
        "identified_capabilities": identified_capabilities,
        "suggested_communication_method": suggested_method,
        "missing_information": missing_info,
        "rule_based": True,
    }
