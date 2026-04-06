import json
import logging
import re
from pathlib import Path

from agentforge.agents.backend.tools import write_file
from agentforge.agents.base import AgentResult, BaseAgent
from agentforge.llm.prompts.qa import QA_SYSTEM_PROMPT, QA_TASK_PROMPT
from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)


class QAAgent(BaseAgent):
    """Agente de QA con Playwright para validación E2E en browser."""

    @property
    def agent_type(self) -> str:
        return "qa"

    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        logger.info("QAAgent executing: %s", subtask.get("title", ""))

        app_url = subtask.get("app_url", "http://localhost:3000")
        changes_summary = subtask.get("description", "")
        affected_flows = ", ".join(subtask.get("files", []))

        system_prompt = QA_SYSTEM_PROMPT.format(
            project_context=context[:3000],
            app_url=app_url,
        )
        user_prompt = QA_TASK_PROMPT.format(
            changes_summary=changes_summary,
            affected_flows=affected_flows,
            app_url=app_url,
            rag_context=context[:2000],
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        model_config = llm_router.get_model_for_agent("qa")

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
            logger.error("Failed to parse QA response: %s", e)
            return AgentResult(success=False, error=f"Parse error: {e}", tokens_used=tokens)

        files_created = []

        for script in result_data.get("scripts", []):
            sp = script.get("path", "")
            sc = script.get("content", "")
            if sp and sc:
                write_file(workspace_path, sp, sc)
                files_created.append(sp)

        # Ejecutar los tests de Playwright si hay scripts generados
        qa_results = []
        if files_created:
            qa_results = await self._run_playwright_tests(workspace_path, files_created)

        summary_parts = [result_data.get("summary", "QA validation completed")]
        if qa_results:
            passed = sum(1 for r in qa_results if r.get("passed"))
            failed = len(qa_results) - passed
            summary_parts.append(f"Tests: {passed} passed, {failed} failed")

        return AgentResult(
            success=True,
            files_created=files_created,
            summary=". ".join(summary_parts),
            tokens_used=tokens,
        )

    async def _run_playwright_tests(self, workspace_path: str, test_files: list[str]) -> list[dict]:
        """Ejecuta los scripts de Playwright generados."""
        import asyncio

        results = []
        for test_file in test_files:
            full_path = Path(workspace_path) / test_file
            if not full_path.exists():
                continue

            try:
                proc = await asyncio.create_subprocess_exec(
                    "python", "-m", "pytest", str(full_path), "-v", "--timeout=30",
                    cwd=workspace_path,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
                results.append({
                    "file": test_file,
                    "passed": proc.returncode == 0,
                    "output": stdout.decode()[:1000],
                    "errors": stderr.decode()[:500],
                })
            except TimeoutError:
                results.append({"file": test_file, "passed": False, "output": "Timeout"})
            except Exception as e:
                results.append({"file": test_file, "passed": False, "output": str(e)})
                logger.warning("Playwright test %s failed: %s", test_file, e)

        return results

    async def run_visual_regression(self, workspace_path: str, app_url: str) -> dict:
        """Ejecuta visual regression test comparando screenshots contra baseline."""
        from agentforge.agents.qa.visual_regression import PerformanceTimer, VisualRegressionChecker

        results = {"visual_regression": [], "performance": [], "console_errors": []}

        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()

                checker = VisualRegressionChecker(workspace_path)
                timer = PerformanceTimer()

                # Captura screenshots en los 3 breakpoints
                for bp_name, viewport in PerformanceTimer.BREAKPOINTS.items():
                    await page.set_viewport_size(viewport)
                    await page.goto(app_url, wait_until="networkidle")
                    await checker.capture_screenshot(page, f"home_{bp_name}", viewport)

                # Comparar con baseline
                vr_results = await checker.compare_all()
                results["visual_regression"] = vr_results

                # Performance
                perf_results = await timer.measure_across_breakpoints(page, app_url)
                results["performance"] = perf_results

                await browser.close()

        except ImportError:
            logger.warning("Playwright not installed, skipping visual regression")
        except Exception as e:
            logger.warning("Visual regression failed: %s", e)

        return results

    def _extract_json(self, text: str) -> dict:
        match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
        if match:
            return json.loads(match.group(1))
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            return json.loads(match.group(0))
        raise ValueError("No JSON found in response")
