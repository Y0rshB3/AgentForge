import contextlib
import json
import logging
import re

from agentforge.agents.backend.agent import BackendAgent
from agentforge.agents.base import BaseAgent
from agentforge.agents.frontend.agent import FrontendAgent
from agentforge.agents.leader.state import LeaderState
from agentforge.agents.qa.agent import QAAgent
from agentforge.hooks.events import Event, event_bus
from agentforge.llm.prompts.leader import LEADER_PLAN_PROMPT, LEADER_SYSTEM_PROMPT
from agentforge.llm.router import llm_router
from agentforge.rag.hybrid_retriever import HybridRetriever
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
    workspace = state.get("workspace_path", "")

    if workspace:
        try:
            retriever = HybridRetriever(project_id, workspace)
            rag_context = await retriever.get_context(
                task_desc, n_results=10, include_structure=True, max_chars=8000,
            )
        except Exception as e:
            logger.warning("Hybrid RAG retrieval failed for project %s: %s", project_id, e)
            # Fallback: solo estructura básica
            try:
                scanner = ProjectScanner(project_id, workspace)
                project_structure = scanner.get_project_structure()
            except Exception as e2:
                logger.warning("Structure fallback also failed: %s", e2)
    else:
        # Sin workspace, intentar solo embeddings
        try:
            from agentforge.rag.retriever import RetrievalEngine
            retriever = RetrievalEngine(project_id)
            rag_context = await retriever.get_context_string(task_desc, n_results=8)
        except Exception as e:
            logger.warning("RAG retrieval failed for project %s: %s", project_id, e)

    logger.info("Context loaded for task %s (rag=%d chars)",
                state["task_id"], len(rag_context))

    return {
        "rag_context": rag_context,
        "project_structure": project_structure,
    }


CLARIFY_PROMPT = """Analiza la siguiente tarea y determina si necesita aclaración.

Tarea: {task_title}
Descripción: {task_description}

Contexto del proyecto:
{rag_context}

Si la tarea es clara y específica, responde: {{"needs_clarification": false}}
Si es ambigua o es una épica que necesita más detalle, responde:
{{
    "needs_clarification": true,
    "questions": ["pregunta 1", "pregunta 2"]
}}"""


async def clarify(state: LeaderState) -> dict:
    """Evalúa si la tarea necesita aclaración. Si es ambigua, genera preguntas."""
    prompt = CLARIFY_PROMPT.format(
        task_title=state["task_title"],
        task_description=state["task_description"],
        rag_context=state.get("rag_context", "")[:2000],
    )

    messages = [{"role": "user", "content": prompt}]

    try:
        response = await llm_router.completion(messages)
        content = response.choices[0].message.content or ""
        tokens = response.usage.total_tokens if response.usage else 0
        result = _extract_json(content)

        if result.get("needs_clarification"):
            questions = result.get("questions", [])
            logger.info("Task needs clarification: %d questions", len(questions))
            return {
                "clarification_needed": True,
                "clarification_questions": questions,
                "tokens_used": state.get("tokens_used", 0) + tokens,
            }
    except Exception as e:
        logger.warning("Clarification check failed, proceeding: %s", e)

    return {
        "clarification_needed": False,
        "clarification_questions": [],
        "tokens_used": state.get("tokens_used", 0),
    }


def should_clarify(state: LeaderState) -> str:
    """Routing: si necesita clarificación -> wait_clarification, sino -> plan."""
    if state.get("clarification_needed"):
        return "wait_clarification"
    return "plan"


async def wait_clarification(state: LeaderState) -> dict:
    """Pausa la ejecución esperando respuesta del usuario via Telegram/API."""
    questions = state.get("clarification_questions", [])
    chat_id = state.get("source_chat_id", "")

    if chat_id:
        try:
            from agentforge.config import settings
            from agentforge.telegram.notifications import _get_bot

            if settings.telegram_bot_token:
                bot = _get_bot()
                text = (
                    "❓ *Necesito aclaración sobre la tarea:*\n\n"
                    + "\n".join(f"• {q}" for q in questions)
                    + "\n\nResponde a estas preguntas para continuar."
                )
                await bot.send_message(chat_id=int(chat_id), text=text, parse_mode="Markdown")
        except Exception as e:
            logger.warning("Failed to send clarification request: %s", e)

    logger.info("Waiting for clarification on task %s", state["task_id"])
    # En producción, aquí se pausaría el grafo y se reanudaría con la respuesta
    # Por ahora, procedemos sin aclaración
    return {"clarification_needed": False}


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
    subtask["project_id"] = state.get("project_id", "")

    agent = _get_agent(subtask["agent"])

    await event_bus.emit(Event.AGENT_STARTED, {
        "agent_type": subtask["agent"], "task_id": state["task_id"],
        "subtask_id": subtask["id"], "title": subtask["title"],
    })

    from agentforge.observability.tracing import trace_agent_execution

    async with trace_agent_execution(subtask["agent"], state["task_id"], state.get("project_id", "")) as span:
        result = await agent.execute(
            subtask=subtask,
            context=state.get("rag_context", ""),
            workspace_path=state.get("workspace_path", ""),
        )
        span.set_attribute("agent.success", result.success)
        span.set_attribute("agent.tokens_used", result.tokens_used)
        span.set_attribute("agent.files_created", len(result.files_created))

    event_name = Event.AGENT_COMPLETED if result.success else Event.AGENT_FAILED
    await event_bus.emit(event_name, {
        "agent_type": subtask["agent"], "task_id": state["task_id"],
        "subtask_id": subtask["id"], "summary": result.summary,
        "tokens_used": result.tokens_used, "error": result.error,
    })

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


