from typing import Any, Literal
from pydantic import BaseModel, Field


class AgentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    language: str = Field(min_length=1, max_length=50)
    framework: str = "Custom"
    role: str = "general"
    capabilities: list[str] = Field(default_factory=list)
    supported_formats: list[str] = Field(default_factory=lambda: ["application/json"])
    auth_scheme: Literal["none", "bearer", "api_key", "oauth2"] = "none"
    input_schema: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    output_schema: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    endpoint_url: str | None = None


class GenerateRequest(BaseModel):
    sender_agent_id: str
    receiver_agent_id: str
    requirements: str = Field(min_length=5, max_length=4000)
    communication_method: Literal["http_json", "webhook_json", "in_process_json"] = "http_json"


class AIGenerateRequest(BaseModel):
    task_description: str = Field(min_length=5, max_length=4000)
    sender_agent_id: str | None = None
    receiver_agent_id: str | None = None
    communication_method: Literal["http_json", "webhook_json", "in_process_json"] | None = None
    use_llm: bool = True


class ValidateRequest(BaseModel):
    protocol: dict[str, Any]


class CompatibilityRequest(BaseModel):
    sender_agent_id: str
    receiver_agent_id: str


class MLPredictRequest(BaseModel):
    sender_agent_id: str
    receiver_agent_id: str
    requirements: str = ""
    communication_method: Literal["http_json", "webhook_json", "in_process_json"] = "http_json"


class MLTrainRequest(BaseModel):
    num_samples: int = Field(default=600, ge=120, le=5000)
    epochs: int = Field(default=25, ge=5, le=100)
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)
    random_state: int = 42
    dataset: list[dict[str, Any]] | None = None


class SimulateRequest(BaseModel):
    sender_agent_id: str
    receiver_agent_id: str
    protocol: dict[str, Any] | None = None
