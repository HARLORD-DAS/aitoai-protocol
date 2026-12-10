from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime,timezone
from uuid import uuid4
from app.core.config import CORS_ORIGINS
from app.schemas.models import AgentCreate,GenerateRequest,ValidateRequest,CompatibilityRequest,SimulateRequest
from app.services.agent_registry import list_agents,create_agent,get_agent,seed_examples
from app.engines.protocol_generator import generate_protocol
from app.engines.protocol_validator import validate_protocol
from app.engines.compatibility_engine import compare_agents
from app.services.llm_service import llm_status
from app.services.supabase_client import get_supabase_status
seed_examples();app=FastAPI(title="AI-to-AI Protocol Generator API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=CORS_ORIGINS,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
receiver_app=FastAPI(title="Local demonstration receiver")
@receiver_app.post("/receive")
async def receive(payload:dict):
 from app.services.communication_engine import receive_report
 if not payload.get("message_id") or not isinstance(payload.get("payload"),dict):raise HTTPException(422,"Invalid message envelope.")
 return receive_report(payload)
_PROTOCOLS=[];_LOGS=[]
@app.get("/health")
def health():return {"status":"ok","service":"AIPG API","version":"1.0.0","llm":llm_status(),"persistence":get_supabase_status()}
@app.post("/agents")
def add_agent(body:AgentCreate):return create_agent(body)
@app.get("/agents")
def agents():return list_agents()
@app.post("/generate")
def generate(body:GenerateRequest):
 try:s=get_agent(body.sender_agent_id);r=get_agent(body.receiver_agent_id)
 except KeyError as e:raise HTTPException(404,str(e))
 if s["id"]==r["id"]:raise HTTPException(422,"Sender and receiver must differ.")
 p=generate_protocol(s,r,body.requirements,body.communication_method);v=validate_protocol(p);_PROTOCOLS.insert(0,{"id":str(uuid4()),"protocol_id":p["protocol_id"],"name":p["name"],"sender_name":s["name"],"receiver_name":r["name"],"version":p["version"],"validation_status":"valid" if v["valid"] else "invalid","created_at":p["created_at"],"protocol":p});return p
@app.post("/validate")
def validate(body:ValidateRequest):return validate_protocol(body.protocol)
@app.post("/compatibility")
def compatibility(body:CompatibilityRequest):
 try:return compare_agents(get_agent(body.sender_agent_id),get_agent(body.receiver_agent_id))
 except KeyError as e:raise HTTPException(404,str(e))
@app.post("/simulate")
async def simulate(body:SimulateRequest):
 from app.services.simulator import run_simulation
 try:result=await run_simulation(body.sender_agent_id,body.receiver_agent_id);s=get_agent(body.sender_agent_id);r=get_agent(body.receiver_agent_id)
 except KeyError as e:raise HTTPException(404,str(e))
 _LOGS.insert(0,{"id":result["simulation_id"],"event":"Agent message exchange","sender_name":s["name"],"receiver_name":r["name"],"status":result["status"],"created_at":datetime.now(timezone.utc).isoformat(),"steps":result["steps"]})
 if result.get("protocol"):
  p=result["protocol"];_PROTOCOLS.insert(0,{"id":str(uuid4()),"protocol_id":p["protocol_id"],"name":p["name"],"sender_name":s["name"],"receiver_name":r["name"],"version":p["version"],"validation_status":"valid","created_at":p["created_at"],"protocol":p})
 return result
@app.get("/protocols")
def protocols():return _PROTOCOLS
@app.get("/logs")
def logs():return _LOGS
