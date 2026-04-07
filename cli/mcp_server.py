#!/usr/bin/env python3
"""AgentForge MCP Server — conecta Claude Code con los proyectos del usuario.

Se instala via: agentforge install-mcp
Se configura automáticamente en Claude Code con las credenciales del worker.

Tools disponibles:
- rag_search: Busca en el índice RAG de un proyecto
- list_projects: Lista proyectos del usuario
- project_files: Lista archivos indexados de un proyecto
- get_tasks: Lista tareas de un proyecto
- get_agents: Lista agentes configurados de un proyecto
"""

import json
import sys
import urllib.request
from pathlib import Path

# Load config from agentforge CLI
CONFIG_FILE = Path.home() / ".agentforge" / "config.json"


def _load_config():
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {}


def _api_request(path, method="GET", data=None):
    """Makes authenticated request to AgentForge API."""
    config = _load_config()
    api_url = config.get("api_url", "http://localhost:9000")
    token = config.get("token", "")

    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(
        f"{api_url}/api/v1{path}",
        data=body,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except Exception as e:
        return {"error": str(e)}


# ─── MCP Protocol ────────────────────────────────────────────────────

def handle_initialize(params):
    return {
        "protocolVersion": "2024-11-05",
        "capabilities": {"tools": {}},
        "serverInfo": {
            "name": "agentforge",
            "version": "0.1.0",
        },
    }


def handle_tools_list():
    return {
        "tools": [
            {
                "name": "rag_search",
                "description": "Search the RAG index of a project for relevant code. Returns file paths and code snippets matching the query semantically.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "What to search for (e.g. 'authentication login JWT')"},
                        "project_id": {"type": "string", "description": "Project UUID. Use list_projects to find it."},
                        "n_results": {"type": "number", "description": "Number of results (default 8)", "default": 8},
                    },
                    "required": ["query", "project_id"],
                },
            },
            {
                "name": "list_projects",
                "description": "List all projects with their repos and status. Returns project IDs needed for other tools.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "project_files",
                "description": "List all indexed files in a project's RAG index. Useful to see what code is available for search.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "string", "description": "Project UUID"},
                    },
                    "required": ["project_id"],
                },
            },
            {
                "name": "get_tasks",
                "description": "List tasks for a project, filtered by status.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "string", "description": "Project UUID"},
                        "status": {"type": "string", "description": "Filter: pending, in_progress, completed, failed", "default": ""},
                    },
                    "required": ["project_id"],
                },
            },
            {
                "name": "get_agents",
                "description": "List agents configured for a project and their roles.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "string", "description": "Project UUID"},
                    },
                    "required": ["project_id"],
                },
            },
            {
                "name": "search_code",
                "description": "Exact text/regex search across project files (like grep). Much more precise than RAG for finding specific functions, variables, imports, or strings. Use this BEFORE rag_search when looking for specific code.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Text or pattern to search for (e.g. 'getProfile', 'import auth', 'router.post')"},
                        "project_id": {"type": "string", "description": "Project UUID"},
                        "file_pattern": {"type": "string", "description": "File glob pattern (e.g. '*.js', '*.py')", "default": ""},
                    },
                    "required": ["query", "project_id"],
                },
            },
            {
                "name": "find_file",
                "description": "Find files by name pattern in the project. Returns matching file paths.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string", "description": "File name pattern (e.g. 'auth', 'controller', '*.routes.js')"},
                        "project_id": {"type": "string", "description": "Project UUID"},
                    },
                    "required": ["pattern", "project_id"],
                },
            },
            {
                "name": "read_file",
                "description": "Read the content of a specific file from the project repo.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Path relative to repo root (e.g. 'src/auth/login.js')"},
                        "project_id": {"type": "string", "description": "Project UUID"},
                    },
                    "required": ["file_path", "project_id"],
                },
            },
            {
                "name": "repo_structure",
                "description": "Get the structural map of the project: folder tree, services, controllers, routes, components. Gives a high-level overview without reading every file.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "string", "description": "Project UUID"},
                    },
                    "required": ["project_id"],
                },
            },
        ],
    }


