
from agentforge.llm.models import ModelConfig


def test_model_config_defaults():
    config = ModelConfig(model_id="anthropic/claude-sonnet-4-20250514")
    assert config.temperature == 0.3
    assert config.max_tokens == 4096
    assert config.timeout == 120
    assert config.fallback_model is None


def test_model_config_custom():
    config = ModelConfig(
        model_id="openai/gpt-4o",
        temperature=0.7,
        max_tokens=8192,
        fallback_model="openai/gpt-4o-mini",
    )
    assert config.model_id == "openai/gpt-4o"
    assert config.temperature == 0.7
    assert config.fallback_model == "openai/gpt-4o-mini"


def test_llm_router_get_model_for_agent():
    from agentforge.llm.router import LLMRouter

    router = LLMRouter()
    # Sin config específica, retorna default
    config = router.get_model_for_agent("backend")
    assert "anthropic" in config.model_id or "claude" in config.model_id

    # Con config específica
    custom = ModelConfig(model_id="openai/gpt-4o")
    router.set_agent_model("backend", custom)
    config = router.get_model_for_agent("backend")
    assert config.model_id == "openai/gpt-4o"

    # Otro agente sigue con default
    config = router.get_model_for_agent("frontend")
    assert config.model_id != "openai/gpt-4o"
