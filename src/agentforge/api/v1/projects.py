import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.project import Project
from agentforge.db.models.project_team import ProjectTeam
from agentforge.db.models.team import Team

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class ShareProject(BaseModel):
    team_id: UUID


class ProjectTeamResponse(BaseModel):
    id: UUID
    team_id: UUID
    team_name: str
    member_count: int


class RepoInfo(BaseModel):
    id: UUID
    name: str
    repo_url: str
    git_platform: str
    connection_type: str
    rag_indexed: bool

    model_config = {"from_attributes": True}


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    repositories: list[RepoInfo] = []

    model_config = {"from_attributes": True}


@router.post("/", response_model=ProjectResponse, status_code=201)
async def create_project(payload: ProjectCreate, db: AsyncSession = Depends(get_db)):
    project = Project(name=payload.name, description=payload.description)
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/", response_model=list[ProjectResponse])
async def list_projects(name: str | None = None, db: AsyncSession = Depends(get_db)):
    query = select(Project)
    if name:
        query = query.where(Project.name == name)
    result = await db.execute(query.order_by(Project.created_at.desc()))
    return result.scalars().all()


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: UUID, payload: ProjectUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description
    await db.commit()
    await db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.delete(project)
    await db.commit()


# --- Project Teams (compartir proyecto con equipos) ---


@router.get("/{project_id}/teams", response_model=list[ProjectTeamResponse])
async def list_project_teams(project_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProjectTeam, Team)
        .join(Team, ProjectTeam.team_id == Team.id)
        .where(ProjectTeam.project_id == project_id)
    )
    rows = result.all()
    out = []
    for pt, team in rows:
        out.append(ProjectTeamResponse(
            id=pt.id,
            team_id=team.id,
            team_name=team.name,
            member_count=len(team.members),
        ))
    return out


@router.post("/{project_id}/teams", status_code=201)
async def share_with_team(project_id: UUID, payload: ShareProject, db: AsyncSession = Depends(get_db)):
    # Verificar proyecto existe
    proj = await db.execute(select(Project).where(Project.id == project_id))
    if not proj.scalar_one_or_none():
        raise HTTPException(404, "Project not found")
    # Verificar equipo existe
    team = await db.execute(select(Team).where(Team.id == payload.team_id))
    if not team.scalar_one_or_none():
        raise HTTPException(404, "Team not found")
    # Verificar no duplicado
    existing = await db.execute(
        select(ProjectTeam).where(
            ProjectTeam.project_id == project_id,
            ProjectTeam.team_id == payload.team_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "Team already shared with this project")
    pt = ProjectTeam(project_id=project_id, team_id=payload.team_id)
    db.add(pt)
    await db.commit()
    return {"message": "Project shared with team", "team_id": str(payload.team_id)}


@router.delete("/{project_id}/teams/{team_id}", status_code=204)
async def unshare_team(project_id: UUID, team_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProjectTeam).where(
            ProjectTeam.project_id == project_id,
            ProjectTeam.team_id == team_id,
        )
    )
    pt = result.scalar_one_or_none()
    if not pt:
        raise HTTPException(404, "Team not linked to this project")
    await db.delete(pt)
    await db.commit()
