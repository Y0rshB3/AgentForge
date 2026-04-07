"""Code Runner — interfaz agnóstica para ejecutar CLIs de coding AI.

Soporta múltiples backends:
- ClaudeCodeRunner: claude CLI (default)
- OpenCodeRunner: opencode CLI
- CodexRunner: codex CLI
- CustomRunner: cualquier CLI configurable

Cada runner lanza el CLI en el directorio del repo, pasa el prompt
enriquecido con contexto RAG, captura output streamed, y reporta progreso.
"""

import asyncio
import json
import os
import shutil
import subprocess
from abc import ABC, abstractmethod


class CodeRunnerResult:
    def __init__(self):
        self.success = False
        self.output = ""
        self.files_modified = []
        self.tokens_used = 0
        self.error = None


class BaseCodeRunner(ABC):
    """Interfaz base para code runners."""

    name: str = "base"

    @abstractmethod
    def detect(self) -> bool:
        """Verifica si el CLI está instalado."""

    @abstractmethod
    async def execute(self, prompt: str, cwd: str, context: str = "",
                      on_event=None) -> CodeRunnerResult:
        """Ejecuta el prompt en el directorio dado.

        Args:
            prompt: La tarea a ejecutar
            cwd: Directorio del repo
            context: Contexto RAG adicional
            on_event: Callback async para streaming de eventos
        """

    def get_version(self) -> str:
        """Retorna la versión del CLI."""
        return "unknown"


class ClaudeCodeRunner(BaseCodeRunner):
    """Runner para Claude Code CLI."""

    name = "claude"

    def __init__(self, auto_approve=True, model=None, max_budget=None, agents=None, active_agent=None):
        self.auto_approve = auto_approve
        self.model = model
        self.max_budget = max_budget
        self.agents = agents  # dict of {name: {description, prompt}} for --agents
        self.active_agent = active_agent  # which agent to activate via --agent

    def detect(self) -> bool:
        return shutil.which("claude") is not None

    def get_version(self) -> str:
        try:
            result = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=5)
            return result.stdout.strip()
        except Exception:
            return "unknown"

    async def execute(self, prompt: str, cwd: str, context: str = "",
                      on_event=None) -> CodeRunnerResult:
        result = CodeRunnerResult()

        cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"]

        if self.auto_approve:
            cmd.append("--dangerously-skip-permissions")

        if context:
            # Append RAG context as system prompt
            cmd.extend(["--append-system-prompt", f"Project context from RAG index:\n{context}"])

        if self.model:
            cmd.extend(["--model", self.model])

        if self.max_budget:
            cmd.extend(["--max-budget-usd", str(self.max_budget)])

        if self.agents:
            cmd.extend(["--agents", json.dumps(self.agents)])

        if self.active_agent:
            cmd.extend(["--agent", self.active_agent])

        if on_event:
            await on_event("runner_started", message=f"Launching Claude Code in {os.path.basename(cwd)}...")

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            # Stream JSON lines from stdout
            async for line in process.stdout:
                line = line.decode().strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    await self._handle_event(event, result, on_event)
                except json.JSONDecodeError:
                    # Plain text output
                    result.output += line + "\n"
                    if on_event:
                        await on_event("output", message=line[:200])

            await process.wait()

            stderr = await process.stderr.read()
            if process.returncode != 0 and stderr:
                result.error = stderr.decode()[:500]
                if on_event:
                    await on_event("error", message=result.error)
            else:
                result.success = True

        except FileNotFoundError:
            result.error = "Claude Code CLI not found. Install: npm install -g @anthropic-ai/claude-code"
            if on_event:
                await on_event("error", message=result.error)
        except Exception as e:
            result.error = str(e)
            if on_event:
                await on_event("error", message=str(e))

        return result

    def _detect_agent_switch(self, text: str) -> tuple[str | None, str | None, bool]:
        """Detecta cambios de agente en el output: ## [agent_name] - description."""
        import re
        # Match: ## [agent_name] - description  or  ## [agent_name] DONE - summary
        match = re.match(r'##\s*\[(\w+)\]\s*(DONE)?\s*[-–]\s*(.*)', text.strip())
        if match:
            agent = match.group(1).lower()
            is_done = match.group(2) is not None
            message = match.group(3).strip()
            return agent, message, is_done
        return None, None, False

    async def _handle_event(self, event, result, on_event):
        """Procesa un evento stream-json de Claude Code."""
        event_type = event.get("type", "")

        if event_type == "assistant":
            content = event.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        text = block.get("text", "")
                        result.output += text + "\n"

                        if on_event:
                            # Detect agent switches in text
                            agent, msg, is_done = self._detect_agent_switch(text)
                            if agent and is_done:
                                await on_event("agent_completed", agent=agent, summary=msg)
                            elif agent:
                                await on_event("agent_started", agent=agent, message=msg)
                            else:
                                # Regular thinking output - truncate for dashboard
                                clean = text.strip()
                                if clean and len(clean) > 5:
                                    await on_event("thinking", message=clean[:200])

                    elif block.get("type") == "tool_use":
                        tool = block.get("name", "")
                        tool_input = block.get("input", {})
                        if on_event:
                            if tool == "Edit":
                                file = tool_input.get("file_path", "")
                                await on_event("code_generated", message=f"Editing: {file}")
                                if file not in result.files_modified:
                                    result.files_modified.append(file)
                            elif tool == "Write":
                                file = tool_input.get("file_path", "")
                                await on_event("code_generated", message=f"Creating: {file}")
                                if file not in result.files_modified:
                                    result.files_modified.append(file)
                            elif tool == "Bash":
                                cmd = tool_input.get("command", "")
                                await on_event("agent_started", agent="terminal", message=f"$ {cmd[:100]}")
                            else:
                                await on_event("agent_started", agent=tool, message=str(tool_input)[:100])

        elif event_type == "result":
            # Resultado final
            result.tokens_used = event.get("total_cost_usd", 0)
            cost = event.get("total_cost_usd", 0)
            if on_event:
                await on_event("agent_completed", agent="claude",
                               summary=f"Done. Cost: ${cost:.4f}" if cost else "Done.",
                               tokens=event.get("total_tokens", 0))


