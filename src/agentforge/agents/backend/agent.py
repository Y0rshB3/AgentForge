import json
import logging
import re

from agentforge.agents.backend.tools import read_file, write_file
from agentforge.agents.base import AgentResult, BaseAgent
from agentforge.llm.prompts.backend import BACKEND_SYSTEM_PROMPT, BACKEND_TASK_PROMPT
from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)


class BackendAgent(BaseAgent):
    """Agente especializado en generación de código backend."""

    @property
    def agent_type(self) -> str:
        return "backend"

    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        logger.info("BackendAgent executing: %s", subtask.get("title", ""))

        project_id = subtask.get("project_id", "")
        memory = self.get_memory(project_id) if project_id else None

        # Recuperar memoria relevante del agente
        memory_context = ""
        if memory:
            try:
                memory_context = await memory.recall_as_context(subtask.get("description", ""), n_results=5)
            except Exception:
                logger.debug("Could not load agent memory, continuing without it")

        # Leer archivos existentes mencionados en la subtarea
        existing_files_context = ""
        for file_path in subtask.get("files", []):
            content = read_file(workspace_path, file_path)
            if content:
                existing_files_context += f"\n--- {file_path} (existing) ---\n{content}\n"

        conventions = self._detect_conventions(workspace_path)

        full_context = context[:3000]
        if memory_context:
            full_context = f"{memory_context}\n\n{context[:2500]}"

        system_prompt = BACKEND_SYSTEM_PROMPT.format(
            project_context=full_context,
            conventions=conventions,
        )
        user_prompt = BACKEND_TASK_PROMPT.format(
            subtask_title=subtask.get("title", ""),
            subtask_description=subtask.get("description", ""),
            files=", ".join(subtask.get("files", [])),
            rag_context=existing_files_context[:3000] if existing_files_context else context[:2000],
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        model_config = llm_router.get_model_for_agent("backend")

        try:
            response = await llm_router.completion(messages, model_config)
            content_text = response.choices[0].message.content or ""
            tokens = response.usage.total_tokens if response.usage else 0
        except Exception as e:
            logger.error("LLM call failed: %s", e)
            return AgentResult(success=False, error=str(e))

        try:
            result_data = self._extract_json(content_text)
        except (json.JSONDecodeError, ValueError) as e:
            logger.error("Failed to parse backend response: %s", e)
            return AgentResult(
                success=False,
                error=f"Failed to parse response: {e}",
                tokens_used=tokens,
            )

        files_created = []
        files_modified = []

        for file_info in result_data.get("files", []):
            file_path = file_info.get("path", "")
            file_content = file_info.get("content", "")
            action = file_info.get("action", "create")

            if not file_path or not file_content:
                continue

            write_file(workspace_path, file_path, file_content)
            if action == "create":
                files_created.append(file_path)
            else:
                files_modified.append(file_path)

        for test_info in result_data.get("tests", []):
            test_path = test_info.get("path", "")
            test_content = test_info.get("content", "")
            if test_path and test_content:
                write_file(workspace_path, test_path, test_content)
                files_created.append(test_path)

        summary = result_data.get("summary", f"Generated {len(files_created)} files")

        # Almacenar decisión en memoria del agente
        if memory and (files_created or files_modified):
            try:
                await memory.store_decision(
                    decision=summary,
                    context=subtask.get("description", ""),
                    files=files_created + files_modified,
                )
            except Exception:
                logger.debug("Could not store decision in agent memory")

        logger.info(
            "BackendAgent completed: %d created, %d modified",
            len(files_created), len(files_modified),
        )

        return AgentResult(
            success=True,
            files_created=files_created,
            files_modified=files_modified,
            summary=summary,
            tokens_used=tokens,
        )

    def _detect_conventions(self, workspace_path: str) -> str:
        """Detecta convenciones básicas del proyecto."""
        conventions = []
        from pathlib import Path

        ws = Path(workspace_path)
        if (ws / "pyproject.toml").exists():
            conventions.append("Python project (pyproject.toml)")
        if (ws / "package.json").exists():
            conventions.append("Node.js project (package.json)")
        if (ws / ".eslintrc.json").exists() or (ws / ".eslintrc.js").exists():
            conventions.append("ESLint configured")
        if (ws / "ruff.toml").exists():
            conventions.append("Ruff linter configured")
        if (ws / "pytest.ini").exists() or (ws / "conftest.py").exists():
            conventions.append("Pytest configured")

        return "; ".join(conventions) if conventions else "No conventions detected"

    def _extract_json(self, text: str) -> dict:
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            return json.loads(match.group(1))
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group(0))
        raise ValueError("No JSON found in response")