def _get_agent(agent_type: str) -> BaseAgent:
    from agentforge.agents.auditor.agent import AuditorAgent
    from agentforge.plugins.registry import plugin_registry

    # Built-in agents
    builtin_agents = {
        "backend": BackendAgent,
        "frontend": FrontendAgent,
        "qa": QAAgent,
        "auditor": AuditorAgent,
    }

    agent_cls = builtin_agents.get(agent_type)
    if agent_cls:
        return agent_cls()

    # Plugin agents (custom registrados via YAML o API)
    plugin_agent = plugin_registry.get_agent(agent_type)
    if plugin_agent:
        return plugin_agent

    available = list(builtin_agents.keys()) + [a["name"] for a in plugin_registry.list_agents()]
    raise ValueError(f"Unknown agent type: {agent_type}. Available: {available}")
    return agent_cls()


async def monitor(state: LeaderState) -> dict:
    """Verifica si hay más subtareas pendientes o si todas completaron."""
    failed = [r for r in state.get("results", []) if not r.get("success")]
    if failed:
        logger.warning("Failed subtasks: %s", [f["subtask_id"] for f in failed])

    return {}


def should_continue(state: LeaderState) -> str:
    """Routing: si hay subtasks pendientes -> dispatch, sino -> audit."""
    index = state.get("current_subtask_index", 0)
    subtasks = state.get("subtasks", [])
    error = state.get("error")

    if error:
        return "consolidate"
    if index < len(subtasks):
        return "dispatch"
    return "audit"


async def audit(state: LeaderState) -> dict:
    """Ejecuta el AuditorAgent como gate pre-PR.

    Revisa todo el código generado por los demás agentes.
    Si el auditor bloquea, se marca error y no se crea PR.
    """
    from agentforge.agents.auditor.agent import AuditorAgent

    results = state.get("results", [])
    successful = [r for r in results if r.get("success")]

    if not successful:
        logger.info("No successful subtasks to audit, skipping")
        return {"audit_passed": False, "audit_summary": "No code to audit"}

    # Recolectar todos los archivos generados/modificados
    all_files = []
    for r in successful:
        subtask_id = r.get("subtask_id", "")
        for st in state.get("subtasks", []):
            if st.get("id") == subtask_id and st.get("output"):
                all_files.extend(st["output"].get("files_created", []))
                all_files.extend(st["output"].get("files_modified", []))

    if not all_files:
        return {"audit_passed": True, "audit_summary": "No files to audit"}

    # Ejecutar auditor
    auditor = AuditorAgent()
    audit_subtask = {
        "title": "Pre-PR code audit",
        "description": "Review all generated code before creating PR",
        "files": all_files,
        "project_id": state.get("project_id", ""),
    }

    # Recuperar decisiones previas de la memoria del auditor para comparar
    memory_context = ""
    memory = auditor.get_memory(state.get("project_id", ""))
    with contextlib.suppress(Exception):
        memory_context = await memory.recall_as_context(
            f"audit decisions for {state.get('task_title', '')}", n_results=5
        )

    full_context = state.get("rag_context", "")
    if memory_context:
        full_context = f"{memory_context}\n\n{full_context[:2000]}"

    audit_result = await auditor.execute(
        subtask=audit_subtask,
        context=full_context,
        workspace_path=state.get("workspace_path", ""),
    )

    # Almacenar resultado de auditoría en memoria del auditor
    try:
        if audit_result.success:
            await memory.store_decision(
                decision=f"Approved: {audit_result.summary}",
                context=state.get("task_title", ""),
                files=all_files,
            )
        else:
            await memory.store_error(
                error=f"Blocked: {audit_result.summary}",
                resolution="Code needs revision before PR",
            )
    except Exception:
        pass

    audit_event = Event.AUDIT_PASSED if audit_result.success else Event.AUDIT_BLOCKED
    await event_bus.emit(audit_event, {
        "task_id": state["task_id"], "summary": audit_result.summary,
        "files_reviewed": all_files, "tokens_used": audit_result.tokens_used,
    })

    logger.info("Audit result: passed=%s summary=%s", audit_result.success, audit_result.summary[:100])

    return {
        "audit_passed": audit_result.success,
        "audit_summary": audit_result.summary,
        "tokens_used": state.get("tokens_used", 0) + audit_result.tokens_used,
    }



async def consolidate(state: LeaderState) -> dict:
    """Agrega outputs, ejecuta git operations (commit, push, PR) y prepara resumen."""
    results = state.get("results", [])
    successful = [r for r in results if r.get("success")]
    failed = [r for r in results if not r.get("success")]

    error = state.get("error")
    pr_url = ""

    # Solo crear PR si el audit pasó
    audit_passed = state.get("audit_passed", True)
    if successful and not error and audit_passed:
        pr_url = await _git_consolidate(state, successful)
    elif not audit_passed:
        error = f"Audit blocked: {state.get('audit_summary', 'Code review failed')}"

    logger.info("Consolidation: %d successful, %d failed, pr=%s", len(successful), len(failed), pr_url)

    return {
        "pr_url": pr_url,
        "error": error if error else (f"{len(failed)} subtasks failed" if failed else None),
    }


async def _git_consolidate(state: LeaderState, successful_results: list[dict]) -> str:
    """Ejecuta las operaciones Git: branch, commit, push, create PR."""
    from pathlib import Path

    from sqlalchemy import select

    from agentforge.db.engine import async_session
    from agentforge.db.models.credential import Credential
    from agentforge.git.github import GitHubAdapter
    from agentforge.git.operations import GitOperations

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
            await event_bus.emit(Event.PR_CREATED, {
                "task_id": state["task_id"], "pr_url": pr_result.url,
                "pr_number": pr_result.number, "branch": branch_name,
            })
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
