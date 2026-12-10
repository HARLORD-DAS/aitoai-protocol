def build_message_schema(sender,receiver):
 props=sender.get("output_schema",{}).get("properties",{})
 return {"$schema":"https://json-schema.org/draft/2020-12/schema","title":"AIPGMessage","type":"object","properties":{"message_id":{"type":"string"},"protocol_id":{"type":"string"},"sent_at":{"type":"string","format":"date-time"},"payload":{"type":"object","properties":props}},"required":["message_id","protocol_id","sent_at","payload"],"additionalProperties":False}
