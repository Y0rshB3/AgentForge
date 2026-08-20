"""Chat por tarea — el Leader analiza la tarea con RAG y conversa con el usuario."""

import datetime
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentforge.api.deps import get_db
from agentforge.db.models.task import Task
from agentforge.db.models.task_message import TaskMessage
from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tasks/{task_id}/chat", tags=["task-chat"])


class ChatMessage(BaseModel):
    message: str


class MessageResponse(BaseModel):
    id: UUID
    role: str
    content: str
    metadata_: dict | None = None
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


@router.get("/", response_model=list[MessageResponse])
async def get_chat_history(task_id: UUID, db: AsyncSession = Depends(get_db)):
    """Retorna el historial de chat de la tarea."""
    result = await db.execute(
        select(TaskMessage)
        .where(TaskMessage.task_id == task_id)
        .order_by(TaskMessage.created_at)
    )
    return result.scalars().all()


@router.post("/", response_model=MessageResponse)
async def send_message(
    task_id: UUID,
    payload: ChatMessage,
    db: AsyncSession = Depends(get_db),
):
    """Envía un mensaje y obtiene respuesta del Leader con contexto RAG."""
    # Verificar tarea existe
    task_result = await db.execute(select(Task).where(Task.id == task_id))
    task = task_result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")

    # Guardar mensaje del usuario
    user_msg = TaskMessage(
        task_id=task_id,
        role="user",
        content=payload.message,
    )
    db.add(user_msg)
    await db.commit()
    await db.refresh(user_msg)

    # Cargar historial previo
    history_result = await db.execute(
        select(TaskMessage)
        .where(TaskMessage.task_id == task_id)
        .order_by(TaskMessage.created_at)
    )
    history = history_result.scalars().all()

    # Buscar contexto RAG
    rag_context = ""
    rag_files = []
    try:
        rag_context, rag_files = await _search_rag(
            str(task.project_id),
            f"{task.title} {task.description} {payload.message}",
        )
    except Exception:
        logger.debug("RAG search failed, continuing without context")

    # Construir mensajes para el LLM
    system_prompt = f"""You are the Leader agent of AgentForge, a multi-agent development system.
You are helping the user plan and refine a task before execution.

Task: {task.title}
Description: {task.description}

{"Project context from RAG:" + chr(10) + rag_context if rag_context else "No project context available."}

Your job:
1. Analyze what the user wants
2. Ask clarifying questions if the task is ambiguous
3. Identify which files/areas of the codebase are involved (use RAG context)
4. Suggest which agents should work on it (backend, frontend, qa, etc)
5. When you have enough info, summarize the plan and ask if ready to execute

Be concise. Use bullet points. Reference specific files from the project when relevant."""

    messages = [{"role": "system", "content": system_prompt}]
    for msg in history:
        messages.append({
            "role": msg.role if msg.role in ("user", "assistant") else "user",
            "content": msg.content,
        })

    # Llamar al LLM
    try:
        response_text = await llm_router.completion_text(messages=messages)
    except Exception as e:
        logger.exception("LLM call failed")
        response_text = f"Error calling LLM: {e}"

    # Guardar respuesta
    assistant_msg = TaskMessage(
        task_id=task_id,
        role="assistant",
        content=response_text,
        metadata_={"rag_files": rag_files} if rag_files else None,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)

    return assistant_msg


async def _search_rag(project_id: str, query: str) -> tuple[str, list[str]]:
    """Busca contexto RAG para el proyecto usando búsqueda híbrida pgvector."""
    from agentforge.rag.embeddings import get_query_embedding
    from agentforge.rag.pgvector_store import pgvector_store

    pid = project_id
    chunk_count = await pgvector_store.get_chunk_count(pid)

    if chunk_count == 0:
        # Try repo-level
        try:
            from agentforge.db.engine import async_session
            from agentforge.db.models.repository import Repository

            async with async_session() as db:
                result = await db.execute(
                    select(Repository).where(
                        Repository.project_id == project_id
                    ).limit(1)
                )
                repo = result.scalar_one_or_none()
                if repo:
                    pid = str(repo.id)
                    chunk_count = await pgvector_store.get_chunk_count(pid)
        except Exception:
            return "", []

    if chunk_count == 0:
        return "", []

    query_embedding = await get_query_embedding(query[:200])
    results = await pgvector_store.query_hybrid(
        project_id=pid,
        query_embedding=query_embedding,
        query_text=query[:200],
        n_results=min(6, chunk_count),
    )

    files = set()
    context_parts = []
    seen_files = set()
    for r in results:
        fp = r.get("file_path", "")
        files.add(fp)
        if fp not in seen_files:
            seen_files.add(fp)
            context_parts.append(f"--- {fp} ---\n{r['content'][:300]}")

    return "\n".join(context_parts), sorted(files)
