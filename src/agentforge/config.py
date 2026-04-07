from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://agentforge:changeme@localhost:5432/agentforge"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # ChromaDB
    chroma_host: str = "localhost"
    chroma_port: int = 8000

    # LLM - Globales del sistema
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    default_model: str = "anthropic/claude-sonnet-4-20250514"
    fallback_model: str = "anthropic/claude-3-5-haiku-20241022"

    # Telegram - Global del sistema
    telegram_bot_token: str = ""

    # Embeddings: "local" (sentence-transformers, gratis) o "openai" (text-embedding-3-small)
    embedding_provider: str = "local"
    embedding_model: str = "all-MiniLM-L6-v2"

    # OAuth
    github_client_id: str = ""
    github_client_secret: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""

    # Cifrado
    encryption_key: str = ""
    jwt_secret_key: str = ""  # Separate from encryption_key; falls back to encryption_key if empty

    # App
    app_domain: str = "localhost"
    api_host: str = "0.0.0.0"
    api_port: int = 9000
    dashboard_port: int = 3001
    debug: bool = False
    workspace_dir: str = "./workspaces"

    @property
    def api_base_url(self) -> str:
        if self.app_domain in ("localhost", "127.0.0.1"):
            return f"http://{self.app_domain}:{self.api_port}"
        return f"https://{self.app_domain}"

    @property
    def dashboard_url(self) -> str:
        if self.app_domain in ("localhost", "127.0.0.1"):
            return f"http://{self.app_domain}:{self.dashboard_port}"
        return f"https://{self.app_domain}"


settings = Settings()
