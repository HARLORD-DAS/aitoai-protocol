from uuid import uuid4
from datetime import datetime,timezone
from app.engines.intent_engine import extract_intent
from app.engines.schema_builder import build_message_schema
def generate_protocol(sender,receiver,requirements,method):
 intent=extract_intent(requirements);pid=f"aipg-{uuid4().hex[:12]}"
 return {"protocol_id":pid,"name":f"{sender['name']} → {receiver['name']}","version":"1.0.0","sender_agent":{"id":sender["id"],"name":sender["name"],"language":sender["language"]},"receiver_agent":{"id":receiver["id"],"name":receiver["name"],"language":receiver["language"]},"communication_method":method,"message_format":"application/json","intent":intent,"input_schema":build_message_schema(sender,receiver),"output_schema":receiver.get("output_schema",{"type":"object"}),"authentication":{"required":bool(receiver.get("endpoint_url")),"scheme":"bearer" if receiver.get("endpoint_url") else "none","credential_reference":"AIPG_RECEIVER_TOKEN" if receiver.get("endpoint_url") else None},"timeout_seconds":30,"retry":{"max_attempts":2,"backoff_seconds":1},"error_handling":{"format":"application/problem+json","retryable_status_codes":[408,429,500,502,503,504]},"created_at":datetime.now(timezone.utc).isoformat()}
