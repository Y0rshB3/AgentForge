import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.project import Project
from agentforge.db.models.project_agent import AgentRole, ProjectAgent
from agentforge.db.models.repository import Repository
from agentforge.llm.router import DEFAULT_AGENT_CONFIGS, llm_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects/{project_id}/agents", tags=["project-agents"])

BUILT_IN_AGENTS = [
    {"type": "leader", "label": "Leader", "description": "Orchestrates the pipeline, plans and dispatches tasks"},
    {"type": "backend", "label": "Backend", "description": "Generates backend code, APIs, database logic"},
    {"type": "frontend", "label": "Frontend", "description": "Builds UI components, pages, styling"},
    {"type": "qa", "label": "QA", "description": "Writes tests, runs Playwright, visual regression"},
    {"type": "auditor", "label": "Auditor", "description": "Code review, security audit, quality gate"},
]


class ProjectAgentCreate(BaseModel):
    agent_type: str
    role: AgentRole = AgentRole.sub_agent
    model_id: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    custom_prompt: str | None = None


class ProjectAgentUpdate(BaseModel):
    role: AgentRole | None = None
    model_id: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    is_active: bool | None = None
    custom_prompt: str | None = None


class ProjectAgentResponse(BaseModel):
    id: UUID
    agent_type: str
    role: str
    model_id: str | None
    temperature: float | None
    max_tokens: int | None
    is_active: bool
    is_global: bool = False
    custom_prompt: str | None
    skills_override: list | None = None
    default_model_id: str | None = None

    model_config = {"from_attributes": True}


class AutoGenerateRequest(BaseModel):
    task_description: str | None = None


@router.get("/available")
async def list_available_agents():
    """Lista agentes disponibles (built-in + plugins)."""
    from agentforge.plugins.registry import plugin_registry

    agents = list(BUILT_IN_AGENTS)
    for name in plugin_registry.list_agents():
        agents.append({"type": name, "label": name.title(), "description": "Custom plugin agent"})
    return agents


@router.get("/", response_model=list[ProjectAgentResponse])
async def list_project_agents(project_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProjectAgent)
        .where(ProjectAgent.project_id == project_id)
        .order_by(ProjectAgent.role, ProjectAgent.agent_type)
    )
    agents = result.scalars().all()
    out = []
    for a in agents:
        default_cfg = DEFAULT_AGENT_CONFIGS.get(a.agent_type)
        out.append(ProjectAgentResponse(
            id=a.id,
            agent_type=a.agent_type,
            role=a.role.value,
            model_id=a.model_id,
            temperature=a.temperature,
            max_tokens=a.max_tokens,
            is_active=a.is_active,
            custom_prompt=a.custom_prompt,
            default_model_id=default_cfg.model_id if default_cfg else None,
        ))
    return out


