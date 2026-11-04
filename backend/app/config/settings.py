from functools import lru_cache
from pathlib import Path

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Multi-Turn AI Chatbot"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "llama3_chatbot"

    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"

    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"
    ollama_embed_model: str = "nomic-embed-text"

    chroma_persist_dir: str = "data/vector_db"
    rag_top_k: int = 3
    rag_similarity_threshold: float = 0.55
    topic_reuse_threshold: float = 0.70
    topic_candidate_count: int = 3
    topic_fallback_threshold: float = 0.50

    cors_origins: str = "http://localhost:5173"

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, v: str, info: ValidationInfo) -> str:
        if v.lower().replace("_", "-").startswith("change-me"):
            app_env = (info.data.get("app_env") or "development").lower()
            if app_env not in ("development", "test"):
                raise ValueError("JWT_SECRET must not use a 'change-me' placeholder outside development")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
