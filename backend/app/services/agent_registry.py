from uuid import uuid4
from datetime import datetime,timezone
from app.schemas.models import AgentCreate
_AGENTS={}
def list_agents(): return list(_AGENTS.values())
def get_agent(agent_id):
 if agent_id not in _AGENTS: raise KeyError(f"Agent '{agent_id}' was not found.")
 return _AGENTS[agent_id]
def create_agent(data):
 item=data.model_dump();item.update(id=str(uuid4()),created_at=datetime.now(timezone.utc).isoformat());_AGENTS[item["id"]]=item;return item
def seed_examples():
 if _AGENTS:return
 create_agent(AgentCreate(name="Python Research Data Agent",language="Python",framework="FastAPI",capabilities=["data_analysis","statistical_summary"],input_schema={"type":"object","properties":{"dataset":{"type":"array"}}},output_schema={"type":"object","properties":{"summary":{"type":"object"},"metrics":{"type":"object"}}}))
 create_agent(AgentCreate(name="JavaScript Report Generation Agent",language="JavaScript",framework="Node.js",capabilities=["report_generation","visualization"],input_schema={"type":"object","properties":{"summary":{"type":"object"},"metrics":{"type":"object"}}},output_schema={"type":"object","properties":{"report":{"type":"string"},"generated_at":{"type":"string"}}}))
