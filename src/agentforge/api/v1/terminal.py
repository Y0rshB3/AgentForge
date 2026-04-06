"""Terminal WebSocket — PTY remoto para interactuar con workspaces de repositorios.

Permite al usuario:
1. Abrir una terminal en el workspace de un repo (como OpenCode)
2. Ejecutar comandos git, tests, builds directamente
3. Navegar el filesystem del repo clonado
4. Conectar a repos locales sin clonar

El frontend se conecta a /api/v1/terminal/{repo_id} via WebSocket
y envía/recibe texto como un terminal real (usando asyncio subprocess).
"""

import asyncio
import logging
import os
from pathlib import Path

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from agentforge.config import settings
from agentforge.db.engine import async_session

logger = logging.getLogger(__name__)

router = APIRouter(tags=["terminal"])


async def _resolve_workspace(repo_id: str) -> str | None:
    """Resuelve el path del workspace de un repo: local_path o workspace_dir/repo_name."""
    from agentforge.db.models.repository import ConnectionType, Repository

    async with async_session() as db:
        result = await db.execute(select(Repository).where(Repository.id == repo_id))
        repo = result.scalar_one_or_none()
        if not repo:
            return None

        if repo.connection_type == ConnectionType.LOCAL and repo.local_path:
            return repo.local_path

        repo_name = repo.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        return str(Path(settings.workspace_dir) / repo_name)


@router.websocket("/terminal/{repo_id}")
async def terminal_websocket(websocket: WebSocket, repo_id: str):
    """Terminal interactiva via WebSocket.

    Protocolo:
    - Cliente envía texto (comandos)
    - Servidor responde con stdout/stderr del comando
    - Mensaje especial: {"type": "resize", "cols": 80, "rows": 24}
    """
    await websocket.accept()

    workspace = await _resolve_workspace(repo_id)
    if not workspace or not Path(workspace).exists():
        await websocket.send_text(f"\r\n\x1b[31mError: Workspace not found for repo {repo_id[:8]}...\x1b[0m\r\n")
        await websocket.send_text(f"Path: {workspace}\r\n")
        await websocket.send_text("Make sure the repo is cloned or has a valid local_path.\r\n")
        await websocket.close()
        return

    logger.info("Terminal opened for repo %s at %s", repo_id[:8], workspace)

    # Banner
    await websocket.send_text(
        f"\x1b[36m╔═══════════════════════════════════════════╗\x1b[0m\r\n"
        f"\x1b[36m║\x1b[0m  \x1b[1mAgentForge Terminal\x1b[0m                      \x1b[36m║\x1b[0m\r\n"
        f"\x1b[36m║\x1b[0m  Repo: {repo_id[:8]}...                        \x1b[36m║\x1b[0m\r\n"
        f"\x1b[36m║\x1b[0m  Path: {workspace[:35]:<35} \x1b[36m║\x1b[0m\r\n"
        f"\x1b[36m╚═══════════════════════════════════════════╝\x1b[0m\r\n\r\n"
    )

    shell = os.environ.get("SHELL", "/bin/bash")

    try:
        process = await asyncio.create_subprocess_exec(
            shell, "--login",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=workspace,
            env={
                **os.environ,
                "TERM": "xterm-256color",
                "AGENTFORGE_REPO_ID": repo_id,
                "AGENTFORGE_WORKSPACE": workspace,
                "PS1": "\\x1b[35magentforge\\x1b[0m:\\x1b[36m\\W\\x1b[0m$ ",
            },
        )

        async def read_output():
            try:
                while True:
                    data = await process.stdout.read(4096)
                    if not data:
                        break
                    await websocket.send_text(data.decode(errors="replace"))
            except Exception:
                pass

        output_task = asyncio.create_task(read_output())

        try:
            while True:
                message = await websocket.receive_text()
                if process.stdin:
                    process.stdin.write(message.encode())
                    await process.stdin.drain()
        except WebSocketDisconnect:
            pass
        finally:
            output_task.cancel()
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=5)
                except TimeoutError:
                    process.kill()

    except Exception as e:
        logger.exception("Terminal error for repo %s: %s", repo_id[:8], e)
        await websocket.send_text(f"\r\n\x1b[31mTerminal error: {e}\x1b[0m\r\n")

    logger.info("Terminal closed for repo %s", repo_id[:8])


@router.post("/terminal/exec/{repo_id}")
async def execute_command(repo_id: str, command: str):
    """Ejecuta un comando simple en el workspace del repo (sin WebSocket).

    Útil para operaciones rápidas: git status, ls, etc.
    """
    workspace = await _resolve_workspace(repo_id)
    if not workspace or not Path(workspace).exists():
        return {"error": "Workspace not found", "path": workspace}

    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            cwd=workspace,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)

        return {
            "exit_code": proc.returncode,
            "stdout": stdout.decode(errors="replace"),
            "stderr": stderr.decode(errors="replace"),
            "workspace": workspace,
        }
    except TimeoutError:
        return {"error": "Command timed out (30s)", "command": command}
