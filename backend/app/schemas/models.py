from typing import Any, Literal
from pydantic import BaseModel, Field
class AgentCreate(BaseModel):
 name:str=Field(min_length=2,max_length=100)
 language:str
 framework:str="Custom"
 capabilities:list[str]=[]
 input_schema:dict[str,Any]={"type":"object","properties":{}}
 output_schema:dict[str,Any]={"type":"object","properties":{}}
 endpoint_url:str|None=None
class GenerateRequest(BaseModel):
 sender_agent_id:str
 receiver_agent_id:str
 requirements:str=Field(min_length=5,max_length=4000)
 communication_method:Literal["http_json","webhook_json","in_process_json"]="http_json"
class ValidateRequest(BaseModel): protocol:dict[str,Any]
class CompatibilityRequest(BaseModel): sender_agent_id:str; receiver_agent_id:str
class SimulateRequest(BaseModel): sender_agent_id:str; receiver_agent_id:str
