import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.repository import ConnectionType, GitPlatform, Repository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/repositories", tags=["repositories"])


class RepositoryCreate(BaseModel):
    project_id: UUID
    name: str
    repo_url: str
    default_branch: str = "main"
    git_platform: GitPlatform = GitPlatform.GITHUB
    connection_type: ConnectionType = ConnectionType.HTTPS
    local_path: str | None = None
    description: str | None = None


class RepositoryResponse(BaseModel):
    id: UUID
    project_id: UUID
    name: str
    repo_url: str
    default_branch: str
    git_platform: GitPlatform
    connection_type: ConnectionType
    local_path: str | None
    description: str | None
    rag_indexed: bool

    model_config = {"from_attributes": True}


@router.post("/", response_model=RepositoryResponse, status_code=201)
async def create_repository(payload: RepositoryCreate, db: AsyncSession = Depends(get_db)):
    repo = Repository(
        project_id=payload.project_id,
        name=payload.name,
        repo_url=payload.repo_url,
        default_branch=payload.default_branch,
        git_platform=payload.git_platform,
        connection_type=payload.connection_type,
        local_path=payload.local_path,
        description=payload.description,
    )
    db.add(repo)
    await db.commit()
    await db.refresh(repo)
    return repo


@router.get("/by-project/{project_id}", response_model=list[RepositoryResponse])
async def list_repositories(project_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Repository).where(Repository.project_id == project_id).order_by(Repository.created_at)
    )
    return result.scalars().all()


@router.get("/{repo_id}", response_model=RepositoryResponse)
async def get_repository(repo_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Repository).where(Repository.id == repo_id))
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return repo


@router.delete("/{repo_id}", status_code=204)
async def delete_repository(repo_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Repository).where(Repository.id == repo_id))
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    await db.delete(repo)
    await db.commit()


async def _run_repo_scan(repo_id: str, scan_path: str, since_timestamp: float | None = None) -> None:
    import datetime

    from agentforge.db.engine import async_session
    from agentforge.rag.scanner import ProjectScanner

    scanner = ProjectScanner(repo_id, scan_path)
    chunks = await scanner.scan(since_timestamp=since_timestamp)
    logger.info("Repo scan completed: %d chunks for %s", chunks, repo_id)

    async with async_session() as db:
        result = await db.execute(select(Repository).where(Repository.id == repo_id))
        repo = result.scalar_one_or_none()
        if repo:
            repo.rag_indexed = True
            repo.rag_collection_name = f"repo_{repo_id.replace('-', '_')}"
            repo.last_scan_at = datetime.datetime.now()
            await db.commit()


@router.post("/{repo_id}/scan")
async def scan_repository(
    repo_id: UUID,
    background_tasks: BackgroundTasks,
    incremental: bool = False,
    db: AsyncSession = Depends(get_db),
):
    import os

    from agentforge.api.v1.worker_ws import get_connected_workers

    result = await db.execute(select(Repository).where(Repository.id == repo_id))
    repo = result.scalar_one_or_none()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Determinar path del scan: local_path tiene prioridad
    if repo.local_path:
        scan_path = repo.local_path
    else:
        from agentforge.config import settings
        repo_name = repo.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        scan_path = f"{settings.workspace_dir}/{repo_name}"

    # Repos locales SIEMPRE requieren un worker conectado
    # El server nunca lee el filesystem directo por seguridad
    if repo.local_path or repo.connection_type == ConnectionType.LOCAL:
        workers = get_connected_workers()
        if not workers:
            raise HTTPException(
                status_code=400,
                detail="No worker connected. Local repos require a worker to scan. "
                "Run 'agentforge connect' on the machine where the repo is located.",
            )
        # Delegar scan al worker via WebSocket
        from agentforge.api.v1.worker_ws import send_to_worker
        sent = await send_to_worker({
            "type": "scan_request",
            "repo_id": str(repo.id),
            "local_path": scan_path,
            "incremental": incremental,
        })
        if not sent:
            raise HTTPException(status_code=503, detail="Failed to send scan request to worker. Try again.")
        return {"message": "Scan delegated to worker", "repo_id": str(repo.id)}

    # Repos remotos (SSH/HTTPS) — el server los clona en workspaces/
    if not os.path.exists(scan_path):
        raise HTTPException(
            status_code=400,
            detail=f"Repository not cloned at '{scan_path}'. "
            "The server needs to clone it first.",
        )

    since = repo.last_scan_at.timestamp() if incremental and repo.last_scan_at else None

    background_tasks.add_task(_run_repo_scan, str(repo.id), scan_path, since)
    mode = "incremental" if since else "full"
    return {"message": f"Scan started ({mode})", "repo_id": str(repo.id)}
