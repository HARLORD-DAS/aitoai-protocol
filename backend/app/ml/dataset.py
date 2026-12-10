import random
from typing import Any

LABEL_NAMES = ["incompatible", "conditional_risk", "compatible"]
LABEL_TO_INDEX = {name: idx for idx, name in enumerate(LABEL_NAMES)}

DATASET_SCHEMA_DOC = {
    "version": "1.0",
    "data_source": "synthetic_benchmark_v1",
    "is_synthetic": True,
    "record_fields": {
        "sender": "Agent dictionary with language, framework, role, capabilities, supported_formats, output_schema",
        "receiver": "Agent dictionary with language, framework, role, capabilities, supported_formats, auth_scheme, endpoint_url, input_schema",
        "requirements": "Natural-language task requirement string",
        "communication_method": "One of http_json, webhook_json, in_process_json",
        "label": "Compatibility category: incompatible (0), conditional_risk (1), or compatible (2)",
    },
    "disclaimer": (
        "Synthetic dataset generated solely for verifying the TensorFlow training and evaluation "
        "pipeline. Metrics computed on synthetic data do not represent production accuracy."
    ),
}

_FIELD_POOL = [
    ("summary", "object"),
    ("metrics", "object"),
    ("report", "string"),
    ("records_count", "integer"),
    ("confidence_score", "number"),
    ("items", "array"),
    ("verified", "boolean"),
    ("timestamp", "string"),
]

_LANGUAGES = ["Python", "JavaScript", "TypeScript", "Java"]
_FRAMEWORKS = {
    "Python": ["FastAPI", "LangGraph", "CrewAI"],
    "JavaScript": ["Node.js", "Express"],
    "TypeScript": ["Next.js", "NestJS"],
    "Java": ["Spring Boot", "Quarkus"],
}
_CAPABILITIES = [
    "data_analysis",
    "statistical_summary",
    "report_generation",
    "visualization",
    "schema_validation",
    "anomaly_detection",
    "document_parsing",
    "notification_delivery",
]
_METHODS = ["http_json", "webhook_json", "in_process_json"]


def _build_synthetic_record(rng: random.Random, target_class: str) -> dict[str, Any]:
    s_lang = rng.choice(_LANGUAGES)
    r_lang = rng.choice(_LANGUAGES)
    method = rng.choice(_METHODS)
    selected_fields = rng.sample(_FIELD_POOL, k=rng.randint(2, 4))

    receiver_props = {name: {"type": ftype} for name, ftype in selected_fields}
    sender_props = {name: {"type": ftype} for name, ftype in selected_fields}

    s_caps = rng.sample(_CAPABILITIES, k=rng.randint(2, 3))
    r_caps = rng.sample(_CAPABILITIES, k=rng.randint(2, 3))
    s_formats = ["application/json"]
    r_formats = ["application/json"]
    endpoint_url = "https://agent.example.internal/receive" if rng.random() > 0.35 else None
    auth_scheme = rng.choice(["bearer", "api_key"]) if endpoint_url else "none"

    if target_class == "compatible":
        # Add optional extra sender fields occasionally (still valid if receiver receives all required)
        if rng.random() > 0.6:
            sender_props["trace_id"] = {"type": "string"}
        # Occasional integer -> number widening
        if rng.random() > 0.75:
            sender_props["sample_val"] = {"type": "integer"}
            receiver_props["sample_val"] = {"type": "number"}
        req = f"Send structured {', '.join(s_caps[:2])} output via {method} with confirmation."
    elif target_class == "conditional_risk":
        scenario = rng.choice(["extra_fields", "widening_and_endpoint", "missing_auth", "cross_method_ack"])
        if scenario == "extra_fields":
            sender_props["unmapped_meta"] = {"type": "object"}
            sender_props["raw_blob"] = {"type": "string"}
        elif scenario == "widening_and_endpoint":
            sender_props["score"] = {"type": "integer"}
            receiver_props["score"] = {"type": "number"}
            endpoint_url = "https://external-agent.example.com/hook"
            auth_scheme = "bearer"
        elif scenario == "missing_auth":
            endpoint_url = "https://external-agent.example.com/hook"
            auth_scheme = "none"
        else:
            method = "webhook_json"
            s_caps = ["document_parsing"]
            r_caps = ["notification_delivery"]
        req = f"Transfer intermediate data using {method} between heterogeneous agents."
    else:  # incompatible
        failure_mode = rng.choice(["missing_field", "type_mismatch", "format_mismatch"])
        if failure_mode == "missing_field":
            drop_key = next(iter(receiver_props.keys()))
            sender_props.pop(drop_key, None)
        elif failure_mode == "type_mismatch":
            bad_key = next(iter(receiver_props.keys()))
            current = receiver_props[bad_key]["type"]
            sender_props[bad_key] = {"type": "string" if current != "string" else "integer"}
        else:
            r_formats = ["application/xml"]
        req = f"Attempt incompatible transfer for {r_caps[0]}."

    sender = {
        "id": f"syn-s-{rng.randint(1000, 9999)}",
        "name": f"Synthetic {s_lang} Sender",
        "language": s_lang,
        "framework": rng.choice(_FRAMEWORKS[s_lang]),
        "role": "producer",
        "capabilities": s_caps,
        "supported_formats": s_formats,
        "output_schema": {"type": "object", "properties": sender_props},
        "input_schema": {"type": "object", "properties": {}},
        "endpoint_url": None,
        "auth_scheme": "none",
    }
    receiver = {
        "id": f"syn-r-{rng.randint(1000, 9999)}",
        "name": f"Synthetic {r_lang} Receiver",
        "language": r_lang,
        "framework": rng.choice(_FRAMEWORKS[r_lang]),
        "role": "consumer",
        "capabilities": r_caps,
        "supported_formats": r_formats,
        "input_schema": {"type": "object", "properties": receiver_props},
        "output_schema": {"type": "object", "properties": {"ack": {"type": "boolean"}}},
        "endpoint_url": endpoint_url,
        "auth_scheme": auth_scheme,
    }
    return {
        "sender": sender,
        "receiver": receiver,
        "requirements": req,
        "communication_method": method,
        "label": target_class,
        "label_index": LABEL_TO_INDEX[target_class],
        "is_synthetic": True,
    }


def generate_synthetic_dataset(
    num_samples: int = 600,
    random_state: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Generate a balanced synthetic dataset for ML pipeline verification only."""
    rng = random.Random(random_state)
    per_class = num_samples // len(LABEL_NAMES)
    remainder = num_samples % len(LABEL_NAMES)

    records: list[dict[str, Any]] = []
    for idx, label_name in enumerate(LABEL_NAMES):
        count = per_class + (1 if idx < remainder else 0)
        for _ in range(count):
            records.append(_build_synthetic_record(rng, label_name))

    rng.shuffle(records)
    metadata = {
        **DATASET_SCHEMA_DOC,
        "sample_count": len(records),
        "class_distribution": {
            label: sum(1 for r in records if r["label"] == label) for label in LABEL_NAMES
        },
        "random_state": random_state,
    }
    return records, metadata
