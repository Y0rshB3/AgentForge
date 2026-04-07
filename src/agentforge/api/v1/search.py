import logging
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.engine import async_session
from agentforge.db.models.project import Project
from agentforge.db.models.task import Task

logger = logging.getLogger(__name__)

router = APIRouter(tags=["search"])


class SearchProject(BaseModel):
    id: UUID
    name: str
    description: str | None
    model_config = {"from_attributes": True}


class SearchTask(BaseModel):
    id: UUID
    title: str
    status: str
    model_config = {"from_attributes": True}


class SearchResults(BaseModel):
    projects: list[SearchProject]
    tasks: list[SearchTask]


@router.get("/search", response_model=SearchResults)
async def search(q: str, db: AsyncSession = Depends(get_db)):
    pattern = f"%{q}%"

    projects_q = await db.execute(
        select(Project)
        .where(or_(Project.name.ilike(pattern), Project.description.ilike(pattern)))
        .limit(10)
    )
    tasks_q = await db.execute(
        select(Task)
        .where(Task.title.ilike(pattern))
        .limit(10)
    )

    return SearchResults(
        projects=projects_q.scalars().all(),
        tasks=tasks_q.scalars().all(),
    )


@router.get("/search/rag")
async def search_rag(q: str, project_id: UUID, n_results: int = 10):
    """Busca en el índice RAG del proyecto y devuelve chunks relevantes."""
    from agentforge.rag.client import chroma_manager
    from agentforge.rag.embeddings import get_embeddings

    collection_name = f"project_{str(project_id).replace('-', '_')}"

    try:
        col = chroma_manager.client.get_collection(collection_name)
    except Exception:
        # Try repo-level collection
        try:
            from agentforge.db.models.repository import Repository
            async with async_session() as db:
                result = await db.execute(
                    select(Repository).where(Repository.project_id == project_id).limit(1)
                )
                repo = result.scalar_one_or_none()
                if repo:
                    col = chroma_manager.client.get_collection(f"project_{str(repo.id).replace('-', '_')}")
                else:
                    return {"files": [], "chunks": [], "file_count": 0, "context_text": ""}
        except Exception:
            return {"files": [], "chunks": [], "file_count": 0, "context_text": ""}

    if col.count() == 0:
        return {"files": [], "chunks": [], "file_count": 0, "context_text": ""}

    try:
        embeddings = await get_embeddings([q])
        results = col.query(query_embeddings=embeddings, n_results=min(n_results, col.count()))

        files = set()
        chunks = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
            strict=False,
        ):
            score = round(1 - dist, 3)
            file_path = meta.get("file_path", "")
            files.add(file_path)
            chunks.append({
                "file_path": file_path,
                "content": doc[:500],
                "score": score,
                "language": meta.get("language", ""),
            })

        # Build context text for LLM
        context_parts = ["Relevant files from the project (from RAG search):"]
        seen_files = set()
        for c in chunks:
            if c["file_path"] not in seen_files:
                seen_files.add(c["file_path"])
                context_parts.append(f"\n--- {c['file_path']} (score: {c['score']}) ---")
                context_parts.append(c["content"])

        return {
            "files": sorted(files),
            "chunks": chunks,
            "file_count": len(files),
            "context_text": "\n".join(context_parts),
        }
    except Exception as e:
        logger.warning("RAG search failed: %s", e)
        return {"files": [], "chunks": [], "file_count": 0, "context_text": ""}