def handle_tool_call(name, arguments):
    if name == "rag_search":
        query = arguments.get("query", "")
        project_id = arguments.get("project_id", "")
        n = arguments.get("n_results", 8)
        encoded_q = urllib.parse.quote(query[:200])
        result = _api_request(f"/search/rag?q={encoded_q}&project_id={project_id}&n_results={n}")

        if result.get("file_count", 0) == 0:
            return [{"type": "text", "text": "No results found. The project may not be indexed yet. Run 'agentforge scan' first."}]

        lines = [f"Found {result['file_count']} relevant files:\n"]
        for chunk in result.get("chunks", []):
            lines.append(f"--- {chunk['file_path']} (score: {chunk['score']}) ---")
            lines.append(chunk["content"][:300])
            lines.append("")

        return [{"type": "text", "text": "\n".join(lines)}]

    elif name == "list_projects":
        projects = _api_request("/projects/")
        if isinstance(projects, list):
            lines = []
            for p in projects:
                repos = p.get("repositories", [])
                repo_info = ", ".join(r["name"] for r in repos) if repos else "no repos"
                indexed = sum(1 for r in repos if r.get("rag_indexed"))
                lines.append(f"- {p['name']} (id: {p['id']})")
                lines.append(f"  Repos: {repo_info} | Indexed: {indexed}/{len(repos)}")
            return [{"type": "text", "text": "\n".join(lines) if lines else "No projects found."}]
        return [{"type": "text", "text": json.dumps(projects)}]

    elif name == "project_files":
        project_id = arguments.get("project_id", "")
        result = _api_request(f"/search/rag?q=*&project_id={project_id}&n_results=50")
        files = result.get("files", [])
        if files:
            return [{"type": "text", "text": f"Indexed files ({len(files)}):\n" + "\n".join(f"  {f}" for f in files)}]
        return [{"type": "text", "text": "No files indexed. Run 'agentforge scan' on the repo first."}]

    elif name == "get_tasks":
        project_id = arguments.get("project_id", "")
        status = arguments.get("status", "")
        params = f"project_id={project_id}"
        if status:
            params += f"&status={status}"
        tasks = _api_request(f"/tasks/?{params}")
        if isinstance(tasks, list):
            lines = []
            for t in tasks:
                lines.append(f"- [{t['status']}] {t['title']} (id: {t['id'][:8]}, priority: {t['priority']})")
                if t.get("description"):
                    lines.append(f"  {t['description'][:100]}")
            return [{"type": "text", "text": "\n".join(lines) if lines else "No tasks found."}]
        return [{"type": "text", "text": json.dumps(tasks)}]

    elif name == "get_agents":
        project_id = arguments.get("project_id", "")
        agents = _api_request(f"/projects/{project_id}/agents/")
        if isinstance(agents, list):
            lines = []
            for a in agents:
                status = "active" if a.get("is_active") else "disabled"
                model = a.get("model_id") or a.get("default_model_id") or "default"
                lines.append(f"- {a['agent_type']} ({a['role']}) [{status}] model: {model}")
            return [{"type": "text", "text": "\n".join(lines) if lines else "No agents configured."}]
        return [{"type": "text", "text": json.dumps(agents)}]

    elif name == "search_code":
        query = arguments.get("query", "")
        project_id = arguments.get("project_id", "")
        file_pattern = arguments.get("file_pattern", "")
        repo_path = _get_repo_path(project_id)
        if not repo_path:
            return [{"type": "text", "text": "No local repo found. Use 'agentforge attach' first."}]

        import subprocess
        cmd = ["grep", "-rn", "--include", file_pattern or "*", "-l" if len(query) < 3 else "", query, repo_path]
        cmd = [c for c in cmd if c]  # remove empty
        try:
            # Use grep for exact search
            result = subprocess.run(
                ["grep", "-rn", query, repo_path]
                + (["--include", file_pattern] if file_pattern else []),
                capture_output=True, text=True, timeout=10,
                cwd=repo_path,
            )
            lines = result.stdout.strip().split("\n")[:30]  # Max 30 results
            if lines and lines[0]:
                # Clean paths to be relative
                cleaned = []
                for line in lines:
                    cleaned.append(line.replace(repo_path + "/", ""))
                return [{"type": "text", "text": f"Found {len(cleaned)} matches:\n" + "\n".join(cleaned)}]
            return [{"type": "text", "text": f"No matches for '{query}'"}]
        except Exception as e:
            return [{"type": "text", "text": f"Search error: {e}"}]

    elif name == "find_file":
        pattern = arguments.get("pattern", "")
        project_id = arguments.get("project_id", "")
        repo_path = _get_repo_path(project_id)
        if not repo_path:
            return [{"type": "text", "text": "No local repo found."}]

        import subprocess
        try:
            result = subprocess.run(
                ["find", repo_path, "-type", "f", "-name", f"*{pattern}*",
                 "-not", "-path", "*/.git/*", "-not", "-path", "*/node_modules/*"],
                capture_output=True, text=True, timeout=10,
            )
            files = [f.replace(repo_path + "/", "") for f in result.stdout.strip().split("\n") if f][:30]
            if files:
                return [{"type": "text", "text": f"Found {len(files)} files:\n" + "\n".join(f"  {f}" for f in files)}]
            return [{"type": "text", "text": f"No files matching '{pattern}'"}]
        except Exception as e:
            return [{"type": "text", "text": f"Find error: {e}"}]

    elif name == "read_file":
        file_path = arguments.get("file_path", "")
        project_id = arguments.get("project_id", "")
        repo_path = _get_repo_path(project_id)
        if not repo_path:
            return [{"type": "text", "text": "No local repo found."}]

        import os
        full_path = os.path.join(repo_path, file_path)
        # Security: ensure path is within repo
        if not os.path.realpath(full_path).startswith(os.path.realpath(repo_path)):
            return [{"type": "text", "text": "Path traversal denied."}]
        if not os.path.exists(full_path):
            return [{"type": "text", "text": f"File not found: {file_path}"}]
        try:
            with open(full_path, errors="replace") as f:
                content = f.read(50000)  # Max 50KB
            return [{"type": "text", "text": f"--- {file_path} ---\n{content}"}]
        except Exception as e:
            return [{"type": "text", "text": f"Read error: {e}"}]

    elif name == "repo_structure":
        project_id = arguments.get("project_id", "")
        repo_path = _get_repo_path(project_id)
        if not repo_path:
            return [{"type": "text", "text": "No local repo found."}]

        import os
        skip = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}
        tree = []
        services, controllers, routes, components = [], [], [], []

        for root, dirs, files in os.walk(repo_path):
            dirs[:] = [d for d in dirs if d not in skip]
            depth = root.replace(repo_path, "").count(os.sep)
            if depth > 4:
                continue
            indent = "  " * depth
            folder = os.path.basename(root)
            tree.append(f"{indent}{folder}/")
            for f in sorted(files)[:15]:  # Max 15 files per dir
                tree.append(f"{indent}  {f}")
                fl = f.lower()
                if "service" in fl:
                    services.append(os.path.join(root, f).replace(repo_path + "/", ""))
                if "controller" in fl:
                    controllers.append(os.path.join(root, f).replace(repo_path + "/", ""))
                if "route" in fl:
                    routes.append(os.path.join(root, f).replace(repo_path + "/", ""))
                if fl.endswith((".vue", ".jsx", ".tsx", ".svelte")) and "page" in fl.lower():
                    components.append(os.path.join(root, f).replace(repo_path + "/", ""))

        summary = ["## Repo Structure\n"]
        summary.append("\n".join(tree[:100]))  # Max 100 lines
        if services:
            summary.append(f"\n## Services ({len(services)})\n" + "\n".join(f"  {s}" for s in services))
        if controllers:
            summary.append(f"\n## Controllers ({len(controllers)})\n" + "\n".join(f"  {c}" for c in controllers))
        if routes:
            summary.append(f"\n## Routes ({len(routes)})\n" + "\n".join(f"  {r}" for r in routes))
        if components:
            summary.append(f"\n## Page Components ({len(components)})\n" + "\n".join(f"  {c}" for c in components))

        return [{"type": "text", "text": "\n".join(summary)}]

    return [{"type": "text", "text": f"Unknown tool: {name}"}]


