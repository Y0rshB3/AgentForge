import json
import logging
import re
from pathlib import Path

from agentforge.agents.backend.tools import read_file, write_file
from agentforge.agents.base import AgentResult, BaseAgent
from agentforge.llm.prompts.frontend import FRONTEND_SYSTEM_PROMPT, FRONTEND_TASK_PROMPT
from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)


class FrontendAgent(BaseAgent):
    """Agente especializado en generación de componentes UI."""

    @property
    def agent_type(self) -> str:
        return "frontend"

    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        logger.info("FrontendAgent executing: %s", subtask.get("title", ""))

        framework, styling = self._detect_frontend_stack(workspace_path)

        existing_files_context = ""
        for file_path in subtask.get("files", []):
            content = read_file(workspace_path, file_path)
            if content:
                existing_files_context += f"\n--- {file_path} ---\n{content}\n"

        system_prompt = FRONTEND_SYSTEM_PROMPT.format(
            project_context=context[:3000],
            framework=framework,
            styling=styling,
        )
        user_prompt = FRONTEND_TASK_PROMPT.format(
            subtask_title=subtask.get("title", ""),
            subtask_description=subtask.get("description", ""),
            files=", ".join(subtask.get("files", [])),
            rag_context=existing_files_context[:3000] if existing_files_context else context[:2000],
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        model_config = llm_router.get_model_for_agent("frontend")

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
            logger.error("Failed to parse frontend response: %s", e)
            return AgentResult(success=False, error=f"Parse error: {e}", tokens_used=tokens)

        files_created = []
        files_modified = []

        for file_info in result_data.get("files", []):
            fp = file_info.get("path", "")
            fc = file_info.get("content", "")
            if fp and fc:
                write_file(workspace_path, fp, fc)
                if file_info.get("action") == "modify":
                    files_modified.append(fp)
                else:
                    files_created.append(fp)

        for test_info in result_data.get("tests", []):
            tp = test_info.get("path", "")
            tc = test_info.get("content", "")
            if tp and tc:
                write_file(workspace_path, tp, tc)
                files_created.append(tp)

        summary = result_data.get("summary", f"Generated {len(files_created)} frontend files")
        logger.info("FrontendAgent completed: %d created, %d modified", len(files_created), len(files_modified))

        return AgentResult(
            success=True,
            files_created=files_created,
            files_modified=files_modified,
            summary=summary,
            tokens_used=tokens,
        )

    def _detect_frontend_stack(self, workspace_path: str) -> tuple[str, str]:
        ws = Path(workspace_path)
        framework = "unknown"
        styling = "CSS"

        pkg_path = ws / "package.json"
        if pkg_path.exists():
            try:
                pkg = json.loads(pkg_path.read_text())
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                if "react" in deps:
                    framework = "React"
                elif "vue" in deps:
                    framework = "Vue"
                elif "@angular/core" in deps:
                    framework = "Angular"
                elif "svelte" in deps:
                    framework = "Svelte"

                if "tailwindcss" in deps:
                    styling = "Tailwind CSS"
                elif "styled-components" in deps:
                    styling = "Styled Components"
                elif "@emotion/react" in deps:
                    styling = "Emotion"
            except Exception:
                pass

        return framework, styling

    def _extract_json(self, text: str) -> dict:
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            return json.loads(match.group(1))
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group(0))
        raise ValueError("No JSON found in response")
