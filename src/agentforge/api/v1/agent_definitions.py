import json
import logging
from uuid import UUID

import yaml
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.agent_definition import AgentCategory, AgentDefinition, DefinitionSource
from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agent-definitions", tags=["agent-definitions"])


# --- Schemas ---

class SkillItem(BaseModel):
    name: str
    description: str = ""


class AgentDefCreate(BaseModel):
    name: str
    display_name: str
    description: str = ""
    category: AgentCategory = AgentCategory.custom
    system_prompt: str = ""
    skills: list[SkillItem] = []
    model_id: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    is_global: bool = False
    is_optional: bool = True
    source: DefinitionSource = DefinitionSource.form
    yaml_content: str | None = None


class AgentDefUpdate(BaseModel):
    display_name: str | None = None
    description: str | None = None
    category: AgentCategory | None = None
    system_prompt: str | None = None
    skills: list[SkillItem] | None = None
    model_id: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    is_global: bool | None = None
    is_active: bool | None = None
    is_optional: bool | None = None
    yaml_content: str | None = None


class AgentDefResponse(BaseModel):
    id: UUID
    name: str
    display_name: str
    description: str
    category: str
    system_prompt: str
    skills: list | None
    model_id: str | None
    temperature: float | None
    max_tokens: int | None
    is_global: bool
    is_active: bool
    is_optional: bool
    source: str
    yaml_content: str | None

    model_config = {"from_attributes": True}


class YamlCreateRequest(BaseModel):
    yaml_content: str


class AiGenerateRequest(BaseModel):
    description: str  # "Necesito un agente que revise seguridad OWASP..."


class RawDocumentRequest(BaseModel):
    content: str  # Raw markdown/text document defining an agent


# --- CRUD ---

