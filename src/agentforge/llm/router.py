import logging

import litellm

from agentforge.config import settings
from agentforge.llm.models import ModelConfig

logger = logging.getLogger(__name__)

# Configuraciones sugeridas por agente (pueden override via API/dashboard)
DEFAULT_AGENT_CONFIGS = {
    "leader": ModelConfig(
        model_id="anthropic/claude-sonnet-4-20250514",
        temperature=0.3,
        max_tokens=4096,
    ),
    "backend": ModelConfig(
        model_id="anthropic/claude-sonnet-4-20250514",
        temperature=0.2,
        max_tokens=8192,
    ),
    "frontend": ModelConfig(
        model_id="anthropic/claude-sonnet-4-20250514",
        temperature=0.3,
        max_tokens=8192,
    ),
    "qa": ModelConfig(
        model_id="anthropic/claude-sonnet-4-20250514",
        temperature=0.1,
        max_tokens=4096,
    ),
    "auditor": ModelConfig(
        model_id="anthropic/claude-sonnet-4-20250514",
        temperature=0.1,
        max_tokens=4096,
    ),
}


class LLMRouter:
    """Wrapper sobre LiteLLM con selección de modelo por agente y fallback automático."""

    def __init__(self):
        litellm.anthropic_key = settings.anthropic_api_key
        if settings.openai_api_key:
            litellm.openai_key = settings.openai_api_key
        litellm.drop_params = True

        self._default_config = ModelConfig(
            model_id=settings.default_model,
            fallback_model=settings.fallback_model,
        )
        self._agent_configs: dict[str, ModelConfig] = dict(DEFAULT_AGENT_CONFIGS)

    def set_agent_model(self, agent_type: str, config: ModelConfig) -> None:
        self._agent_configs[agent_type] = config
        logger.info("Updated model for agent %s: %s", agent_type, config.model_id)

    def get_model_for_agent(self, agent_type: str) -> ModelConfig:
        return self._agent_configs.get(agent_type, self._default_config)

    def get_all_agent_configs(self) -> dict[str, ModelConfig]:
        return dict(self._agent_configs)

    async def completion(
        self,
        messages: list[dict],
        model_config: ModelConfig | None = None,
        **kwargs,
    ) -> litellm.ModelResponse:
        config = model_config or self._default_config
        try:
            response = await litellm.acompletion(
                model=config.model_id,
                messages=messages,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout,
                **kwargs,
            )
            return response
        except Exception:
            if config.fallback_model:
                logger.warning("Primary model %s failed, using fallback %s", config.model_id, config.fallback_model)
                response = await litellm.acompletion(
                    model=config.fallback_model,
                    messages=messages,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                    **kwargs,
                )
                return response
            raise

    async def completion_text(
        self,
        messages: list[dict],
        model_config: ModelConfig | None = None,
        **kwargs,
    ) -> str:
        response = await self.completion(messages, model_config, **kwargs)
        return response.choices[0].message.content or ""


llm_router = LLMRouter()
