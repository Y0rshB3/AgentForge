from fastapi import APIRouter
from pydantic import BaseModel

from agentforge.llm.models import ModelConfig
from agentforge.llm.router import llm_router

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentModelUpdate(BaseModel):
    model_id: str
    temperature: float = 0.3
    max_tokens: int = 4096
    fallback_model: str | None = None


class AgentConfigResponse(BaseModel):
    agent_type: str
    model_id: str
    temperature: float
    max_tokens: int
    fallback_model: str | None


@router.get("/", response_model=list[AgentConfigResponse])
async def list_agent_configs():
    configs = llm_router.get_all_agent_configs()
    return [
        AgentConfigResponse(
            agent_type=agent_type,
            model_id=config.model_id,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            fallback_model=config.fallback_model,
        )
        for agent_type, config in configs.items()
    ]


@router.put("/{agent_type}/model")
async def update_agent_model(agent_type: str, payload: AgentModelUpdate):
    config = ModelConfig(
        model_id=payload.model_id,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        fallback_model=payload.fallback_model,
    )
    llm_router.set_agent_model(agent_type, config)
    return {"message": f"Model updated for agent {agent_type}", "model": payload.model_id}


@router.get("/hooks")
async def list_hooks():
    """Lista todos los hooks registrados en el event bus."""
    from agentforge.hooks.events import event_bus

    return {"hooks": event_bus.list_handlers()}
