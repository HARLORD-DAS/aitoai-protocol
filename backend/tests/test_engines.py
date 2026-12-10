from app.engines.protocol_validator import validate_protocol
from app.engines.compatibility_engine import compare_agents
def test_validator_rejects_missing_fields():
 r=validate_protocol({});assert not r["valid"];assert any("Missing required fields" in x for x in r["errors"])
def test_compatibility_matching_schema():
 a={"output_schema":{"properties":{"count":{"type":"integer"}}}};b={"input_schema":{"properties":{"count":{"type":"integer"}}}};assert compare_agents(a,b)["compatible"]
def test_compatibility_type_mismatch():
 a={"output_schema":{"properties":{"count":{"type":"string"}}}};b={"input_schema":{"properties":{"count":{"type":"integer"}}}};assert not compare_agents(a,b)["compatible"]
