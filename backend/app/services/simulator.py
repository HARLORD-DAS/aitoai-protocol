from uuid import uuid4
import httpx
from app.services.communication_engine import make_message
from app.engines.protocol_validator import validate_protocol
from app.engines.compatibility_engine import compare_agents
from app.services.agent_registry import get_agent
from app.engines.protocol_generator import generate_protocol
from app.main import receiver_app
async def run_simulation(sender_id,receiver_id):
 sender=get_agent(sender_id);receiver=get_agent(receiver_id);p=generate_protocol(sender,receiver,"Transfer research data for report generation.","http_json");v=validate_protocol(p)
 steps=[{"name":"Agent A creates structured data","success":True,"message":"Created JSON research summary and metrics."},{"name":"Protocol engine validates contract","success":v["valid"],"message":"Validation passed." if v["valid"] else "; ".join(v["errors"])}]
 if not v["valid"]:return {"simulation_id":str(uuid4()),"status":"failed","steps":steps,"response":None}
 c=compare_agents(sender,receiver)
 if not c["compatible"]:steps.append({"name":"Compatibility check","success":False,"message":"; ".join(c["suggestions"])});return {"simulation_id":str(uuid4()),"status":"failed","steps":steps,"response":None}
 message=make_message(p)
 try:
  async with httpx.AsyncClient(transport=httpx.ASGITransport(app=receiver_app),base_url="http://receiver.local",timeout=10) as client:r=await client.post("/receive",json=message)
  r.raise_for_status();steps += [{"name":"HTTP/JSON transport","success":True,"message":f"Receiver returned HTTP {r.status_code}."},{"name":"Agent B processes request","success":True,"message":"Receiver parsed message and generated report."}]
  return {"simulation_id":str(uuid4()),"status":"success","steps":steps,"response":r.json(),"message":message,"protocol":p}
 except Exception as e:steps.append({"name":"HTTP/JSON transport","success":False,"message":str(e)});return {"simulation_id":str(uuid4()),"status":"failed","steps":steps,"response":None,"message":message,"protocol":p}
