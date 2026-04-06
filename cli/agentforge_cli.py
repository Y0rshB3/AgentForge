#!/usr/bin/env python3
"""AgentForge CLI — conecta tu máquina local al sistema multi-agente.

Instalación:
    pip install -e .   (desde el root del proyecto)
    # o copiar este archivo y ejecutar directamente

Uso:
    agentforge login                     # Auth OAuth (abre navegador)
    agentforge connect                   # Conectar como worker local
    agentforge attach /path/to/repo      # Registrar repo local en un proyecto
    agentforge status                    # Ver estado de conexión
    agentforge projects                  # Listar proyectos
    agentforge repos                     # Listar repos del proyecto activo
    agentforge exec "git status"         # Ejecutar comando en repo activo

Flujo:
    1. `agentforge login` → abre browser → OAuth → guarda token en ~/.agentforge/config.json
    2. `agentforge connect` → WebSocket al API → escucha tareas → ejecuta en local
    3. Desde la web app, creas tareas → el CLI las ejecuta usando tus repos/SSH keys
"""

import argparse
import asyncio
import http.server
import json
import logging
import os
import signal
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from pathlib import Path

logger = logging.getLogger("agentforge")

CONFIG_DIR = Path.home() / ".agentforge"
CONFIG_FILE = CONFIG_DIR / "config.json"
DEFAULT_API = "http://localhost:9000"


# ─── Config Management ───────────────────────────────────────────────

def load_config() -> dict:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {}


def save_config(config: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, indent=2))
    CONFIG_FILE.chmod(0o600)


def get_api_url() -> str:
    return load_config().get("api_url", DEFAULT_API)


def get_token() -> str | None:
    return load_config().get("token")


def api_headers() -> dict:
    token = get_token()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


# ─── HTTP helpers ─────────────────────────────────────────────────────

def api_get(path: str) -> dict:
    import urllib.request
    req = urllib.request.Request(f"{get_api_url()}/api/v1{path}", headers=api_headers())
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def api_post(path: str, data: dict | None = None) -> dict:
    import urllib.request
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(f"{get_api_url()}/api/v1{path}", data=body, headers=api_headers(), method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


# ─── LOGIN ────────────────────────────────────────────────────────────

def cmd_login(args):
    """Login via OAuth (abre browser) o email/password."""
    api_url = args.api_url or DEFAULT_API

    if args.email:
        # Login por email/password
        password = args.password or input("Password: ")
        import urllib.request
        body = json.dumps({"email": args.email, "password": password}).encode()
        req = urllib.request.Request(
            f"{api_url}/api/v1/auth/login",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read())
            save_config({"api_url": api_url, "token": data["access_token"], "user_id": data["user_id"], "role": data["role"]})
            print(f"\033[32m✓\033[0m Logged in as {args.email} (role: {data['role']})")
            print(f"  Token saved to {CONFIG_FILE}")
        except Exception as e:
            print(f"\033[31m✗\033[0m Login failed: {e}")
            sys.exit(1)
        return

    # OAuth flow: abre browser → callback a localhost → captura token
    print(f"\033[36m⟳\033[0m Opening browser for OAuth login...")
    print(f"  API: {api_url}")

    # Servidor local temporal para capturar el OAuth callback
    token_result = {"token": None}

    class OAuthHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.urlparse(self.path).query
            params = urllib.parse.parse_qs(query)
            if "token" in params:
                token_result["token"] = params["token"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"""<html><body style="background:#0a0a0f;color:#a78bfa;font-family:Inter,sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
                <div style="text-align:center"><h1>AgentForge</h1><p style="color:#22c55e">Login successful! You can close this tab.</p></div></body></html>""")
            else:
                self.send_response(400)
                self.end_headers()

        def log_message(self, format, *args):
            pass  # Silenciar logs HTTP

    server = http.server.HTTPServer(("localhost", 9876), OAuthHandler)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()

    # Abrir browser para OAuth
    oauth_url = f"{api_url}/api/v1/auth/oauth/github?redirect_uri=http://localhost:9876/callback"
    webbrowser.open(oauth_url)

    print("  Waiting for OAuth callback...")
    thread.join(timeout=120)
    server.server_close()

    if token_result["token"]:
        save_config({"api_url": api_url, "token": token_result["token"]})
        print(f"\033[32m✓\033[0m OAuth login successful!")
        print(f"  Token saved to {CONFIG_FILE}")
    else:
        print(f"\033[31m✗\033[0m OAuth timeout or failed")
        print(f"  You can login with email instead: agentforge login --email you@example.com")
        sys.exit(1)


# ─── CONNECT ──────────────────────────────────────────────────────────

def cmd_connect(args):
    """Conectar como worker local — escucha tareas del API y ejecuta en tu máquina."""
    token = get_token()
    if not token:
        print("\033[31m✗\033[0m Not logged in. Run: agentforge login")
        sys.exit(1)

    api_url = get_api_url()
    ws_url = api_url.replace("http://", "ws://").replace("https://", "wss://")

    print(f"\033[36m⟳\033[0m Connecting to AgentForge...")
    print(f"  API:    {api_url}")
    print(f"  Worker: local machine")
    print(f"  Press Ctrl+C to disconnect\n")

    asyncio.run(_connect_worker(ws_url, token))


async def _connect_worker(ws_url: str, token: str):
    """Worker loop: conecta via WebSocket, recibe tareas, ejecuta localmente."""
    try:
        import websockets
    except ImportError:
        # Fallback: polling HTTP
        print("  \033[33m⚠\033[0m websockets not installed, using HTTP polling")
        await _poll_worker(token)
        return

    url = f"{ws_url}/api/v1/ws/worker?token={token}"
    running = True

    def handle_signal(sig, frame):
        nonlocal running
        running = False
        print("\n\033[33m⏹\033[0m  Disconnecting...")

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    while running:
        try:
            async with websockets.connect(url) as ws:
                print(f"\033[32m✓\033[0m Connected as local worker")
                print(f"  Listening for tasks...\n")

                while running:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=30)
                        data = json.loads(msg)
                        await _handle_task_message(data)
                    except asyncio.TimeoutError:
                        # Heartbeat
                        await ws.send(json.dumps({"type": "ping"}))
                    except websockets.ConnectionClosed:
                        break
        except Exception as e:
            if running:
                print(f"\033[33m⚠\033[0m  Connection lost: {e}. Reconnecting in 5s...")
                await asyncio.sleep(5)

    print("\033[32m✓\033[0m Disconnected")


