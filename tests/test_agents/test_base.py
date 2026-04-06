from agentforge.agents.base import AgentResult


def test_agent_result_success():
    result = AgentResult(
        success=True,
        files_created=["src/main.py"],
        files_modified=["src/utils.py"],
        summary="Created main module",
        tokens_used=150,
    )
    assert result.success
    assert len(result.files_created) == 1
    assert result.error is None


def test_agent_result_failure():
    result = AgentResult(success=False, error="LLM timeout")
    assert not result.success
    assert result.error == "LLM timeout"
    assert result.files_created == []
    assert result.tokens_used == 0


def test_agent_result_defaults():
    result = AgentResult(success=True)
    assert result.files_created == []
    assert result.files_modified == []
    assert result.summary == ""
    assert result.tokens_used == 0
