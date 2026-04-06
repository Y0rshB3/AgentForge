import json
import logging
import re
from pathlib import Path

from agentforge.agents.backend.tools import read_file
from agentforge.agents.base import AgentResult, BaseAgent
from agentforge.llm.prompts.auditor import AUDITOR_SYSTEM_PROMPT, AUDITOR_TASK_PROMPT
from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)


class AuditorAgent(BaseAgent):
    """Agente que revisa código generado antes de crear el PR."""

    @property
    def agent_type(self) -> str:
        return "auditor"

    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        logger.info("AuditorAgent executing: %s", subtask.get("title", ""))

        files_to_review = subtask.get("files", [])
        code_diff = self._build_code_diff(workspace_path, files_to_review)
        conventions = self._detect_conventions(workspace_path)

        system_prompt = AUDITOR_SYSTEM_PROMPT.format(
            project_context=context[:3000],
            conventions=conventions,
        )
        user_prompt = AUDITOR_TASK_PROMPT.format(
            code_diff=code_diff[:6000],
            files_changed=", ".join(files_to_review),
            rag_context=context[:2000],
            decisions="No previous decisions recorded.",
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        model_config = llm_router.get_model_for_agent("auditor")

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
            logger.error("Failed to parse auditor response: %s", e)
            return AgentResult(success=False, error=f"Parse error: {e}", tokens_used=tokens)

        decision = result_data.get("decision", "approve")
        issues = result_data.get("issues", [])
        security_issues = result_data.get("security_issues", [])
        summary = result_data.get("summary", "Audit completed")

        critical_count = sum(1 for i in issues if i.get("severity") == "critical")
        warning_count = sum(1 for i in issues if i.get("severity") == "warning")

        if decision == "block" or security_issues:
            return AgentResult(
                success=False,
                summary=f"BLOCKED: {summary}. {len(security_issues)} security issues, {critical_count} critical issues",
                tokens_used=tokens,
                error=f"Audit blocked: {summary}",
            )

        summary_text = f"{decision.upper()}: {summary}. {warning_count} warnings, {critical_count} critical"
        logger.info("AuditorAgent decision: %s (%d issues)", decision, len(issues))

        return AgentResult(
            success=decision != "block",
            summary=summary_text,
            tokens_used=tokens,
        )

    def _build_code_diff(self, workspace_path: str, files: list[str]) -> str:
        parts = []
        for file_path in files:
            content = read_file(workspace_path, file_path)
            if content:
                parts.append(f"--- {file_path} ---\n{content}")
        return "\n\n".join(parts) if parts else "No files to review"

    def _detect_conventions(self, workspace_path: str) -> str:
        ws = Path(workspace_path)
        conventions = []
        if (ws / "pyproject.toml").exists():
            conventions.append("Python project (pyproject.toml)")
        if (ws / "package.json").exists():
            conventions.append("Node.js project")
        if (ws / ".eslintrc.json").exists() or (ws / ".eslintrc.js").exists():
            conventions.append("ESLint configured")
        if (ws / "tsconfig.json").exists():
            conventions.append("TypeScript project")
        return "; ".join(conventions) if conventions else "No conventions detected"

    def _extract_json(self, text: str) -> dict:
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            return json.loads(match.group(1))
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group(0))
        raise ValueError("No JSON found in response")