def _get_repo_path(project_id):
    """Get local repo path for a project."""
    try:
        projects = _api_request("/projects/")
        if not isinstance(projects, list):
            return None
        for p in projects:
            if p["id"] == project_id:
                for r in p.get("repositories", []):
                    lp = r.get("local_path")
                    if lp:
                        import os
                        if os.path.exists(lp):
                            return lp
        # Try fetching repos directly
        for p in projects:
            if p["id"] == project_id:
                repos = _api_request(f"/repositories/by-project/{project_id}")
                if isinstance(repos, list):
                    for r in repos:
                        lp = r.get("local_path")
                        if lp:
                            import os
                            if os.path.exists(lp):
                                return lp
    except Exception:
        pass
    return None


# ─── MCP stdio transport ─────────────────────────────────────────────

def main():
    """Run MCP server over stdio (JSON-RPC)."""
    import urllib.parse

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue

        method = request.get("method", "")
        params = request.get("params", {})
        req_id = request.get("id")

        result = None

        if method == "initialize":
            result = handle_initialize(params)
        elif method == "tools/list":
            result = handle_tools_list()
        elif method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments", {})
            content = handle_tool_call(name, arguments)
            result = {"content": content}
        elif method == "notifications/initialized":
            continue  # No response needed
        elif method == "ping":
            result = {}
        else:
            result = {"error": f"Unknown method: {method}"}

        if req_id is not None:
            response = {"jsonrpc": "2.0", "id": req_id, "result": result}
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
