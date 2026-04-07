"""Terminal WebSocket — PTY remoto para interactuar con workspaces de repositorios.

Requiere autenticación JWT para ambos endpoints.
"""

import asyncio
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from agentforge.auth.deps import require_auth
from agentforge.auth.jwt import TokenPayload, verify_token
from agentforge.config import settings
from agentforge.db.engine import async_session

logger = logging.getLogger(__name__)

router = APIRouter(tags=["terminal"])

# Allowed commands for the REST exec endpoint (whitelist)
ALLOWED_COMMANDS = {"git status", "git log", "git diff", "git branch", "ls", "pwd", "cat", "head", "tail"}


async def _resolve_workspace(repo_id: str) -> str | None:
    """Resuelve el path del workspace de un repo."""
    from sqlalchemy import select

    from agentforge.db.models.repository import Repository

    async with async_session() as db:
        result = await db.execute(select(Repository).where(Repository.id == repo_id))
        repo = result.scalar_one_or_none()
        if not repo:
            return None

        if repo.local_path:
            return repo.local_path

        repo_name = repo.repo_url.rstrip("/").split("/")[-1].replace(".git", "")
        return str(Path(settings.workspace_dir) / repo_name)


@router.websocket("/terminal/{repo_id}")
async def terminal_websocket(websocket: WebSocket, repo_id: str, token: str = ""):
    """Terminal interactiva via WebSocket. Requiere JWT token."""
    # Auth: validate token BEFORE accepting. Only admin/lead can access terminal.
    try:
        payload = verify_token(token)
    except Exception:
        await websocket.close(code=4001, reason="Authentication required")
        return

    if payload.role not in ("admin", "lead"):
        await websocket.close(code=4003, reason="Terminal access requires admin or lead role")
        return

    await websocket.accept()

    workspace = await _resolve_workspace(repo_id)
    if not workspace or not Path(workspace).exists():
        await websocket.send_text(f"\r\n\x1b[31mError: Workspace not found for repo {repo_id[:8]}...\x1b[0m\r\n")
        await websocket.close()
        return

    logger.info("Terminal opened for repo %s by user %s", repo_id[:8], payload.sub[:8])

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
                # Sanitized env: only safe vars, no secrets
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": os.environ.get("HOME", "/tmp"),
                "USER": os.environ.get("USER", "agentforge"),
                "LANG": os.environ.get("LANG", "en_US.UTF-8"),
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
async def execute_command(
    repo_id: str,
    command: str,
    user: TokenPayload = Depends(require_auth),
):
    """Ejecuta un comando en el workspace. Solo comandos de la whitelist."""
    args = command.strip().split()
    if not args:
        return {"error": "Empty command"}

    base_cmd = args[0]
    if base_cmd not in ("git", "ls", "pwd", "cat", "head", "tail"):
        return {"error": f"Command not allowed: '{base_cmd}'. Only git, ls, pwd, cat, head, tail are permitted."}

    workspace = await _resolve_workspace(repo_id)
    if not workspace or not Path(workspace).exists():
        return {"error": "Workspace not found"}

    # For file-reading commands, validate target paths are within workspace
    if base_cmd in ("cat", "head", "tail") and len(args) > 1:
        for file_arg in args[1:]:
            if file_arg.startswith("-"):
                continue  # skip flags like -n
            target = (Path(workspace) / file_arg).resolve()
            if not str(target).startswith(str(Path(workspace).resolve())):
                return {"error": f"Path traversal denied: '{file_arg}'"}

    # Path containment: ensure workspace is valid
    resolved = Path(workspace).resolve()
    if not resolved.exists():
        return {"error": "Workspace path does not exist"}

    try:
        # Use exec, not shell, to prevent injection
        args = command.strip().split()
        proc = await asyncio.create_subprocess_exec(
            *args,
            cwd=workspace,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)

        return {
            "exit_code": proc.returncode,
            "stdout": stdout.decode(errors="replace"),
            "stderr": stderr.decode(errors="replace"),
        }
    except TimeoutError:
        return {"error": "Command timed out (30s)"}
