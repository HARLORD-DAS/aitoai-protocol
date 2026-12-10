from datetime import datetime, timezone
from uuid import uuid4
from fastapi import FastAPI, HTTPException


def make_message(protocol):
    return {
        "message_id": str(uuid4()),
        "protocol_id": protocol["protocol_id"],
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "payload": {
            "summary": {
                "records_processed": 128,
                "mean_value": 42.7,
                "status": "complete",
            },
            "metrics": {
                "sample_count": 128,
                "missing_values": 2,
            },
        },
    }


def receive_report(message):
    p = message.get("payload", {})
    s = p.get("summary", {})
    m = p.get("metrics", {})
    return {
        "report": (
            f"Research summary: {s.get('records_processed', 'N/A')} records processed; "
            f"mean value {s.get('mean_value', 'N/A')}."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_message_id": message.get("message_id"),
        "metrics_received": m,
    }


receiver_app = FastAPI(title="Local demonstration receiver")


@receiver_app.post("/receive")
async def receive(payload: dict):
    if not payload.get("message_id") or not isinstance(payload.get("payload"), dict):
        raise HTTPException(422, "Invalid message envelope.")
    return receive_report(payload)
