from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "agentforge", "version": "0.1.0"}


@router.get("/health/checks")
async def run_health_checks():
    """Ejecuta todos los checklists de validación y retorna resultados."""
    from agentforge.checks.validators import run_all_checks

    results = await run_all_checks()
    passed = sum(1 for r in results if r["passed"])
    failed = sum(1 for r in results if not r["passed"] and r["severity"] == "error")

    return {
        "status": "healthy" if failed == 0 else "unhealthy",
        "passed": passed,
        "failed": failed,
        "total": len(results),
        "checks": results,
    }
