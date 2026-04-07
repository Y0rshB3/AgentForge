"""Endpoint para descargar el CLI y ver estado de workers."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, PlainTextResponse

from agentforge.api.v1.worker_ws import get_connected_workers
from agentforge.config import settings

router = APIRouter(prefix="/cli", tags=["cli"])

# Resolve CLI path: try multiple locations
_candidates = [
    Path(__file__).resolve().parent.parent.parent.parent.parent / "cli" / "agentforge_cli.py",
    Path.cwd() / "cli" / "agentforge_cli.py",
    Path("/Volumes/ExternalDisk/Projects/personal/AgentForge/cli/agentforge_cli.py"),
]
CLI_PATH = next((p for p in _candidates if p.exists()), _candidates[1])

INSTALL_SCRIPT = """#!/bin/bash
# AgentForge CLI Installer
set -e

INSTALL_DIR="$HOME/.agentforge/bin"
# Detect API URL: use the URL this script was downloaded from
SCRIPT_URL="${{BASH_SOURCE[0]:-}}"
API_BASE="{api_url}"
CLI_URL="$API_BASE/api/v1/cli/download"

echo ""
echo "  ╔══════════════════════════════════╗"
echo "  ║       AgentForge CLI Setup       ║"
echo "  ╚══════════════════════════════════╝"
echo ""

mkdir -p "$INSTALL_DIR"

echo "  Downloading CLI..."
curl -sL "$CLI_URL" -o "$INSTALL_DIR/agentforge"
curl -sL "$API_BASE/api/v1/cli/download-runners" -o "$INSTALL_DIR/code_runners.py"
chmod +x "$INSTALL_DIR/agentforge"

# Add to PATH
SHELL_RC=""
if [ -f "$HOME/.zshrc" ]; then
    SHELL_RC="$HOME/.zshrc"
elif [ -f "$HOME/.bashrc" ]; then
    SHELL_RC="$HOME/.bashrc"
fi

if [ -n "$SHELL_RC" ]; then
    if ! grep -q ".agentforge/bin" "$SHELL_RC" 2>/dev/null; then
        echo '' >> "$SHELL_RC"
        echo '# AgentForge CLI' >> "$SHELL_RC"
        echo 'export PATH="$HOME/.agentforge/bin:$PATH"' >> "$SHELL_RC"
        echo "  Added to PATH in $SHELL_RC"
    fi
fi

echo ""
echo "  ✓ AgentForge CLI installed!"
echo ""
echo "  Quick start:"
echo "    agentforge login --email you@example.com --password yourpass"
echo "    agentforge connect"
echo ""
echo "  Run 'agentforge help' for all commands."
echo "  Restart your terminal or run: source $SHELL_RC"
echo ""
"""

UNINSTALL_SCRIPT = """#!/bin/bash
# AgentForge CLI Uninstaller
set -e

echo ""
echo "  Uninstalling AgentForge CLI..."

rm -rf "$HOME/.agentforge/bin"
rm -rf "$HOME/.agentforge/config.json"

# Remove from PATH in shell rc
for RC in "$HOME/.zshrc" "$HOME/.bashrc"; do
    if [ -f "$RC" ]; then
        sed -i.bak '/.agentforge\\/bin/d' "$RC" 2>/dev/null || true
        sed -i.bak '/# AgentForge CLI/d' "$RC" 2>/dev/null || true
        rm -f "${RC}.bak"
    fi
done

echo "  ✓ AgentForge CLI uninstalled."
echo "  Note: config directory ~/.agentforge/ preserved. Remove manually if needed."
echo ""
"""


@router.get("/runners")
async def list_runners():
    """Lista runners de código disponibles (detectados en workers conectados)."""
    return {
        "supported": ["claude", "opencode", "codex", "custom"],
        "configured": "claude",
        "description": {
            "claude": "Claude Code — Anthropic's coding CLI (default)",
            "opencode": "OpenCode — Open-source coding assistant",
            "codex": "Codex — OpenAI's coding CLI",
            "custom": "Custom — Any CLI command",
        },
    }


@router.get("/download")
async def download_cli():
    """Descarga el CLI como archivo Python ejecutable."""
    if CLI_PATH.exists():
        return FileResponse(
            CLI_PATH,
            media_type="text/x-python",
            filename="agentforge",
            headers={"Content-Disposition": "attachment; filename=agentforge"},
        )
    return PlainTextResponse("CLI file not found", status_code=404)


@router.get("/download-mcp")
async def download_mcp():
    """Descarga el MCP server."""
    mcp_path = CLI_PATH.parent / "mcp_server.py"
    if mcp_path.exists():
        return FileResponse(mcp_path, media_type="text/x-python", filename="mcp_server.py")
    return PlainTextResponse("MCP server not found", status_code=404)


@router.get("/download-runners")
async def download_runners():
    """Descarga el módulo de code runners."""
    runners_path = CLI_PATH.parent / "code_runners.py"
    if runners_path.exists():
        return FileResponse(
            runners_path,
            media_type="text/x-python",
            filename="code_runners.py",
        )
    return PlainTextResponse("Code runners not found", status_code=404)


@router.get("/install-script")
async def install_script():
    """Script de instalación one-liner."""
    api_url = settings.api_base_url
    return PlainTextResponse(
        INSTALL_SCRIPT.format(api_url=api_url),
        media_type="text/plain",
    )


@router.get("/uninstall-script")
async def uninstall_script():
    """Script de desinstalación."""
    return PlainTextResponse(UNINSTALL_SCRIPT, media_type="text/plain")


@router.get("/info")
async def cli_info():
    """Info del CLI: versión, workers conectados, comandos."""
    api_url = settings.api_base_url
    return {
        "version": "0.1.0",
        "connected_workers": get_connected_workers(),
        "worker_count": len(get_connected_workers()),
        "install_command": f"curl -sL {api_url}/api/v1/cli/install-script | bash",
        "uninstall_command": f"curl -sL {api_url}/api/v1/cli/uninstall-script | bash",
        "api_url": api_url,
        "commands": [
            {"name": "login", "description": "Authenticate (OAuth or email/password)"},
            {"name": "connect", "description": "Connect as local worker"},
            {"name": "attach", "description": "Register a local repo to a project"},
            {"name": "status", "description": "Show connection status"},
            {"name": "projects", "description": "List projects and repos"},
            {"name": "scan", "description": "Scan a local repo for RAG indexing"},
            {"name": "exec", "description": "Run a command in a repo directory"},
            {"name": "help", "description": "Show help and examples"},
            {"name": "uninstall", "description": "Remove CLI from your machine"},
        ],
    }