@router.get("/", response_model=list[AgentDefResponse])
async def list_definitions(
    category: AgentCategory | None = None,
    global_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    query = select(AgentDefinition)
    if category:
        query = query.where(AgentDefinition.category == category)
    if global_only:
        query = query.where(AgentDefinition.is_global == True)  # noqa: E712
    result = await db.execute(query.order_by(AgentDefinition.created_at.desc()))
    return result.scalars().all()


@router.post("/", response_model=AgentDefResponse, status_code=201)
async def create_definition(payload: AgentDefCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(AgentDefinition).where(AgentDefinition.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Agent '{payload.name}' already exists")

    agent = AgentDefinition(
        name=payload.name,
        display_name=payload.display_name,
        description=payload.description,
        category=payload.category,
        system_prompt=payload.system_prompt,
        skills=[s.model_dump() for s in payload.skills] if payload.skills else [],
        model_id=payload.model_id,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        is_global=payload.is_global,
        is_optional=payload.is_optional,
        source=payload.source,
        yaml_content=payload.yaml_content,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.post("/from-yaml", response_model=AgentDefResponse, status_code=201)
async def create_from_yaml(payload: YamlCreateRequest, db: AsyncSession = Depends(get_db)):
    """Crea un agente a partir de una definición YAML (estilo agents.md)."""
    try:
        data = yaml.safe_load(payload.yaml_content)
    except yaml.YAMLError as e:
        raise HTTPException(400, f"Invalid YAML: {e}") from e

    if not isinstance(data, dict):
        raise HTTPException(400, "YAML must be a mapping with agent fields")

    name = data.get("name", "").strip().lower().replace(" ", "-")
    if not name:
        raise HTTPException(400, "YAML must contain 'name' field")

    existing = await db.execute(select(AgentDefinition).where(AgentDefinition.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Agent '{name}' already exists")

    skills_raw = data.get("skills", [])
    skills = []
    for s in skills_raw:
        if isinstance(s, str):
            skills.append({"name": s, "description": ""})
        elif isinstance(s, dict):
            skills.append({"name": s.get("name", ""), "description": s.get("description", "")})

    cat = data.get("category", "custom")
    try:
        category = AgentCategory(cat)
    except ValueError:
        category = AgentCategory.custom

    agent = AgentDefinition(
        name=name,
        display_name=data.get("display_name", data.get("name", name)),
        description=data.get("description", ""),
        category=category,
        system_prompt=data.get("system_prompt", data.get("prompt", "")),
        skills=skills,
        model_id=data.get("model_id", data.get("model")),
        temperature=data.get("temperature"),
        max_tokens=data.get("max_tokens"),
        is_global=data.get("is_global", False),
        is_optional=data.get("is_optional", True),
        source=DefinitionSource.yaml,
        yaml_content=payload.yaml_content,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.get("/{agent_id}", response_model=AgentDefResponse)
async def get_definition(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentDefinition).where(AgentDefinition.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent definition not found")
    return agent


@router.put("/{agent_id}", response_model=AgentDefResponse)
async def update_definition(agent_id: UUID, payload: AgentDefUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentDefinition).where(AgentDefinition.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent definition not found")

    for field in ["display_name", "description", "category", "system_prompt", "model_id",
                  "temperature", "max_tokens", "is_global", "is_active", "is_optional", "yaml_content"]:
        val = getattr(payload, field, None)
        if val is not None:
            setattr(agent, field, val)
    if payload.skills is not None:
        agent.skills = [s.model_dump() for s in payload.skills]

    await db.commit()
    await db.refresh(agent)
    return agent


@router.delete("/{agent_id}", status_code=204)
async def delete_definition(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentDefinition).where(AgentDefinition.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent definition not found")
    await db.delete(agent)
    await db.commit()


@router.put("/{agent_id}/toggle-global", response_model=AgentDefResponse)
async def toggle_global(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentDefinition).where(AgentDefinition.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent definition not found")
    agent.is_global = not agent.is_global
    await db.commit()
    await db.refresh(agent)
    return agent


@router.post("/from-ai", response_model=AgentDefResponse, status_code=201)
async def create_from_ai(payload: AiGenerateRequest, db: AsyncSession = Depends(get_db)):
    """AI genera la definición completa de un agente a partir de una descripción en lenguaje natural."""
    prompt = f"""Based on this description, generate a complete agent definition as JSON.

User request: "{payload.description}"

Respond ONLY with valid JSON (no markdown, no explanation):
{{
  "name": "lowercase-kebab-name",
  "display_name": "Human Readable Name",
  "description": "What this agent does",
  "category": "code|research|testing|review|devops|security|documentation|custom",
  "system_prompt": "Complete system prompt that defines the agent behavior...",
  "skills": [
    {{"name": "skill_name", "description": "What this skill does"}}
  ],
  "model_id": "anthropic/claude-sonnet-4-20250514",
  "temperature": 0.3,
  "max_tokens": 4096,
  "is_global": false,
  "is_optional": true
}}
"""

    try:
        response = await llm_router.completion_text(
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        data = json.loads(text)
    except Exception as e:
        logger.exception("AI agent generation failed")
        raise HTTPException(500, f"AI generation failed: {e}") from e

    name = data.get("name", "").strip().lower().replace(" ", "-")
    if not name:
        raise HTTPException(400, "AI failed to generate a valid agent name")

    existing = await db.execute(select(AgentDefinition).where(AgentDefinition.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Agent '{name}' already exists")

    skills = data.get("skills", [])
    cat = data.get("category", "custom")
    try:
        category = AgentCategory(cat)
    except ValueError:
        category = AgentCategory.custom

    agent = AgentDefinition(
        name=name,
        display_name=data.get("display_name", name),
        description=data.get("description", ""),
        category=category,
        system_prompt=data.get("system_prompt", ""),
        skills=skills,
        model_id=data.get("model_id"),
        temperature=data.get("temperature"),
        max_tokens=data.get("max_tokens"),
        is_global=data.get("is_global", False),
        is_optional=data.get("is_optional", True),
        source=DefinitionSource.form,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.post("/from-document", response_model=AgentDefResponse, status_code=201)
async def create_from_document(payload: RawDocumentRequest, db: AsyncSession = Depends(get_db)):
    """Crea un agente a partir de un documento raw (markdown, texto plano, etc).

    AI parsea el documento y extrae la definición del agente.
    """
    prompt = f"""Parse this document and extract an agent definition. The document may be in markdown,
plain text, YAML, or any format. Extract the agent's purpose, skills, and configuration.

Document:
---
{payload.content}
---

Respond ONLY with valid JSON:
{{
  "name": "lowercase-kebab-name",
  "display_name": "Human Readable Name",
  "description": "What this agent does",
  "category": "code|research|testing|review|devops|security|documentation|custom",
  "system_prompt": "Complete system prompt derived from the document...",
  "skills": [{{"name": "skill_name", "description": "What this skill does"}}],
  "model_id": "anthropic/claude-sonnet-4-20250514",
  "temperature": 0.3,
  "max_tokens": 4096,
  "is_global": false,
  "is_optional": true
}}
"""

    try:
        response = await llm_router.completion_text(
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        data = json.loads(text)
    except Exception as e:
        logger.exception("Document parsing failed")
        raise HTTPException(500, f"Document parsing failed: {e}") from e

    name = data.get("name", "").strip().lower().replace(" ", "-")
    if not name:
        raise HTTPException(400, "Could not extract agent name from document")

    existing = await db.execute(select(AgentDefinition).where(AgentDefinition.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Agent '{name}' already exists")

    skills = data.get("skills", [])
    cat = data.get("category", "custom")
    try:
        category = AgentCategory(cat)
    except ValueError:
        category = AgentCategory.custom

    agent = AgentDefinition(
        name=name,
        display_name=data.get("display_name", name),
        description=data.get("description", ""),
        category=category,
        system_prompt=data.get("system_prompt", ""),
        skills=skills,
        model_id=data.get("model_id"),
        temperature=data.get("temperature"),
        max_tokens=data.get("max_tokens"),
        is_global=data.get("is_global", False),
        is_optional=data.get("is_optional", True),
        source=DefinitionSource.yaml,
        yaml_content=payload.content,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent
