"""Checklists automatizados para validación de configuración, seguridad y deploy.

Uso:
    from agentforge.checks.validators import run_all_checks

    results = await run_all_checks()
    for r in results:
        print(f"{'✅' if r['passed'] else '❌'} [{r['category']}] {r['check']}: {r['message']}")
"""

import logging
import os
from pathlib import Path

from agentforge.config import settings

logger = logging.getLogger(__name__)


class CheckResult:
    def __init__(self, category: str, check: str, passed: bool, message: str, severity: str = "error"):
        self.category = category
        self.check = check
        self.passed = passed
        self.message = message
        self.severity = severity  # error, warning, info

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "check": self.check,
            "passed": self.passed,
            "message": self.message,
            "severity": self.severity,
        }


async def check_environment() -> list[CheckResult]:
    """Valida variables de entorno y configuración."""
    results = []

    # API keys
    results.append(CheckResult(
        "config", "ANTHROPIC_API_KEY",
        bool(settings.anthropic_api_key and settings.anthropic_api_key != "sk-ant-..."),
        "Anthropic API key configured" if settings.anthropic_api_key else "ANTHROPIC_API_KEY not set",
    ))

    results.append(CheckResult(
        "config", "TELEGRAM_BOT_TOKEN",
        bool(settings.telegram_bot_token),
        "Telegram bot token configured" if settings.telegram_bot_token
        else "TELEGRAM_BOT_TOKEN not set (bot disabled)",
        severity="warning",
    ))

    results.append(CheckResult(
        "config", "ENCRYPTION_KEY",
        bool(settings.encryption_key),
        "Encryption key configured" if settings.encryption_key
        else "ENCRYPTION_KEY not set (credential storage disabled)",
    ))

    # Embedding provider
    if settings.embedding_provider == "openai" and not settings.openai_api_key:
        results.append(CheckResult(
            "config", "EMBEDDING_PROVIDER",
            False, "EMBEDDING_PROVIDER=openai but OPENAI_API_KEY not set",
        ))
    else:
        results.append(CheckResult(
            "config", "EMBEDDING_PROVIDER",
            True, f"Embedding provider: {settings.embedding_provider}",
            severity="info",
        ))

    return results


async def check_connections() -> list[CheckResult]:
    """Valida conexión a servicios externos (DB, Redis, ChromaDB)."""
    results = []

    # PostgreSQL
    try:
        from sqlalchemy import text

        from agentforge.db.engine import engine

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        results.append(CheckResult("connection", "PostgreSQL", True, "Connected"))
    except Exception as e:
        results.append(CheckResult("connection", "PostgreSQL", False, f"Connection failed: {e}"))

    # Redis
    try:
        import redis.asyncio as aioredis

        r = aioredis.from_url(settings.redis_url, decode_responses=True)
        await r.ping()
        await r.aclose()
        results.append(CheckResult("connection", "Redis", True, "Connected"))
    except Exception as e:
        results.append(CheckResult("connection", "Redis", False, f"Connection failed: {e}"))

    # pgvector
    try:
        from sqlalchemy import text

        from agentforge.db.engine import async_session

        async with async_session() as db:
            result = await db.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
            row = result.scalar_one_or_none()
            if row:
                results.append(CheckResult("connection", "pgvector", True, f"Extension loaded (v{row})"))
            else:
                results.append(CheckResult("connection", "pgvector", False, "Extension not installed"))
    except Exception as e:
        results.append(CheckResult("connection", "pgvector", False, f"Check failed: {e}"))

    return results


async def check_security() -> list[CheckResult]:
    """Valida configuración de seguridad."""
    results = []

    # Encryption key strength
    if settings.encryption_key:
        key_len = len(settings.encryption_key)
        results.append(CheckResult(
            "security", "ENCRYPTION_KEY_LENGTH",
            key_len >= 32,
            f"Key length: {key_len} chars" + (" (weak, use >= 32)" if key_len < 32 else " (OK)"),
            severity="warning" if key_len < 32 else "info",
        ))

    # Debug mode
    results.append(CheckResult(
        "security", "DEBUG_MODE",
        not settings.debug,
        "Debug mode OFF" if not settings.debug else "DEBUG=true in production is insecure!",
        severity="warning" if settings.debug else "info",
    ))

    # Default password check
    if "changeme" in settings.database_url:
        results.append(CheckResult(
            "security", "DB_PASSWORD",
            False, "Database URL contains default password 'changeme'",
        ))
    else:
        results.append(CheckResult(
            "security", "DB_PASSWORD",
            True, "Database password customized",
            severity="info",
        ))

    # .env file permissions
    env_path = Path(".env")
    if env_path.exists():
        mode = oct(env_path.stat().st_mode)[-3:]
        is_secure = mode in ("600", "400", "640")
        results.append(CheckResult(
            "security", "ENV_FILE_PERMS",
            is_secure,
            f".env permissions: {mode}" + ("" if is_secure else " (should be 600)"),
            severity="warning" if not is_secure else "info",
        ))

    return results


async def check_workspace() -> list[CheckResult]:
    """Valida que el workspace existe y tiene permisos."""
    results = []

    ws = Path(settings.workspace_dir)
    results.append(CheckResult(
        "workspace", "DIRECTORY_EXISTS",
        ws.exists(),
        f"Workspace: {ws}" + (" (exists)" if ws.exists() else " (does not exist)"),
    ))

    if ws.exists():
        writable = os.access(ws, os.W_OK)
        results.append(CheckResult(
            "workspace", "WRITABLE",
            writable,
            "Workspace is writable" if writable else "Workspace is not writable!",
        ))

    return results


async def run_all_checks() -> list[dict]:
    """Ejecuta todos los checklists y retorna resultados consolidados."""
    all_results = []

    for check_fn in (check_environment, check_connections, check_security, check_workspace):
        try:
            results = await check_fn()
            all_results.extend(r.to_dict() for r in results)
        except Exception as e:
            all_results.append({
                "category": "system",
                "check": check_fn.__name__,
                "passed": False,
                "message": f"Check failed: {e}",
                "severity": "error",
            })

    passed = sum(1 for r in all_results if r["passed"])
    failed = sum(1 for r in all_results if not r["passed"] and r["severity"] == "error")
    warnings = sum(1 for r in all_results if not r["passed"] and r["severity"] == "warning")

    logger.info("Health checks: %d passed, %d failed, %d warnings", passed, failed, warnings)

    return all_results
