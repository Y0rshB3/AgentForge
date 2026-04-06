import json
import logging
import re

from agentforge.agents.backend.agent import BackendAgent
from agentforge.config import settings
from agentforge.agents.leader.state import LeaderState
from agentforge.llm.prompts.leader import LEADER_PLAN_PROMPT, LEADER_SYSTEM_PROMPT
from agentforge.llm.router import llm_router
from agentforge.rag.retriever import RetrievalEngine
from agentforge.rag.scanner import ProjectScanner

logger = logging.getLogger(__name__)


async def receive_task(state: LeaderState) -> dict:
    """Parsea la tarea y valida que el proyecto existe."""
    logger.info("Receiving task %s: %s", state["task_id"], state["task_title"])
    return {
        "current_subtask_index": 0,
        "results": [],
        "tokens_used": 0,
        "error": None,
    }


async def load_context(state: LeaderState) -> dict:
    """Recupera contexto del RAG y estructura del proyecto."""
    project_id = state["project_id"]
    task_desc = state["task_description"]

    rag_context = "No hay contexto RAG disponible para este proyecto."
    project_structure = "Estructura no disponible."

    try:
        retriever = RetrievalEngine(project_id)
        rag_context = await retriever.get_context_string(task_desc, n_results=8)
    except Exception as e:
        logger.warning("RAG retrieval failed for project %s: %s", project_id, e)

    try:
        workspace = state.get("workspace_path", "")
        if workspace:
            scanner = ProjectScanner(project_id, workspace)
            project_structure = scanner.get_project_structure()
    except Exception as e:
        logger.warning("Failed to get project structure: %s", e)

    logger.info("Context loaded for task %s (rag=%d chars, structure=%d lines)",
                state["task_id"], len(rag_context), project_structure.count("\n"))

    return {
        "rag_context": rag_context,
        "project_structure": project_structure,
    }


def _extract_json(text: str) -> dict:
    """Extrae JSON de la respuesta del LLM, manejando markdown code blocks."""
    # Buscar JSON dentro de ```json ... ```
    match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
    if match:
        return json.loads(match.group(1))
    # Buscar el primer { ... } en el texto
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        return json.loads(match.group(0))
    raise ValueError("No JSON found in LLM response")


async def plan(state: LeaderState) -> dict:
    """Llama al LLM para descomponer la tarea en subtareas."""
    system_prompt = LEADER_SYSTEM_PROMPT.format(
        project_context=state["rag_context"][:4000],
    )
    user_prompt = LEADER_PLAN_PROMPT.format(
        task_title=state["task_title"],
        task_description=state["task_description"],
        rag_context=state["rag_context"][:3000],
        project_structure=state["project_structure"][:2000],
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    response = await llm_router.completion(messages)
    content = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else 0

    try:
        plan_data = _extract_json(content)
    except (json.JSONDecodeError, ValueError) as e:
        logger.error("Failed to parse plan JSON: %s\nResponse: %s", e, content[:500])
        return {
            "error": f"Failed to parse plan: {e}",
            "tokens_used": state.get("tokens_used", 0) + tokens,
        }

    subtasks = []
    for st in plan_data.get("subtasks", []):
        subtasks.append({
            "id": st.get("id", f"st-{len(subtasks)+1}"),
            "title": st.get("title", ""),
            "description": st.get("description", ""),
            "agent": st.get("agent", "backend"),
            "files": st.get("files", []),
            "dependencies": st.get("dependencies", []),
            "status": "pending",
            "output": None,
        })

    branch_name = plan_data.get("branch_name", f"feature/{state['task_id'][:8]}")

    logger.info("Plan generated: %d subtasks, branch=%s", len(subtasks), branch_name)

    return {
        "subtasks": subtasks,
        "branch_name": branch_name,
        "tokens_used": state.get("tokens_used", 0) + tokens,
        "messages": [{"role": "assistant", "content": content}],
    }


async def dispatch(state: LeaderState) -> dict:
    """Ejecuta la siguiente subtarea con el agente correspondiente."""
    index = state.get("current_subtask_index", 0)
    subtasks = state.get("subtasks", [])

    if index >= len(subtasks):
        return {}

    subtask = subtasks[index]
    logger.info("Dispatching subtask %s: %s (agent=%s)", subtask["id"], subtask["title"], subtask["agent"])

    subtask["status"] = "in_progress"

    agent = _get_agent(subtask["agent"])
    result = await agent.execute(
        subtask=subtask,
        context=state.get("rag_context", ""),
        workspace_path=state.get("workspace_path", ""),
    )

    subtask["status"] = "completed" if result.success else "failed"
    subtask["output"] = {
        "files_created": result.files_created,
        "files_modified": result.files_modified,
        "summary": result.summary,
    }

    results = list(state.get("results", []))
    results.append({
        "subtask_id": subtask["id"],
        "success": result.success,
        "summary": result.summary,
        "error": result.error,
    })

    return {
        "subtasks": subtasks,
        "results": results,
        "current_subtask_index": index + 1,
        "tokens_used": state.get("tokens_used", 0) + result.tokens_used,
    }


def _get_agent(agent_type: str):
    if agent_type == "backend":
        return BackendAgent()
    raise ValueError(f"Unknown agent type: {agent_type}")


async def monitor(state: LeaderState) -> dict:
    """Verifica si hay más subtareas pendientes o si todas completaron."""
    index = state.get("current_subtask_index", 0)
    subtasks = state.get("subtasks", [])

    failed = [r for r in state.get("results", []) if not r.get("success")]
    if failed:
        logger.warning("Failed subtasks: %s", [f["subtask_id"] for f in failed])

    return {}


def should_continue(state: LeaderState) -> str:
    """Routing: si hay subtasks pendientes -> dispatch, sino -> consolidate."""
    index = state.get("current_subtask_index", 0)
    subtasks = state.get("subtasks", [])
    error = state.get("error")

    if error:
        return "consolidate"
    if index < len(subtasks):
        return "dispatch"
    return "consolidate"


async def consolidate(state: LeaderState) -> dict:
    """Agrega outputs, ejecuta git operations (commit, push, PR) y prepara resumen."""
    results = state.get("results", [])
    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]

    error = state.get("error")
    pr_url = ""

    # Si hay subtareas exitosas, intentar crear rama, commit, push y PR
    if successful and not error:
        pr_url = await _git_consolidate(state, successful)

    logger.info("Consolidation: %d successful, %d failed, pr=%s", len(successful), len(failed), pr_url)

    return {
        "pr_url": pr_url,
        "error": error if error else (f"{len(failed)} subtasks failed" if failed else None),
    }