class OpenCodeRunner(BaseCodeRunner):
    """Runner para OpenCode CLI."""

    name = "opencode"

    def detect(self) -> bool:
        return shutil.which("opencode") is not None

    def get_version(self) -> str:
        try:
            result = subprocess.run(["opencode", "--version"], capture_output=True, text=True, timeout=5)
            return result.stdout.strip()
        except Exception:
            return "unknown"

    async def execute(self, prompt: str, cwd: str, context: str = "",
                      on_event=None) -> CodeRunnerResult:
        result = CodeRunnerResult()

        full_prompt = prompt
        if context:
            full_prompt = f"{context}\n\n---\n\nTask: {prompt}"

        cmd = ["opencode", "ask", full_prompt]

        if on_event:
            await on_event("runner_started", message="Launching OpenCode...")

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd, cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            async for line in process.stdout:
                text = line.decode().strip()
                if text:
                    result.output += text + "\n"
                    if on_event:
                        await on_event("output", message=text[:200])

            await process.wait()
            result.success = process.returncode == 0
            if not result.success:
                stderr = await process.stderr.read()
                result.error = stderr.decode()[:500]

        except FileNotFoundError:
            result.error = "OpenCode CLI not found."
        except Exception as e:
            result.error = str(e)

        return result


class CodexRunner(BaseCodeRunner):
    """Runner para Codex CLI (OpenAI)."""

    name = "codex"

    def detect(self) -> bool:
        return shutil.which("codex") is not None

    def get_version(self) -> str:
        try:
            result = subprocess.run(["codex", "--version"], capture_output=True, text=True, timeout=5)
            return result.stdout.strip()
        except Exception:
            return "unknown"

    async def execute(self, prompt: str, cwd: str, context: str = "",
                      on_event=None) -> CodeRunnerResult:
        result = CodeRunnerResult()

        full_prompt = prompt
        if context:
            full_prompt = f"{context}\n\n---\n\nTask: {prompt}"

        cmd = ["codex", "--approval-mode", "full-auto", "-q", full_prompt]

        if on_event:
            await on_event("runner_started", message="Launching Codex...")

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd, cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            async for line in process.stdout:
                text = line.decode().strip()
                if text:
                    result.output += text + "\n"
                    if on_event:
                        await on_event("output", message=text[:200])

            await process.wait()
            result.success = process.returncode == 0

        except FileNotFoundError:
            result.error = "Codex CLI not found. Install: npm install -g @openai/codex"
        except Exception as e:
            result.error = str(e)

        return result


class CustomRunner(BaseCodeRunner):
    """Runner configurable para cualquier CLI."""

    name = "custom"

    def __init__(self, command: str, args_template: str = "{prompt}"):
        self.command = command
        self.args_template = args_template

    def detect(self) -> bool:
        return shutil.which(self.command) is not None

    async def execute(self, prompt: str, cwd: str, context: str = "",
                      on_event=None) -> CodeRunnerResult:
        result = CodeRunnerResult()

        full_prompt = f"{context}\n\n{prompt}" if context else prompt
        args = self.args_template.replace("{prompt}", full_prompt)

        if on_event:
            await on_event("runner_started", message=f"Launching {self.command}...")

        try:
            process = await asyncio.create_subprocess_shell(
                f"{self.command} {args}",
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            async for line in process.stdout:
                text = line.decode().strip()
                if text:
                    result.output += text + "\n"
                    if on_event:
                        await on_event("output", message=text[:200])

            await process.wait()
            result.success = process.returncode == 0

        except Exception as e:
            result.error = str(e)

        return result


# ─── Factory ─────────────────────────────────────────────────────────

RUNNERS = {
    "claude": ClaudeCodeRunner,
    "opencode": OpenCodeRunner,
    "codex": CodexRunner,
}


def get_runner(runner_type: str = "claude", **kwargs) -> BaseCodeRunner:
    """Factory para obtener un runner."""
    cls = RUNNERS.get(runner_type)
    if cls:
        return cls(**kwargs)
    # Custom runner
    return CustomRunner(command=runner_type, **kwargs)


def detect_available_runners() -> list[dict]:
    """Detecta qué runners están instalados."""
    available = []
    for name, cls in RUNNERS.items():
        runner = cls()
        if runner.detect():
            available.append({
                "name": name,
                "installed": True,
                "version": runner.get_version(),
            })
        else:
            available.append({"name": name, "installed": False, "version": None})
    return available