async def _poll_worker(token: str):
    """Fallback: polling HTTP cada 5 segundos para buscar tareas pendientes."""
    running = True

    def handle_signal(sig, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, handle_signal)

    print(f"\033[32m✓\033[0m Connected (HTTP polling mode)")
    print(f"  Checking for tasks every 5s...\n")

    while running:
        try:
            tasks = api_get("/tasks/?status=pending")
            for task in tasks:
                print(f"\033[36m→\033[0m Task found: {task['title']}")
                # En producción, aquí se ejecutaría el Leader graph localmente
        except Exception:
            pass
        await asyncio.sleep(5)


async def _handle_task_message(data: dict):
    """Procesa un mensaje de tarea recibido del API."""
    msg_type = data.get("type", "")

    if msg_type == "task_assigned":
        task_id = data.get("task_id", "")
        title = data.get("title", "")
        print(f"\033[36m→\033[0m Task assigned: {title} ({task_id[:8]}...)")
        print(f"  Executing locally...")

    elif msg_type == "agent_started":
        print(f"  \033[33m⟳\033[0m Agent {data.get('agent', '')} started: {data.get('title', '')}")

    elif msg_type == "agent_completed":
        print(f"  \033[32m✓\033[0m Agent {data.get('agent', '')} done: {data.get('summary', '')}")

    elif msg_type == "pr_created":
        print(f"  \033[35m⬆\033[0m PR created: {data.get('pr_url', '')}")

    elif msg_type == "ping":
        pass


# ─── ATTACH ───────────────────────────────────────────────────────────

def cmd_attach(args):
    """Registrar un repo local en un proyecto de AgentForge."""
    token = get_token()
    if not token:
        print("\033[31m✗\033[0m Not logged in. Run: agentforge login")
        sys.exit(1)

    local_path = os.path.abspath(args.path)
    if not os.path.exists(local_path):
        print(f"\033[31m✗\033[0m Path not found: {local_path}")
        sys.exit(1)

    if not os.path.exists(os.path.join(local_path, ".git")):
        print(f"\033[31m✗\033[0m Not a git repo: {local_path}")
        sys.exit(1)

    # Detectar nombre del repo y remote URL
    try:
        result = subprocess.run(["git", "remote", "get-url", "origin"], cwd=local_path, capture_output=True, text=True)
        remote_url = result.stdout.strip() if result.returncode == 0 else local_path
    except Exception:
        remote_url = local_path

    try:
        result = subprocess.run(["git", "branch", "--show-current"], cwd=local_path, capture_output=True, text=True)
        branch = result.stdout.strip() or "main"
    except Exception:
        branch = "main"

    repo_name = args.name or os.path.basename(local_path)

    # Detectar connection type
    connection_type = "local"
    if remote_url.startswith("git@"):
        connection_type = "ssh"
    elif remote_url.startswith("https://"):
        connection_type = "https"

    # Detectar platform
    platform = "github"
    if "gitlab" in remote_url:
        platform = "gitlab"
    elif "bitbucket" in remote_url:
        platform = "bitbucket"

    print(f"\033[36m⟳\033[0m Attaching repo...")
    print(f"  Path:     {local_path}")
    print(f"  Remote:   {remote_url}")
    print(f"  Branch:   {branch}")
    print(f"  Type:     {connection_type}")
    print(f"  Platform: {platform}")

    if not args.project_id:
        # Listar proyectos para elegir
        projects = api_get("/projects/")
        if not projects:
            print(f"\n\033[33m⚠\033[0m  No projects found. Create one first in the dashboard.")
            sys.exit(1)

        print(f"\n  Available projects:")
        for i, p in enumerate(projects):
            repos_count = len(p.get("repositories", []))
            print(f"    [{i+1}] {p['name']} ({repos_count} repos)")

        choice = input(f"\n  Select project [1-{len(projects)}]: ").strip()
        try:
            project = projects[int(choice) - 1]
        except (ValueError, IndexError):
            print("\033[31m✗\033[0m Invalid choice")
            sys.exit(1)
        project_id = project["id"]
    else:
        project_id = args.project_id

    # Registrar repo
    data = api_post("/repositories/", {
        "project_id": project_id,
        "name": repo_name,
        "repo_url": remote_url,
        "default_branch": branch,
        "git_platform": platform,
        "connection_type": connection_type,
        "local_path": local_path,
    })

    print(f"\n\033[32m✓\033[0m Repo attached: {data['name']} ({data['id'][:8]}...)")
    print(f"  Project: {project_id[:8]}...")
    print(f"  You can now create tasks for this repo in the dashboard.")


