from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.schemas.models import AgentCreate
from app.services.repository import save_agent_record

_AGENTS: dict[str, dict[str, Any]] = {}


def list_agents() -> list[dict[str, Any]]:
    return list(_AGENTS.values())


def get_agent(agent_id: str) -> dict[str, Any]:
    if agent_id not in _AGENTS:
        raise KeyError(f"Agent '{agent_id}' was not found.")
    return _AGENTS[agent_id]


def create_agent(data: AgentCreate) -> dict[str, Any]:
    item = data.model_dump()
    item.update(
        id=str(uuid4()),
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    _AGENTS[item["id"]] = item
    save_agent_record(item)
    return item


def seed_examples() -> None:
    if _AGENTS:
        return
    create_agent(
        AgentCreate(
            name="Python Research Data Agent",
            language="Python",
            framework="FastAPI",
            role="producer",
            capabilities=["data_analysis", "statistical_summary"],
            supported_formats=["application/json"],
            auth_scheme="none",
            input_schema={"type": "object", "properties": {"dataset": {"type": "array"}}},
            output_schema={
                "type": "object",
                "properties": {"summary": {"type": "object"}, "metrics": {"type": "object"}},
            },
        )
    )
    create_agent(
        AgentCreate(
            name="JavaScript Report Generation Agent",
            language="JavaScript",
            framework="Node.js",
            role="consumer",
            capabilities=["report_generation", "visualization"],
            supported_formats=["application/json"],
            auth_scheme="none",
            input_schema={
                "type": "object",
                "properties": {"summary": {"type": "object"}, "metrics": {"type": "object"}},
            },
            output_schema={
                "type": "object",
                "properties": {"report": {"type": "string"}, "generated_at": {"type": "string"}},
            },
        )
    )
