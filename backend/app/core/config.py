from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "ShopAgent"
    database_url: str = "sqlite:///./shopagent.db"

    jwt_secret: str = "dev-only-change-me"
    jwt_expire_minutes: int = 60 * 24

    # "fake" runs a deterministic local model (tests, demo without a key); "openai" calls the API.
    llm_provider: str = "fake"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    agent_max_steps: int = 5
    # Similarity floor for RAG: below it the assistant says it has no information. Tune per embedder.
    rag_min_score: float = 0.3
    chat_rate_limit_per_minute: int = 20

    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
