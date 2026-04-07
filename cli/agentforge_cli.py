#!/usr/bin/env python3
"""AgentForge CLI — connect your local machine to the multi-agent system.

Install:
    curl -sL http://YOUR_API/api/v1/cli/install-script | bash

Usage:
    agentforge login --email you@example.com --password pass
    agentforge connect
    agentforge attach /path/to/repo
    agentforge scan /path/to/repo
    agentforge status
    agentforge projects
    agentforge help
    agentforge uninstall
"""

import argparse
import asyncio
import http.server
import json
import logging
import os
import shutil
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
VERSION = "0.1.0"

LOGO = """
  \033[35m╔══════════════════════════════════╗
  ║\033[0m       \033[1mAgentForge CLI v{version}\033[0m       \033[35m║
  ╚══════════════════════════════════╝\033[0m
"""

HELP_TEXT = """
  \033[1mCOMMANDS\033[0m

    \033[36mlogin\033[0m                  Authenticate with your AgentForge server
      --email EMAIL          Login with email/password
      --password PASS        Password (prompted if omitted)
      --api-url URL          API server URL (default: {api})

    \033[36mconnect\033[0m                Connect as local worker (listens for tasks)
                             Your machine becomes an execution node.
                             The server sends tasks, you execute locally.

    \033[36mattach\033[0m PATH            Register a local git repo to a project
      --name NAME            Custom repo name (default: directory name)
      --project-id ID        Project UUID (prompted if omitted)

    \033[36mscan\033[0m PATH              Index a local repo for RAG search
                             Scans code files, creates embeddings for AI context.

    \033[36mstatus\033[0m                 Show connection status and config
    \033[36mprojects\033[0m               List all projects and their repos
    \033[36mexec\033[0m COMMAND           Run a shell command in current directory
    \033[36muninstall\033[0m              Remove AgentForge CLI from your machine
    \033[36mhelp\033[0m                   Show this help message

  \033[1mEXAMPLES\033[0m

    # First time setup
    \033[90m$\033[0m agentforge login --email dev@mycompany.com --password s3cret
    \033[90m$\033[0m agentforge attach ~/projects/my-app
    \033[90m$\033[0m agentforge connect

    # Register and scan a repo
    \033[90m$\033[0m agentforge attach ~/projects/backend --name backend-api
    \033[90m$\033[0m agentforge scan ~/projects/backend

    # Check what's going on
    \033[90m$\033[0m agentforge status
    \033[90m$\033[0m agentforge projects

  \033[1mHOW IT WORKS\033[0m

    1. \033[36mlogin\033[0m     → authenticates and saves token locally
    2. \033[36mattach\033[0m    → registers your local repo in a project
    3. \033[36mconnect\033[0m   → opens WebSocket to the server
    4. Server sends tasks → CLI executes locally using your repos/SSH keys
    5. Results are sent back → visible in the dashboard

  \033[1mFILES\033[0m

    ~/.agentforge/config.json    Auth token and API URL
    ~/.agentforge/bin/agentforge CLI binary

"""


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


