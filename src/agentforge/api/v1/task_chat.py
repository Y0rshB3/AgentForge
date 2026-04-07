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
    """Busca contexto RAG para el proyecto."""
    from agentforge.rag.client import chroma_manager
    from agentforge.rag.embeddings import get_embeddings

    # Try project collection, then repo collection
    collection = None
    for prefix in [f"project_{project_id.replace('-', '_')}"]:
        try:
            collection = chroma_manager.client.get_collection(prefix)
            if collection.count() > 0:
                break
        except Exception:
            continue

    if not collection:
        # Try repo-level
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
                try:
                    cname = f"project_{str(repo.id).replace('-', '_')}"
                    collection = chroma_manager.client.get_collection(cname)
                except Exception:
                    return "", []

    if not collection or collection.count() == 0:
        return "", []

    embeddings = await get_embeddings([query[:200]])
    results = collection.query(
        query_embeddings=embeddings,
        n_results=min(6, collection.count()),
    )

    files = set()
    context_parts = []
    for doc, meta in zip(
        results["documents"][0],
        results["metadatas"][0],
        strict=False,
    ):
        fp = meta.get("file_path", "")
        files.add(fp)
        if fp not in [c.split(" ---")[0].replace("--- ", "") for c in context_parts]:
            context_parts.append(f"--- {fp} ---\n{doc[:300]}")

    return "\n".join(context_parts), sorted(files)