# ─── STATUS ───────────────────────────────────────────────────────────

def cmd_status(args):
    """Mostrar estado de la conexión."""
    config = load_config()

    if not config.get("token"):
        print("\033[31m✗\033[0m Not logged in")
        print("  Run: agentforge login")
        return

    api_url = config.get("api_url", DEFAULT_API)
    print(f"\033[32m✓\033[0m Logged in")
    print(f"  API:   {api_url}")
    print(f"  Role:  {config.get('role', 'unknown')}")
    print(f"  Token: {CONFIG_FILE}")

    try:
        health = api_get("/health")
        print(f"  API:   \033[32monline\033[0m (v{health.get('version', '?')})")
    except Exception:
        print(f"  API:   \033[31moffline\033[0m")


# ─── PROJECTS ─────────────────────────────────────────────────────────

def cmd_projects(args):
    """Listar proyectos."""
    if not get_token():
        print("\033[31m✗\033[0m Not logged in. Run: agentforge login")
        sys.exit(1)

    projects = api_get("/projects/")
    if not projects:
        print("No projects found.")
        return

    for p in projects:
        repos = p.get("repositories", [])
        print(f"\n\033[1m{p['name']}\033[0m  ({p['id'][:8]}...)")
        if p.get("description"):
            print(f"  {p['description']}")
        if repos:
            for r in repos:
                icon = {"local": "📂", "ssh": "🔑", "https": "🔗"}.get(r.get("connection_type", ""), "📁")
                rag = "\033[32m●\033[0m" if r.get("rag_indexed") else "\033[33m○\033[0m"
                print(f"  {icon} {r['name']} — {r['repo_url'][:50]} {rag}")
        else:
            print(f"  (no repos — use: agentforge attach /path/to/repo)")


# ─── EXEC ─────────────────────────────────────────────────────────────

def cmd_exec(args):
    """Ejecutar un comando en el directorio actual (debe ser un repo registrado)."""
    cwd = os.getcwd()
    command = " ".join(args.command)

    print(f"\033[36m$\033[0m {command}")
    result = subprocess.run(command, shell=True, cwd=cwd)
    sys.exit(result.returncode)


# ─── MAIN ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="agentforge",
        description="AgentForge CLI — connect your local machine to the multi-agent system",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    sub = parser.add_subparsers(dest="command")

    # login
    login_p = sub.add_parser("login", help="Authenticate with AgentForge")
    login_p.add_argument("--api-url", default=None, help=f"API URL (default: {DEFAULT_API})")
    login_p.add_argument("--email", help="Login with email instead of OAuth")
    login_p.add_argument("--password", help="Password (prompted if not given)")

    # connect
    sub.add_parser("connect", help="Connect as local worker (listen for tasks)")

    # attach
    attach_p = sub.add_parser("attach", help="Register a local repo to a project")
    attach_p.add_argument("path", help="Path to local git repo")
    attach_p.add_argument("--name", help="Repo name (default: directory name)")
    attach_p.add_argument("--project-id", help="Project ID (prompted if not given)")

    # status
    sub.add_parser("status", help="Show connection status")

    # projects
    sub.add_parser("projects", help="List projects and repos")

    # exec
    exec_p = sub.add_parser("exec", help="Run command in current directory")
    exec_p.add_argument("command", nargs="+", help="Command to execute")

    args = parser.parse_args()

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)

    commands = {
        "login": cmd_login,
        "connect": cmd_connect,
        "attach": cmd_attach,
        "status": cmd_status,
        "projects": cmd_projects,
        "exec": cmd_exec,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