def api_get_raw(base_url: str, path: str) -> dict:
    """GET sin token (para auth flow)."""
    import urllib.request
    req = urllib.request.Request(f"{base_url}/api/v1{path}", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def api_post_raw(base_url: str, path: str, data: dict) -> dict:
    """POST sin token (para auth flow)."""
    import urllib.request
    body = json.dumps(data).encode()
    req = urllib.request.Request(f"{base_url}/api/v1{path}", data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


# ─── LOGIN ────────────────────────────────────────────────────────────

def cmd_login(args):
    """Authenticate with AgentForge."""
    api_url = args.api_url or DEFAULT_API

    if args.email:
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
            print(f"\n  \033[32m✓\033[0m Logged in as \033[1m{args.email}\033[0m (role: {data['role']})")
            print(f"    Token saved to {CONFIG_FILE}\n")
        except Exception as e:
            print(f"\n  \033[31m✗\033[0m Login failed: {e}\n")
            sys.exit(1)
        return

    # Device-flow: pide código → abre dashboard → usuario aprueba → CLI recibe token
    print(f"\n  \033[36m⟳\033[0m Requesting authorization code...")

    try:
        code_data = api_post_raw(api_url, "/cli/auth/request", {})
    except Exception as e:
        print(f"\n  \033[31m✗\033[0m Could not reach API: {e}")
        print(f"    Try: agentforge login --email you@example.com\n")
        sys.exit(1)

    code = code_data["code"]
    expires = code_data.get("expires_in", 300)

    # Detectar dashboard URL (reemplazar puerto API por dashboard)
    dashboard_url = api_url.replace(":9000", ":3001").replace(":8080", ":3001")
    authorize_url = f"{dashboard_url}/cli/authorize?code={code}"

    print(f"\n  Your authorization code is:\n")
    print(f"    \033[1;36m  {code}  \033[0m\n")
    print(f"  Opening AgentForge dashboard to authorize...")
    print(f"  If browser doesn't open, go to:\n")
    print(f"    \033[4m{authorize_url}\033[0m\n")

    webbrowser.open(authorize_url)

    print(f"  Waiting for approval (expires in {expires}s)...")

    # Polling
    import time
    start = time.time()
    while time.time() - start < expires:
        time.sleep(2)
        try:
            result = api_get_raw(api_url, f"/cli/auth/poll?code={code}")
            if result.get("status") == "approved":
                save_config({
                    "api_url": api_url,
                    "token": result["token"],
                    "user_id": result.get("user_id", ""),
                    "role": result.get("role", ""),
                })
                print(f"\n  \033[32m✓\033[0m Login approved! (role: {result.get('role', 'user')})")
                print(f"    Token saved to {CONFIG_FILE}\n")
                return
        except Exception:
            pass
        sys.stdout.write(".")
        sys.stdout.flush()

    print(f"\n\n  \033[31m✗\033[0m Authorization timed out.")
    print(f"    Try: agentforge login --email you@example.com\n")
    sys.exit(1)


# ─── CONNECT ──────────────────────────────────────────────────────────

def cmd_connect(args):
    """Connect as local worker — listen for tasks from the server."""
    token = get_token()
    if not token:
        print("\n  \033[31m✗\033[0m Not logged in. Run: agentforge login\n")
        sys.exit(1)

    api_url = get_api_url()
    ws_url = api_url.replace("http://", "ws://").replace("https://", "wss://")

    print(LOGO.format(version=VERSION))
    print(f"    API:    {api_url}")
    print(f"    Mode:   Local Worker")
    print(f"    Press Ctrl+C to disconnect\n")

    asyncio.run(_connect_worker(ws_url, token))


# Active user responses waiting to be consumed by sessions
_user_responses: dict[str, str] = {}

# Semaphore for parallel task execution (max concurrent tasks)
MAX_CONCURRENT_TASKS = int(os.environ.get("MAX_CONCURRENT_TASKS", "3"))
_task_semaphore: asyncio.Semaphore | None = None
_active_tasks: dict[str, str] = {}  # {task_id: title}


async def _connect_worker(ws_url: str, token: str):
    try:
        import websockets
    except ImportError:
        print("    \033[33m⚠\033[0m websockets not installed. Run: pip install websockets")
        print("    Falling back to HTTP polling...\n")
        await _poll_worker(token)
        return

    global _task_semaphore
    _task_semaphore = asyncio.Semaphore(MAX_CONCURRENT_TASKS)

    url = f"{ws_url}/api/v1/ws/worker?token={token}"
    running = True

    def handle_signal(sig, frame):
        nonlocal running
        running = False
        print("\n  \033[33m⏹\033[0m  Disconnecting...")

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    while running:
        try:
            async with websockets.connect(url) as ws:
                print(f"  \033[32m✓\033[0m Connected as local worker")
                print(f"    Listening for tasks...\n")

                # Run recv loop and task execution concurrently
                async def recv_loop():
                    while running:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=30)
                            data = json.loads(msg)
                            msg_type = data.get("type", "")
                            # Task execution runs as concurrent task so it doesn't block recv
                            if msg_type == "task_assigned":
                                asyncio.create_task(_run_task_with_semaphore(data, ws))
                            else:
                                await _handle_task_message(data, ws)
                        except asyncio.TimeoutError:
                            await ws.send(json.dumps({"type": "ping"}))
                        except Exception:
                            break

                await recv_loop()
        except Exception as e:
            if not running:
                break
            err_str = str(e)
            if "403" in err_str or "4001" in err_str or "401" in err_str:
                print(f"\n  \033[31m✗\033[0m Authentication failed (token expired or invalid).")
                print(f"    Run: agentforge login\n")
                break
            print(f"  \033[33m⚠\033[0m  Connection lost: {e}. Reconnecting in 5s...")
            await asyncio.sleep(5)

    # Cleanup any running code runner processes
    try:
        from code_runners import ClaudeCodeRunner
        runner = ClaudeCodeRunner()
        await runner.cleanup()
    except Exception:
        pass

    print("  \033[32m✓\033[0m Disconnected (all processes cleaned up)\n")


async def _poll_worker(token: str):
    running = True

    def handle_signal(sig, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, handle_signal)

    print(f"  \033[32m✓\033[0m Connected (HTTP polling mode)")
    print(f"    Checking for tasks every 5s...\n")

    while running:
        try:
            tasks = api_get("/tasks/?status=pending")
            for task in tasks:
                print(f"  \033[36m→\033[0m Task: {task['title']}")
        except Exception:
            pass
        await asyncio.sleep(5)


async def _run_task_with_semaphore(data: dict, ws=None):
    """Wraps task execution with semaphore for concurrency control."""
    task_id = data.get("task_id", "?")
    title = data.get("title", "")

    if len(_active_tasks) >= MAX_CONCURRENT_TASKS:
        print(f"  \033[33m⚠\033[0m  Max concurrent tasks ({MAX_CONCURRENT_TASKS}) reached. Queuing: {title[:50]}")

    async with _task_semaphore:
        _active_tasks[task_id] = title
        active = len(_active_tasks)
        if active > 1:
            print(f"  \033[36m⟳\033[0m Running {active} tasks in parallel")
        try:
            await _handle_task_message(data, ws)
        finally:
            _active_tasks.pop(task_id, None)


async def _handle_task_message(data: dict, ws=None):
    msg_type = data.get("type", "")

    if msg_type == "task_assigned":
        task_id = data.get("task_id", "")
        title = data.get("title", "")
        description = data.get("description", "")
        project_id = data.get("project_id", "")
        mode = data.get("mode", "terminal")
        resume_session = data.get("resume_session")
        print(f"  \033[36m→\033[0m Task assigned: \033[1m{title}\033[0m ({task_id[:8]}...)")
        if resume_session:
            print(f"    Resuming session: {resume_session[:12]}...")
        else:
            print(f"    Mode: {mode} | Description: {description[:80]}")
        await _execute_task(ws, task_id, title, description, project_id, mode, resume_session)

    elif msg_type == "user_response":
        # User responded from dashboard — forward to active session
        task_id = data.get("task_id", "")
        message = data.get("message", "")
        print(f"  \033[36m←\033[0m User response for {task_id[:8]}: {message[:80]}")
        # Store for the active session to pick up
        _user_responses[task_id] = message

    elif msg_type == "scan_request":
        repo_path = data.get("local_path", "")
        repo_id = data.get("repo_id", "")
        print(f"  \033[36m📡\033[0m Scan requested: {repo_path}")
        if os.path.exists(repo_path):
            print(f"    Scanning files...")
            count = _scan_local(repo_path)
            print(f"    \033[32m✓\033[0m Scanned {count} files")
            if ws:
                await ws.send(json.dumps({
                    "type": "scan_result",
                    "repo_id": repo_id,
                    "file_count": count,
                    "success": True,
                }))
        else:
            print(f"    \033[31m✗\033[0m Path not found: {repo_path}")
            if ws:
                await ws.send(json.dumps({
                    "type": "scan_result",
                    "repo_id": repo_id,
                    "success": False,
                    "error": f"Path not found: {repo_path}",
                }))

    elif msg_type == "agent_started":
        print(f"    \033[33m⟳\033[0m Agent {data.get('agent', '')} started")

    elif msg_type == "agent_completed":
        print(f"    \033[32m✓\033[0m Agent {data.get('agent', '')} done: {data.get('summary', '')}")

    elif msg_type == "pr_created":
        print(f"    \033[35m⬆\033[0m PR: {data.get('pr_url', '')}")

    elif msg_type in ("pong", "heartbeat", "ping"):
        pass


async def _execute_task(ws, task_id: str, title: str, description: str, project_id: str, mode: str = "terminal", resume_session: str | None = None):
    """Ejecuta una tarea usando CodeRunner o API fallback."""
    api_url = get_api_url()

    STEP_ICONS = {
        'task_started': '🚀', 'planning': '📋', 'context_loaded': '📚',
        'runner_started': '⚡', 'agent_started': '🤖', 'agent_completed': '✅',
        'agent_failed': '❌', 'thinking': '🧠', 'code_generated': '💻',
        'output': '📄', 'task_completed': '🎉', 'task_failed': '💥', 'error': '⚠️',
    }

    async def emit(event_type: str, **kwargs):
        if ws:
            await ws.send(json.dumps({"type": event_type, "task_id": task_id, **kwargs}))
            await asyncio.sleep(0.05)
        msg = kwargs.get('message', kwargs.get('summary', kwargs.get('error', '')))
        icon = STEP_ICONS.get(event_type, '📌')
        print(f"    {icon} {event_type}: {msg}")

    try:
        await emit("task_started", message=f"Starting: {title} (mode: {mode})")

        # API mode: analysis only, no code changes
        if mode == "api":
            await _execute_task_api_fallback(ws, task_id, title, description, api_url, emit)
            return

        # Terminal mode: use CodeRunner
        from code_runners import get_runner

        runner_type = os.environ.get("CODE_RUNNER", "claude")

        # Find repo path
        repo_path = await _find_repo_path(project_id, api_url)
        if not repo_path:
            await emit("error", message="No local repo found for this project. Use 'agentforge attach' first.")
            await _execute_task_api_fallback(ws, task_id, title, description, api_url, emit)
            return

        await emit("context_loaded", message=f"Working in: {repo_path}")

        # RAG: search for relevant code context
        rag_context = await _search_rag_context(project_id, title, description, api_url)
        if rag_context:
            await emit("context_loaded", message=f"RAG found {rag_context['file_count']} relevant files")
        else:
            await emit("context_loaded", message="No RAG index available, Claude Code will explore the repo")

        # Load project agents from API
        agents_config = await _load_project_agents(project_id, api_url)
        leader_agent = None
        if agents_config:
            agent_names = list(agents_config.keys())
            leader_agent = next((k for k, v in agents_config.items() if v.get("_role") == "leader"), None)
            await emit("planning", message=f"Agents loaded: {', '.join(agent_names)}" + (f" | Leader: {leader_agent}" if leader_agent else ""))
        else:
            await emit("planning", message="No custom agents configured. Using default Claude Code agent.")

        # Clean agent configs (remove internal fields)
        clean_agents = {}
        for name, cfg in (agents_config or {}).items():
            clean_agents[name] = {
                "description": cfg.get("description", ""),
                "prompt": cfg.get("prompt", ""),
            }

        # Create runner with agents
        auto_approve = os.environ.get("CODE_RUNNER_AUTO_APPROVE", "true").lower() == "true"
        runner = get_runner(
            runner_type,
            auto_approve=auto_approve,
            agents=clean_agents if clean_agents else None,
            active_agent=leader_agent,
        )

        if not runner.detect():
            await emit("error", message=f"Code runner '{runner_type}' not installed. Falling back to API-only mode.")
            await _execute_task_api_fallback(ws, task_id, title, description, api_url, emit)
            return

        version = runner.get_version()
        await emit("runner_started", message=f"Using {runner.name} ({version})" + (f" | Agent: {leader_agent}" if leader_agent else ""))

        # Build prompt with structured agent workflow
        agent_list = ", ".join(agents_config.keys()) if agents_config else "general"

        # Generate branch name from task
        branch_name = f"feature/task-{task_id[:8]}"

        prompt = f"""Task: {title}
Description: {description}

IMPORTANT WORKFLOW — Follow these steps exactly:

1. FIRST create a new branch:
   $ git checkout -b {branch_name}

2. Work as a team of agents: [{agent_list}].
   For each phase, announce which agent is working:
   - "## [AGENT_NAME] - What this agent will do"
   - When done: "## [AGENT_NAME] DONE - Summary"

3. After making all changes, the AUDITOR must review:
   ## [auditor] - Reviewing all changes
   $ git diff
   Review the diff for: security issues, code quality, bugs, best practices.
   ## [auditor] DONE - Approved (or list issues found)

4. ONLY if auditor approves, commit to the branch:
   $ git add -A
   $ git commit -m "feat: {title}"

5. Do NOT push or create PRs. Just commit locally.

Example:
## [leader] - Analyzing task
(brief plan)
## [leader] DONE - Plan: 1) Backend endpoint, 2) Frontend component, 3) Review
## [backend] - Creating the API endpoint
(make code changes)
## [backend] DONE - Added POST /api/upload endpoint with multer
## [frontend] - Adding upload component
(make UI changes)
## [frontend] DONE - Created AvatarUpload.vue component
## [auditor] - Reviewing all changes
(review git diff)
## [auditor] DONE - Approved. No security issues found.
$ git add -A && git commit -m "feat: {title}"

Start now."""

        # Execute with CodeRunner
        active = leader_agent or "leader"
        await emit("agent_started", agent=active, message=f"{active} is analyzing the task...")

        result = await runner.execute(
            prompt=prompt,
            cwd=repo_path,
            context=rag_context.get("context_text", "") if rag_context else "",
            on_event=emit,
            resume_session=resume_session,
        )

        if result.success:
            summary_parts = []
            if result.files_modified:
                summary_parts.append(f"Modified: {', '.join(result.files_modified[:5])}")
            if result.tokens_used:
                summary_parts.append(f"Tokens: {result.tokens_used}")
            summary = " | ".join(summary_parts) if summary_parts else "Task completed"

            await emit("task_completed", message=summary)

            if ws:
                await ws.send(json.dumps({
                    "type": "task_result",
                    "task_id": task_id,
                    "success": True,
                    "summary": summary,
                    "files_modified": result.files_modified,
                    "session_id": result.session_id,
                }))
            print(f"  \033[32m✓\033[0m Task completed: {title}\n")
        else:
            await emit("task_failed", error=result.error or "Unknown error")
            if ws:
                await ws.send(json.dumps({
                    "type": "task_result",
                    "task_id": task_id,
                    "success": False,
                    "error": result.error,
                }))
            print(f"  \033[31m✗\033[0m Task failed: {result.error}\n")

    except Exception as e:
        await emit("task_failed", error=str(e))
        if ws:
            await ws.send(json.dumps({
                "type": "task_result",
                "task_id": task_id,
                "success": False,
                "error": str(e),
            }))
        print(f"  \033[31m✗\033[0m Task failed: {e}\n")


async def _search_rag_context(project_id: str, title: str, description: str, api_url: str) -> dict | None:
    """Busca contexto relevante en el índice RAG del proyecto."""
    try:
        import urllib.request

        query = f"{title} {description}"
        encoded_q = urllib.parse.quote(query[:200])
        req = urllib.request.Request(
            f"{api_url}/api/v1/search/rag?q={encoded_q}&project_id={project_id}&n_results=8",
            headers=api_headers(),
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())

        if data.get("file_count", 0) > 0:
            return data
    except Exception as e:
        print(f"    \033[33m⚠\033[0m RAG search failed: {e}")
    return None


async def _load_project_agents(project_id: str, api_url: str) -> dict | None:
    """Carga los agentes del proyecto y los convierte en formato Claude Code --agents."""
    try:
        import urllib.request

        # Get project agents
        req = urllib.request.Request(
            f"{api_url}/api/v1/projects/{project_id}/agents/",
            headers=api_headers(),
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            project_agents = json.loads(resp.read())

        if not project_agents:
            return None

        # Get agent definitions for custom prompts
        try:
            req2 = urllib.request.Request(
                f"{api_url}/api/v1/agent-definitions/",
                headers=api_headers(),
            )
            with urllib.request.urlopen(req2, timeout=10) as resp:
                definitions = json.loads(resp.read())
            defs_by_name = {d["name"]: d for d in definitions}
        except Exception:
            defs_by_name = {}

        # Default system prompts for built-in agents
        DEFAULT_PROMPTS = {
            "leader": "You are the Leader agent. You orchestrate the development pipeline: analyze the task, plan subtasks, and coordinate other agents. You decide which agents to involve and in what order.",
            "backend": "You are the Backend agent. You specialize in server-side code: APIs, database models, services, middleware, authentication, and business logic.",
            "frontend": "You are the Frontend agent. You specialize in UI: React/Vue components, pages, styling, state management, and client-side logic.",
            "qa": "You are the QA agent. You write and run tests: unit tests, integration tests, E2E tests with Playwright. You verify code quality and catch bugs.",
            "auditor": "You are the Auditor agent. You review code for security vulnerabilities, best practices, performance issues, and code quality. You are the quality gate before any PR.",
            "devops": "You are the DevOps agent. You handle Docker, CI/CD pipelines, deployment configs, infrastructure, and operational reliability.",
            "security": "You are the Security agent. You scan for OWASP vulnerabilities, secrets in code, dependency issues, and security best practices.",
            "documentation": "You are the Documentation agent. You write READMEs, API docs, ADRs, code comments, and usage guides.",
        }

        agents = {}
        for pa in project_agents:
            if not pa.get("is_active", True):
                continue

            agent_type = pa["agent_type"]
            role = pa.get("role", "sub_agent")

            # Try custom definition first, then custom_prompt, then default
            definition = defs_by_name.get(agent_type, {})
            prompt = (
                pa.get("custom_prompt")
                or definition.get("system_prompt")
                or DEFAULT_PROMPTS.get(agent_type, f"You are the {agent_type} agent.")
            )

            description = definition.get("description", f"{agent_type.title()} agent")

            # Add skills if available
            skills = definition.get("skills", [])
            if skills:
                skills_text = "\n".join([f"- {s['name']}: {s.get('description', '')}" for s in skills])
                prompt += f"\n\nYour skills:\n{skills_text}"

            agents[agent_type] = {
                "description": description,
                "prompt": prompt,
                "_role": role,  # internal, removed before passing to CLI
            }

        return agents if agents else None

    except Exception as e:
        print(f"    \033[33m⚠\033[0m Failed to load agents: {e}")
        return None


async def _find_repo_path(project_id: str, api_url: str) -> str | None:
    """Busca el local_path del primer repo del proyecto."""
    try:
        import urllib.request
        req = urllib.request.Request(
            f"{api_url}/api/v1/repositories/by-project/{project_id}",
            headers=api_headers(),
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            repos = json.loads(resp.read())
        for r in repos:
            if r.get("local_path") and os.path.exists(r["local_path"]):
                return r["local_path"]
    except Exception:
        pass
    return None


async def _execute_task_api_fallback(ws, task_id, title, description, api_url, emit):
    """Fallback: ejecuta via API /ai/chat cuando no hay code runner."""
    import urllib.request

    await emit("planning", message="Using API-only mode (no code runner). Analysis only, no code changes.")

    try:
        req = urllib.request.Request(
            f"{api_url}/api/v1/ai/chat",
            data=json.dumps({
                "code": "",
                "instruction": f"Analyze and provide implementation plan for: {title}\n{description}",
                "language": "text",
                "file_path": "",
            }).encode(),
            headers={**api_headers(), "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
            response = data.get("response", "No response")

        await emit("agent_completed", agent="api", summary=response[:300])
        await emit("task_completed", message="Analysis complete (no code changes - install a code runner for full execution)")

        if ws:
            await ws.send(json.dumps({
                "type": "task_result",
                "task_id": task_id,
                "success": True,
                "summary": f"Analysis: {response[:200]}",
            }))
    except Exception as e:
        await emit("task_failed", error=str(e))
        if ws:
            await ws.send(json.dumps({"type": "task_result", "task_id": task_id, "success": False, "error": str(e)}))


def _scan_local(path: str) -> int:
    """Scan local files and count indexable files."""
    SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}
    EXTENSIONS = {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs", ".rb", ".php",
                  ".c", ".cpp", ".h", ".cs", ".swift", ".kt", ".scala", ".vue", ".svelte",
                  ".md", ".yaml", ".yml", ".toml", ".json", ".sql", ".sh", ".dockerfile"}
    count = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in EXTENSIONS:
                count += 1
    return count


# ─── ATTACH ───────────────────────────────────────────────────────────

def cmd_attach(args):
    """Register a local git repo to a project."""
    token = get_token()
    if not token:
        print("\n  \033[31m✗\033[0m Not logged in. Run: agentforge login\n")
        sys.exit(1)

    local_path = os.path.abspath(args.path)
    if not os.path.exists(local_path):
        print(f"\n  \033[31m✗\033[0m Path not found: {local_path}\n")
        sys.exit(1)

    if not os.path.exists(os.path.join(local_path, ".git")):
        print(f"\n  \033[31m✗\033[0m Not a git repo: {local_path}\n")
        sys.exit(1)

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

    # Attach siempre es local — el repo está en tu máquina
    connection_type = "local"

    platform = "github"
    if "gitlab" in remote_url:
        platform = "gitlab"
    elif "bitbucket" in remote_url:
        platform = "bitbucket"

    print(f"\n  \033[36m⟳\033[0m Attaching repo...")
    print(f"    Path:     {local_path}")
    print(f"    Remote:   {remote_url}")
    print(f"    Branch:   {branch}")
    print(f"    Type:     {connection_type}")

    if not args.project_id:
        projects = api_get("/projects/")
        if not projects:
            print(f"\n  \033[33m⚠\033[0m  No projects found. Create one in the dashboard.\n")
            sys.exit(1)

        print(f"\n    Available projects:")
        for i, p in enumerate(projects):
            repos_count = len(p.get("repositories", []))
            print(f"      [{i+1}] {p['name']} ({repos_count} repos)")

        choice = input(f"\n    Select project [1-{len(projects)}]: ").strip()
        try:
            project = projects[int(choice) - 1]
        except (ValueError, IndexError):
            print("  \033[31m✗\033[0m Invalid choice")
            sys.exit(1)
        project_id = project["id"]
    else:
        project_id = args.project_id

    data = api_post("/repositories/", {
        "project_id": project_id,
        "name": repo_name,
        "repo_url": remote_url,
        "default_branch": branch,
        "git_platform": platform,
        "connection_type": connection_type,
        "local_path": local_path,
    })

    print(f"\n  \033[32m✓\033[0m Repo attached: \033[1m{data['name']}\033[0m ({data['id'][:8]}...)")
    print(f"    Project: {project_id[:8]}...")
    print(f"\n    Next: run '\033[36magentforge scan {local_path}\033[0m' to index for AI context.\n")


# ─── SCAN ────────────────────────────────────────────────────────────

def cmd_scan(args):
    """Scan a local repo and index files for RAG."""
    token = get_token()
    if not token:
        print("\n  \033[31m✗\033[0m Not logged in. Run: agentforge login\n")
        sys.exit(1)

    local_path = os.path.abspath(args.path)
    if not os.path.exists(local_path):
        print(f"\n  \033[31m✗\033[0m Path not found: {local_path}\n")
        sys.exit(1)

    print(f"\n  \033[36m📡\033[0m Scanning: {local_path}")

    count = _scan_local(local_path)
    print(f"  \033[32m✓\033[0m Found {count} indexable files")

    # Buscar el repo en los proyectos para hacer el scan via API
    try:
        projects = api_get("/projects/")
        for p in projects:
            for r in p.get("repositories", []):
                if r.get("local_path") == local_path or r.get("name") == os.path.basename(local_path):
                    print(f"    Triggering RAG indexing for repo {r['name']}...")
                    result = api_post(f"/repositories/{r['id']}/scan?incremental=false")
                    print(f"    \033[32m✓\033[0m {result.get('message', 'Scan started')}")
                    print()
                    return
        print(f"    \033[33m⚠\033[0m Repo not linked to any project. Run: agentforge attach {local_path}\n")
    except Exception as e:
        print(f"    \033[31m✗\033[0m Error: {e}\n")


# ─── STATUS ───────────────────────────────────────────────────────────

def cmd_status(args):
    """Show connection status."""
    config = load_config()

    print(LOGO.format(version=VERSION))

    if not config.get("token"):
        print("  \033[31m✗\033[0m Not logged in")
        print("    Run: agentforge login --email you@example.com --password pass\n")
        return

    api_url = config.get("api_url", DEFAULT_API)
    print(f"  \033[32m✓\033[0m Logged in")
    print(f"    API:    {api_url}")
    print(f"    Role:   {config.get('role', 'unknown')}")
    print(f"    Config: {CONFIG_FILE}")

    try:
        health = api_get("/health")
        print(f"    Server: \033[32monline\033[0m (v{health.get('version', '?')})")
    except Exception:
        print(f"    Server: \033[31moffline\033[0m")

    try:
        cli_info = api_get("/cli/info")
        wc = cli_info.get("worker_count", 0)
        print(f"    Workers: {wc} connected")
    except Exception:
        pass

    print()


# ─── PROJECTS ─────────────────────────────────────────────────────────

def cmd_projects(args):
    """List all projects and repos."""
    if not get_token():
        print("\n  \033[31m✗\033[0m Not logged in. Run: agentforge login\n")
        sys.exit(1)

    projects = api_get("/projects/")
    if not projects:
        print("\n  No projects found.\n")
        return

    print()
    for p in projects:
        repos = p.get("repositories", [])
        print(f"  \033[1m{p['name']}\033[0m  \033[90m({p['id'][:8]}...)\033[0m")
        if p.get("description"):
            print(f"    {p['description']}")
        if repos:
            for r in repos:
                icon = {"local": "📂", "ssh": "🔑", "https": "🔗"}.get(r.get("connection_type", ""), "📁")
                rag = "\033[32m● indexed\033[0m" if r.get("rag_indexed") else "\033[33m○ not indexed\033[0m"
                print(f"    {icon} {r['name']} — {r['repo_url'][:50]} {rag}")
        else:
            print(f"    \033[90m(no repos — use: agentforge attach /path/to/repo)\033[0m")
        print()


# ─── EXEC ─────────────────────────────────────────────────────────────

def cmd_exec(args):
    """Run a command in current directory."""
    cwd = os.getcwd()
    print(f"  \033[36m$\033[0m {' '.join(args.command)}")
    result = subprocess.run(args.command, cwd=cwd)
    sys.exit(result.returncode)


# ─── INSTALL MCP ─────────────────────────────────────────────────────

def cmd_install_mcp(args):
    """Instala el MCP server de AgentForge en Claude Code."""
    config = load_config()
    if not config.get("token"):
        print("\n  \033[31m✗\033[0m Not logged in. Run: agentforge login\n")
        sys.exit(1)

    # Path del MCP server
    mcp_server_path = str(CONFIG_DIR / "bin" / "mcp_server.py")

    # Descargar el MCP server
    api_url = config.get("api_url", DEFAULT_API)
    print(f"\n  \033[36m⟳\033[0m Installing AgentForge MCP server...")

    try:
        import urllib.request
        req = urllib.request.Request(f"{api_url}/api/v1/cli/download-mcp")
        with urllib.request.urlopen(req, timeout=15) as resp:
            mcp_content = resp.read()
        Path(mcp_server_path).parent.mkdir(parents=True, exist_ok=True)
        Path(mcp_server_path).write_bytes(mcp_content)
        os.chmod(mcp_server_path, 0o755)
        print(f"    Downloaded MCP server to {mcp_server_path}")
    except Exception as e:
        print(f"    \033[33m⚠\033[0m Download failed ({e}), using local copy")
        # Fallback: copy from same directory
        local_mcp = Path(__file__).parent / "mcp_server.py"
        if local_mcp.exists():
            import shutil
            shutil.copy(local_mcp, mcp_server_path)
            os.chmod(mcp_server_path, 0o755)

    # Configurar en Claude Code
    claude_config_dir = Path.home() / ".claude"
    mcp_config_file = claude_config_dir / "mcp_servers.json"

    # Leer config existente
    mcp_config = {}
    if mcp_config_file.exists():
        try:
            mcp_config = json.loads(mcp_config_file.read_text())
        except Exception:
            pass

    # Agregar/actualizar AgentForge MCP
    mcp_config["agentforge"] = {
        "command": sys.executable or "python3",
        "args": [mcp_server_path],
        "env": {
            "AGENTFORGE_API_URL": api_url,
            "AGENTFORGE_TOKEN": config.get("token", ""),
        },
    }

    claude_config_dir.mkdir(parents=True, exist_ok=True)
    mcp_config_file.write_text(json.dumps(mcp_config, indent=2))
    os.chmod(mcp_config_file, 0o600)

    print(f"    Configured in {mcp_config_file}")
    print(f"\n  \033[32m✓\033[0m AgentForge MCP installed!")
    print(f"\n    Claude Code now has these tools:")
    print(f"      • rag_search    — Search code in your projects")
    print(f"      • list_projects — List your projects")
    print(f"      • project_files — See indexed files")
    print(f"      • get_tasks     — View project tasks")
    print(f"      • get_agents    — View project agents")
    print(f"\n    Restart Claude Code to activate.\n")


def cmd_uninstall_mcp(args):
    """Desinstala el MCP server de Claude Code."""
    mcp_config_file = Path.home() / ".claude" / "mcp_servers.json"

    if mcp_config_file.exists():
        try:
            mcp_config = json.loads(mcp_config_file.read_text())
            if "agentforge" in mcp_config:
                del mcp_config["agentforge"]
                mcp_config_file.write_text(json.dumps(mcp_config, indent=2))
                print("\n  \033[32m✓\033[0m AgentForge MCP removed from Claude Code.\n")
            else:
                print("\n  AgentForge MCP not found in config.\n")
        except Exception as e:
            print(f"\n  \033[31m✗\033[0m Error: {e}\n")
    else:
        print("\n  No MCP config found.\n")

    # Remove MCP server file
    mcp_path = CONFIG_DIR / "bin" / "mcp_server.py"
    if mcp_path.exists():
        mcp_path.unlink()
        print(f"  Removed {mcp_path}")


# ─── UNINSTALL ────────────────────────────────────────────────────────

def cmd_uninstall(args):
    """Remove AgentForge CLI."""
    print(f"\n  \033[33m⚠\033[0m  This will remove the AgentForge CLI from your machine.")
    confirm = input("    Continue? [y/N]: ").strip().lower()
    if confirm != "y":
        print("    Cancelled.\n")
        return

    bin_dir = CONFIG_DIR / "bin"
    if bin_dir.exists():
        shutil.rmtree(bin_dir)
        print(f"  \033[32m✓\033[0m Removed {bin_dir}")

    if CONFIG_FILE.exists():
        CONFIG_FILE.unlink()
        print(f"  \033[32m✓\033[0m Removed {CONFIG_FILE}")

    # Limpiar PATH de shell rc
    for rc in [Path.home() / ".zshrc", Path.home() / ".bashrc"]:
        if rc.exists():
            lines = rc.read_text().splitlines()
            cleaned = [l for l in lines if ".agentforge/bin" not in l and "# AgentForge CLI" not in l]
            if len(cleaned) != len(lines):
                rc.write_text("\n".join(cleaned) + "\n")
                print(f"  \033[32m✓\033[0m Cleaned PATH from {rc}")

    print(f"\n  \033[32m✓\033[0m AgentForge CLI uninstalled.")
    print(f"    Directory ~/.agentforge/ preserved. Remove manually if needed.\n")


# ─── HELP ─────────────────────────────────────────────────────────────

def cmd_help(args=None):
    """Show help with examples."""
    print(LOGO.format(version=VERSION))
    print(HELP_TEXT.format(api=get_api_url()))


# ─── MAIN ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="agentforge",
        description="AgentForge CLI — connect your local machine to the multi-agent system",
        add_help=False,
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--version", action="version", version=f"agentforge {VERSION}")
    sub = parser.add_subparsers(dest="command")

    # login
    login_p = sub.add_parser("login", help="Authenticate with AgentForge")
    login_p.add_argument("--api-url", default=None)
    login_p.add_argument("--email", help="Login with email")
    login_p.add_argument("--password", help="Password")

    # connect
    sub.add_parser("connect", help="Connect as local worker")

    # attach
    attach_p = sub.add_parser("attach", help="Register a local repo to a project")
    attach_p.add_argument("path", help="Path to local git repo")
    attach_p.add_argument("--name", help="Repo name")
    attach_p.add_argument("--project-id", help="Project UUID")

    # scan
    scan_p = sub.add_parser("scan", help="Scan and index a local repo")
    scan_p.add_argument("path", help="Path to local git repo")

    # status
    sub.add_parser("status", help="Show connection status")

    # projects
    sub.add_parser("projects", help="List projects and repos")

    # exec
    exec_p = sub.add_parser("exec", help="Run command")
    exec_p.add_argument("command", nargs="+")

    # mcp
    sub.add_parser("install-mcp", help="Install AgentForge MCP server in Claude Code")
    sub.add_parser("uninstall-mcp", help="Remove AgentForge MCP from Claude Code")

    # uninstall
    sub.add_parser("uninstall", help="Remove CLI from your machine")

    # help
    sub.add_parser("help", help="Show detailed help")

    args = parser.parse_args()

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)

    commands = {
        "login": cmd_login,
        "connect": cmd_connect,
        "attach": cmd_attach,
        "scan": cmd_scan,
        "status": cmd_status,
        "projects": cmd_projects,
        "exec": cmd_exec,
        "install-mcp": cmd_install_mcp,
        "uninstall-mcp": cmd_uninstall_mcp,
        "uninstall": cmd_uninstall,
        "help": cmd_help,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        cmd_help()


if __name__ == "__main__":
    main()
