import enum

from pydantic import BaseModel


class LLMProvider(str, enum.Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GOOGLE = "google"
    OLLAMA = "ollama"


class ModelConfig(BaseModel):
    model_id: str
    temperature: float = 0.3
    max_tokens: int = 4096
    timeout: int = 120
    fallback_model: str | None = None
