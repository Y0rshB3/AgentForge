import tempfile

import pytest

from agentforge.agents.base import AgentResult, BaseAgent
from agentforge.plugins.registry import PluginRegistry


class MockAgent(BaseAgent):
    @property
    def agent_type(self) -> str:
        return "mock"

    async def execute(self, subtask, context, workspace_path) -> AgentResult:
        return AgentResult(success=True, summary="mocked")


@pytest.fixture
def registry():
    return PluginRegistry()


def test_register_agent_class(registry):
    registry.register_agent("mock", agent_class=MockAgent)
    assert registry.has_agent("mock")

    agent = registry.get_agent("mock")
    assert agent is not None
    assert agent.agent_type == "mock"


def test_register_invalid_class(registry):
    with pytest.raises(TypeError):
        registry.register_agent("bad", agent_class=str)


def test_unregister(registry):
    registry.register_agent("mock", agent_class=MockAgent)
    assert registry.has_agent("mock")

    registry.unregister_agent("mock")
    assert not registry.has_agent("mock")


def test_get_nonexistent(registry):
    assert registry.get_agent("nonexistent") is None


def test_list_agents(registry):
    registry.register_agent("agent1", agent_class=MockAgent, description="First agent")
    registry.register_agent("agent2", agent_class=MockAgent, description="Second agent")

    agents = registry.list_agents()
    assert len(agents) == 2
    names = [a["name"] for a in agents]
    assert "agent1" in names
    assert "agent2" in names


def test_load_from_yaml_empty(registry):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
        f.write("agents: []\n")
        f.flush()
        count = registry.load_from_yaml(f.name)
    assert count == 0


def test_load_from_yaml_nonexistent(registry):
    count = registry.load_from_yaml("/nonexistent/path.yml")
    assert count == 0


def test_has_agent(registry):
    assert not registry.has_agent("x")
    registry.register_agent("x", agent_class=MockAgent)
    assert registry.has_agent("x")
