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
from pathlib import Path


class CodeRunnerResult:
    def __init__(self):
        self.success = False
        self.output = ""
        self.files_modified = []
        self.tokens_used = 0
        self.error = None
        self.session_id = None  # Claude Code session ID for resume
        self.cost = 0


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

    def __init__(self, auto_approve=False, model=None, max_budget=None, agents=None, active_agent=None, use_mcp=True):
        self.auto_approve = auto_approve
        self.model = model
        self.max_budget = max_budget
        self.agents = agents
        self.active_agent = active_agent
        self.use_mcp = use_mcp  # Use MCP instead of --append-system-prompt for RAG

    def detect(self) -> bool:
        return shutil.which("claude") is not None

    def get_version(self) -> str:
        try:
            result = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=5)
            return result.stdout.strip()
        except Exception:
            return "unknown"

    async def execute(self, prompt: str, cwd: str, context: str = "",
                      on_event=None, resume_session: str | None = None) -> CodeRunnerResult:
        result = CodeRunnerResult()

        if resume_session:
            cmd = ["claude", "--resume", resume_session, "-p", prompt,
                   "--output-format", "stream-json", "--verbose"]
        else:
            cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose"]

        if self.auto_approve:
            cmd.append("--dangerously-skip-permissions")

        # RAG context: prefer MCP (Claude searches when needed) over static context dump
        mcp_config = Path.home() / ".claude" / "mcp_servers.json"
        if self.use_mcp and mcp_config.exists():
            try:
                mcp_data = json.loads(mcp_config.read_text())
                if "agentforge" in mcp_data:
                    # MCP is configured — Claude Code will use rag_search tool directly
                    pass  # No need to append context, MCP handles it
                elif context:
                    cmd.extend(["--append-system-prompt", f"Project context from RAG:\n{context}"])
            except Exception:
                if context:
                    cmd.extend(["--append-system-prompt", f"Project context from RAG:\n{context}"])
        elif context:
            cmd.extend(["--append-system-prompt", f"Project context from RAG:\n{context}"])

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

        self._process = None  # Track for cleanup

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._process = process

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

    async def cleanup(self):
        """Kill any running Claude Code process."""
        if self._process and self._process.returncode is None:
            self._process.terminate()
            try:
                await asyncio.wait_for(self._process.wait(), timeout=5)
            except (TimeoutError, asyncio.TimeoutError):
                self._process.kill()
            self._process = None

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
        """Procesa un evento stream-json de Claude Code.

        Solo emite eventos significativos al dashboard:
        - Cambios de agente (## [agent] - desc)
        - Archivos editados/creados (Edit, Write)
        - Git commands (commit, branch)
        - Resultado final

        NO emite: Read, Glob, Grep, LS, internal tools, verbose text.
        """
        event_type = event.get("type", "")

        if event_type == "assistant":
            content = event.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict):
                    continue

                if block.get("type") == "text":
                    text = block.get("text", "")
                    result.output += text + "\n"

                    if on_event:
                        agent, msg, is_done = self._detect_agent_switch(text)
                        if agent and is_done:
                            await on_event("agent_completed", agent=agent, summary=msg)
                        elif agent:
                            await on_event("agent_started", agent=agent, message=msg)
                        # Only emit significant thinking (skip short/noisy lines)
                        elif len(text.strip()) > 50 and not text.strip().startswith(("```", "//", "#", "import ")):
                            # Summarize: first sentence only
                            summary = text.strip().split(". ")[0][:150]
                            if summary:
                                await on_event("thinking", message=summary)

                elif block.get("type") == "tool_use":
                    tool = block.get("name", "")
                    tool_input = block.get("input", {})

                    # Only emit file changes and significant commands
                    if tool == "Edit" and on_event:
                        file = tool_input.get("file_path", "")
                        short = file.split("/")[-1] if "/" in file else file
                        await on_event("code_generated", message=f"Editing: {short}", file=file)
                        if file not in result.files_modified:
                            result.files_modified.append(file)

                    elif tool == "Write" and on_event:
                        file = tool_input.get("file_path", "")
                        short = file.split("/")[-1] if "/" in file else file
                        await on_event("code_generated", message=f"Creating: {short}", file=file)
                        if file not in result.files_modified:
                            result.files_modified.append(file)

                    elif tool == "Bash" and on_event:
                        cmd = tool_input.get("command", "")
                        # Only show git commands and test runs
                        if any(kw in cmd for kw in ("git ", "npm test", "pytest", "npm run")):
                            await on_event("command", message=f"$ {cmd[:120]}")

                    # Skip: Read, Glob, Grep, LS, etc (internal tools, not interesting)

        elif event_type == "result":
            cost = event.get("total_cost_usd", 0)
            tokens = event.get("total_tokens", 0)
            result.tokens_used = tokens
            result.cost = cost
            result.session_id = event.get("session_id")
            if on_event:
                summary = f"Cost: ${cost:.4f} | {tokens:,} tokens" if cost else f"{tokens:,} tokens"
                await on_event("runner_completed", summary=summary, tokens=tokens)

        # Capture session_id from any event that has it
        if not result.session_id:
            sid = event.get("session_id") or event.get("sessionId")
            if sid:
                result.session_id = sid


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
            cmd_args = [self.command, *args.split()]
            process = await asyncio.create_subprocess_exec(
                *cmd_args,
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