@router.post("/", response_model=ProjectAgentResponse, status_code=201)
async def add_agent_to_project(
    project_id: UUID,
    payload: ProjectAgentCreate,
    db: AsyncSession = Depends(get_db),
):
    proj = await db.execute(select(Project).where(Project.id == project_id))
    if not proj.scalar_one_or_none():
        raise HTTPException(404, "Project not found")

    existing = await db.execute(
        select(ProjectAgent).where(
            ProjectAgent.project_id == project_id,
            ProjectAgent.agent_type == payload.agent_type,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Agent '{payload.agent_type}' already assigned to this project")

    # Solo puede haber un leader
    if payload.role == AgentRole.leader:
        current_leader = await db.execute(
            select(ProjectAgent).where(
                ProjectAgent.project_id == project_id,
                ProjectAgent.role == AgentRole.leader,
            )
        )
        if current_leader.scalar_one_or_none():
            raise HTTPException(409, "Project already has a leader. Remove it first or change its role.")

    agent = ProjectAgent(
        project_id=project_id,
        agent_type=payload.agent_type,
        role=payload.role,
        model_id=payload.model_id,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        custom_prompt=payload.custom_prompt,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    default_cfg = DEFAULT_AGENT_CONFIGS.get(agent.agent_type)
    return ProjectAgentResponse(
        id=agent.id,
        agent_type=agent.agent_type,
        role=agent.role.value,
        model_id=agent.model_id,
        temperature=agent.temperature,
        max_tokens=agent.max_tokens,
        is_active=agent.is_active,
        custom_prompt=agent.custom_prompt,
        default_model_id=default_cfg.model_id if default_cfg else None,
    )


@router.put("/{agent_id}", response_model=ProjectAgentResponse)
async def update_project_agent(
    project_id: UUID,
    agent_id: UUID,
    payload: ProjectAgentUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectAgent).where(ProjectAgent.id == agent_id, ProjectAgent.project_id == project_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent not found in this project")

    if payload.role is not None:
        if payload.role == AgentRole.leader:
            current_leader = await db.execute(
                select(ProjectAgent).where(
                    ProjectAgent.project_id == project_id,
                    ProjectAgent.role == AgentRole.leader,
                    ProjectAgent.id != agent_id,
                )
            )
            if current_leader.scalar_one_or_none():
                raise HTTPException(409, "Project already has a leader")
        agent.role = payload.role
    if payload.model_id is not None:
        agent.model_id = payload.model_id
    if payload.temperature is not None:
        agent.temperature = payload.temperature
    if payload.max_tokens is not None:
        agent.max_tokens = payload.max_tokens
    if payload.is_active is not None:
        agent.is_active = payload.is_active
    if payload.custom_prompt is not None:
        agent.custom_prompt = payload.custom_prompt

    await db.commit()
    await db.refresh(agent)

    default_cfg = DEFAULT_AGENT_CONFIGS.get(agent.agent_type)
    return ProjectAgentResponse(
        id=agent.id,
        agent_type=agent.agent_type,
        role=agent.role.value,
        model_id=agent.model_id,
        temperature=agent.temperature,
        max_tokens=agent.max_tokens,
        is_active=agent.is_active,
        custom_prompt=agent.custom_prompt,
        default_model_id=default_cfg.model_id if default_cfg else None,
    )


@router.delete("/{agent_id}", status_code=204)
async def remove_agent_from_project(
    project_id: UUID,
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectAgent).where(ProjectAgent.id == agent_id, ProjectAgent.project_id == project_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent not found in this project")
    await db.delete(agent)
    await db.commit()


@router.put("/{agent_id}/toggle-global")
async def toggle_global(project_id: UUID, agent_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProjectAgent).where(ProjectAgent.id == agent_id, ProjectAgent.project_id == project_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent not found")
    agent.is_global = not agent.is_global
    await db.commit()
    return {"is_global": agent.is_global}


@router.post("/auto-generate")
async def auto_generate_team(
    project_id: UUID,
    payload: AutoGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    """AI analiza el proyecto y sugiere/crea automáticamente el equipo de agentes."""
    # Cargar info del proyecto
    proj_result = await db.execute(select(Project).where(Project.id == project_id))
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(404, "Project not found")

    repos_result = await db.execute(
        select(Repository).where(Repository.project_id == project_id)
    )
    repos = repos_result.scalars().all()

    # Construir contexto
    repo_info = ", ".join([f"{r.name} ({r.git_platform.value})" for r in repos]) or "no repos yet"
    task_desc = payload.task_description or project.description or ""

    prompt = f"""Analyze this project and recommend which agents should work on it.

Project: {project.name}
Description: {task_desc}
Repositories: {repo_info}

Available agent types:
- leader: Orchestrates the pipeline, plans and dispatches subtasks
- backend: Generates backend code, APIs, database logic, services
- frontend: Builds UI components, pages, styling, client logic
- qa: Writes tests, runs Playwright browser tests, visual regression
- auditor: Code review, security audit, quality gate before PRs
- security: Specialized security scanning, OWASP checks, dependency audit
- devops: Docker, CI/CD, infrastructure, deployment scripts
- documentation: Generates docs, READMEs, API docs, ADRs

Respond ONLY with a JSON array. Each element must have:
- "agent_type": one of the types above
- "role": "leader" (exactly one) or "sub_agent"
- "reason": brief reason why this agent is needed
- "optional": true if the agent is nice-to-have, false if essential

Example: [{{"agent_type":"leader","role":"leader","reason":"Orchestrates all tasks","optional":false}}]
"""

    try:
        response = await llm_router.completion_text(
            messages=[{"role": "user", "content": prompt}],
        )
        # Parse JSON from response
        text = response.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        suggestions = json.loads(text)
    except Exception as e:
        logger.exception("AI auto-generate failed")
        raise HTTPException(500, f"AI analysis failed: {e}") from e

    # Verificar agentes existentes
    existing = await db.execute(
        select(ProjectAgent).where(ProjectAgent.project_id == project_id)
    )
    existing_types = {a.agent_type for a in existing.scalars().all()}

    created = []
    for s in suggestions:
        agent_type = s.get("agent_type", "")
        if agent_type in existing_types:
            continue
        role = AgentRole.leader if s.get("role") == "leader" else AgentRole.sub_agent
        # Solo un leader
        if role == AgentRole.leader and "leader" in existing_types:
            role = AgentRole.sub_agent

        agent = ProjectAgent(
            project_id=project_id,
            agent_type=agent_type,
            role=role,
            is_active=not s.get("optional", False),
        )
        db.add(agent)
        existing_types.add(agent_type)
        created.append({
            "agent_type": agent_type,
            "role": role.value,
            "reason": s.get("reason", ""),
            "optional": s.get("optional", False),
            "is_active": agent.is_active,
        })

    await db.commit()
    return {"created": created, "total": len(created)}
