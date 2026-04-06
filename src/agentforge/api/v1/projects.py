import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.project import GitPlatform, Project

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    name: str
    repo_url: str
    default_branch: str = "main"
    git_platform: GitPlatform = GitPlatform.GITHUB
    description: str | None = None


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    repo_url: str
    default_branch: str
    git_platform: GitPlatform
    description: str | None
    rag_indexed: bool

    model_config = {"from_attributes": True}


@router.post("/", response_model=ProjectResponse, status_code=201)
async def create_project(payload: ProjectCreate, db: AsyncSession = Depends(get_db)):
    project = Project(
        name=payload.name,
        repo_url=payload.repo_url,
        default_branch=payload.default_branch,
        git_platform=payload.git_platform,
        description=payload.description,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.get("/", response_model=list[ProjectResponse])
async def list_projects(
    name: str | None = None,
    db: AsyncSession = Depends(get_db),
):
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


async def _run_scan(project_id: str, repo_path: str) -> None:
    """Background task que ejecuta el escaneo RAG."""
    from agentforge.db.engine import async_session
    from agentforge.rag.scanner import ProjectScanner

    scanner = ProjectScanner(project_id, repo_path)
    chunks_count = await scanner.scan()
    logger.info("Scan completed: %d chunks indexed for project %s", chunks_count, project_id)

    async with async_session() as db:
        result = await db.execute(select(Project).where(Project.id == project_id))
        project = result.scalar_one_or_none()
        if project:
            project.rag_indexed = True
            project.rag_collection_name = f"project_{project_id.replace('-', '_')}"
            await db.commit()


@router.post("/{project_id}/scan")
async def scan_project(
    project_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # En Fase 1, el repo debe estar clonado previamente en workspace_dir
    from agentforge.config import settings

    repo_name = project.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
    repo_path = f"{settings.workspace_dir}/{repo_name}"

    background_tasks.add_task(_run_scan, str(project.id), repo_path)
    return {"message": "Scan started", "project_id": str(project.id)}
