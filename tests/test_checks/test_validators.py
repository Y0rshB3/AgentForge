import pytest

from agentforge.checks.validators import CheckResult, check_environment, check_security


def test_check_result_to_dict():
    r = CheckResult("config", "MY_CHECK", True, "All good", severity="info")
    d = r.to_dict()
    assert d["category"] == "config"
    assert d["check"] == "MY_CHECK"
    assert d["passed"] is True
    assert d["severity"] == "info"


def test_check_result_failure():
    r = CheckResult("security", "BAD_THING", False, "Something wrong")
    d = r.to_dict()
    assert d["passed"] is False
    assert d["severity"] == "error"


@pytest.mark.asyncio
async def test_check_environment_runs():
    results = await check_environment()
    assert len(results) > 0
    # Debe tener checks para API key, telegram, encryption
    check_names = [r.check for r in results]
    assert "ANTHROPIC_API_KEY" in check_names
    assert "TELEGRAM_BOT_TOKEN" in check_names
    assert "ENCRYPTION_KEY" in check_names


@pytest.mark.asyncio
async def test_check_security_runs():
    results = await check_security()
    assert len(results) > 0
    check_names = [r.check for r in results]
    assert "DEBUG_MODE" in check_names