async def _git_consolidate(state: LeaderState, successful_results: list[dict]) -> str:
    """Ejecuta las operaciones Git: branch, commit, push, create PR."""
    from agentforge.db.engine import async_session
    from agentforge.db.models.credential import Credential
    from agentforge.git.github import GitHubAdapter
    from agentforge.git.operations import GitOperations
    from pathlib import Path
    from sqlalchemy import select

    workspace_path = state.get("workspace_path", "")
    branch_name = state.get("branch_name", f"feature/{state['task_id'][:8]}")
    project_id = state["project_id"]
    repo_url = state.get("project_repo_url", "")

    if not workspace_path or not Path(workspace_path).exists():
        logger.warning("Workspace not found, skipping git operations")
        return ""

    # Obtener token de GitHub del proyecto
    github_token = ""
    try:
        async with async_session() as db:
            result = await db.execute(
                select(Credential).where(
                    Credential.project_id == project_id,
                    Credential.name == "github_token",
                )
            )
            cred = result.scalar_one_or_none()
            if cred:
                from agentforge.utils.crypto import decrypt_value
                github_token = decrypt_value(cred.encrypted_value)
    except Exception as e:
        logger.warning("Failed to retrieve GitHub token: %s", e)

    if not github_token:
        logger.warning("No GitHub token found for project %s, skipping git operations", project_id)
        return ""

    try:
        git_ops = GitOperations(str(Path(workspace_path).parent))

        # Crear rama y commit
        git_ops.checkout_new_branch(Path(workspace_path), branch_name)

        summaries = [r.get("summary", "") for r in successful_results]
        commit_msg = f"feat: {state.get('task_title', 'AgentForge task')}\n\n" + "\n".join(f"- {s}" for s in summaries)

        git_ops.commit_and_push(
            Path(workspace_path),
            commit_msg,
            branch_name,
            github_token,
            repo_url,
        )

        # Crear PR en GitHub
        # Extraer owner/repo de la URL
        repo_full_name = _extract_repo_name(repo_url)
        if repo_full_name:
            adapter = GitHubAdapter(github_token)
            pr_body = (
                f"## Tarea AgentForge\n\n"
                f"**Título:** {state.get('task_title', '')}\n"
                f"**Descripción:** {state.get('task_description', '')}\n\n"
                f"### Cambios realizados\n\n"
                + "\n".join(f"- {s}" for s in summaries)
                + "\n\n---\n🤖 Generado automáticamente por AgentForge"
            )
            pr_result = await adapter.create_pull_request(
                repo=repo_full_name,
                title=f"feat: {state.get('task_title', 'AgentForge task')}",
                body=pr_body,
                head=branch_name,
                base=state.get("project_branch", "main"),
            )
            adapter.close()
            return pr_result.url

    except Exception as e:
        logger.exception("Git consolidation failed: %s", e)

    return ""


def _extract_repo_name(repo_url: str) -> str:
    """Extrae owner/repo de una URL de GitHub."""
    # https://github.com/owner/repo.git -> owner/repo
    url = repo_url.rstrip("/").replace(".git", "")
    parts = url.split("/")
    if len(parts) >= 2:
        return f"{parts[-2]}/{parts[-1]}"
    return ""
