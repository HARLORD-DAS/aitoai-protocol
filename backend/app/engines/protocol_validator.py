from jsonschema import Draft202012Validator,SchemaError
REQUIRED=["protocol_id","name","version","sender_agent","receiver_agent","communication_method","message_format","input_schema","output_schema","authentication","timeout_seconds","retry","error_handling","created_at"]
def validate_protocol(p):
 checks=[];errors=[];warnings=[];missing=[k for k in REQUIRED if k not in p];checks.append({"name":"Required protocol fields","passed":not missing,"message":"All required fields are present." if not missing else "Missing: "+", ".join(missing)})
 if missing:errors.append("Missing required fields: "+", ".join(missing))
 for key in ("input_schema","output_schema"):
  try:Draft202012Validator.check_schema(p.get(key,{}));ok=True;msg=f"{key} is a valid JSON Schema."
  except SchemaError as exc:ok=False;msg=f"{key} is invalid: {exc.message}"
  checks.append({"name":f"{key} correctness","passed":ok,"message":msg})
  if not ok:errors.append(msg)
 v=str(p.get("version",""));ok=bool(v and len(v.split("."))==3 and all(x.isdigit() for x in v.split(".")));checks.append({"name":"Version compatibility","passed":ok,"message":"Semantic version format accepted." if ok else "Use semantic version such as 1.0.0."})
 if not ok:errors.append("Protocol version must use semantic versioning (x.y.z).")
 t=p.get("timeout_seconds");ok=isinstance(t,(int,float)) and 0<t<=600;checks.append({"name":"Timeout configuration","passed":ok,"message":"Timeout is within 1–600 seconds." if ok else "Timeout must be between 1 and 600 seconds."})
 if not ok:errors.append("Invalid timeout_seconds.")
 auth=p.get("authentication",{});ok=not auth.get("required") or auth.get("scheme") not in ("none","");checks.append({"name":"Security configuration","passed":ok,"message":"Authentication configuration is consistent." if ok else "Authentication is required but no scheme is configured."})
 if not ok:errors.append("Authentication required without a configured scheme.")
 if p.get("communication_method") not in ("http_json","webhook_json","in_process_json"):warnings.append("Unrecognized communication method; verify adapter support.")
 return {"valid":not errors,"checks":checks,"errors":errors,"warnings":warnings}
