from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agentforge.plugins.registry import plugin_registry

router = APIRouter(prefix="/plugins", tags=["plugins"])


class PluginAgentRegister(BaseModel):
    module: str
    class_name: str
    model: str | None = None
    description: str = ""


@router.get("/agents")
async def list_plugin_agents():
    return {"agents": plugin_registry.list_agents()}


@router.put("/agents/{agent_name}")
async def register_plugin_agent(agent_name: str, payload: PluginAgentRegister):
    try:
        plugin_registry.register_agent(
            name=agent_name,
            module=payload.module,
            class_name=payload.class_name,
            model=payload.model,
            description=payload.description,
        )
        return {"message": f"Agent '{agent_name}' registered", "name": agent_name}
    except (TypeError, ImportError) as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.delete("/agents/{agent_name}")
async def unregister_plugin_agent(agent_name: str):
    if not plugin_registry.has_agent(agent_name):
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found")
    plugin_registry.unregister_agent(agent_name)
    return {"message": f"Agent '{agent_name}' unregistered"}
