from functools import lru_cache
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load environment variables from .env files without exposing values.
# Default precedence: existing process env vars win over .env values.
# Set ENV_FILE_OVERRIDE=true when you explicitly want .env to override process env.
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_ENV_FILE_OVERRIDE = os.getenv("ENV_FILE_OVERRIDE", "false").lower() == "true"
load_dotenv(_BACKEND_DIR / ".env", override=_ENV_FILE_OVERRIDE)
load_dotenv(_BACKEND_DIR.parent / ".env", override=_ENV_FILE_OVERRIDE)


class Settings(BaseSettings):
    # env_file loading is handled explicitly via load_dotenv() above.
    model_config = SettingsConfigDict(extra="ignore")

    app_name: str = "Medical Chatbot API"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    cors_origin_regex: str = r"https://.*\.onrender\.com$"

    database_url: str = "postgresql+psycopg://medchat:medchat@localhost:5432/medchat"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        # Render may provide postgres:// or postgresql://; SQLAlchemy + psycopg(v3) expects postgresql+psycopg://
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://"):]
        return value
    auto_create_tables: bool = True  # Dev convenience; prefer Alembic migrations in production.

    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_placeholder_secret_in_production(cls, value: str) -> str:
        # A placeholder secret signs forgeable tokens. Refuse to start outside development
        # rather than silently accepting one.
        env = os.getenv("APP_ENV", "development").strip().lower()
        if env not in {"development", "dev", "test", "local"} and value in {
            "change-me-in-production",
            "",
            "secret",
        }:
            raise ValueError(
                "JWT_SECRET_KEY is still the placeholder value. Set a real secret before "
                f"running with APP_ENV={env}."
            )
        return value

    # Brute-force brake on login. Without this, bcrypt's ~4.6 attempts/sec is the only
    # limit, which allows sustained online password guessing.
    login_max_failures: int = 5
    login_lockout_seconds: int = 300

    # LLM provider: "openrouter" or "nim" (NVIDIA NIM, OpenAI-compatible).
    llm_provider: str = "openrouter"

    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_api_key: str = ""
    # Default to a currently available free OpenRouter model; override in .env as needed.
    openrouter_model: str = "nvidia/nemotron-3.5-super-vl:free"
    openrouter_timeout_seconds: int = 90

    # NVIDIA NIM (build.nvidia.com). OpenAI-compatible; needs an nvapi-... key.
    # The key may be provided as NIM_API_KEY or NVIDIA_NIM_API.
    nim_base_url: str = "https://integrate.api.nvidia.com/v1"
    nim_api_key: str = Field(default="", validation_alias=AliasChoices("NIM_API_KEY", "NVIDIA_NIM_API", "nim_api_key"))
    nim_model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    nim_timeout_seconds: int = 120
    # Reasoning models spend much of the budget on hidden reasoning before emitting content.
    nim_max_tokens: int = 3000

    # Embeddings (used for Qdrant memory). Default uses OpenRouter-compatible embeddings endpoint.
    embedding_provider: str = "openrouter"  # openrouter|nim|mock|disabled
    openrouter_embedding_model: str = "openai/text-embedding-3-small"
    nim_embedding_model: str = "nvidia/nemotron-3.5-embed-8b"
    embedding_dimensions: int = 1536
    embedding_timeout_seconds: int = 30

    # App behavior
    env_file_override: bool = False  # when true, .env values override process env vars

    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "medical_chat_memory"
    qdrant_vector_size: int = 1536
    memory_top_k: int = 5
    # Minimum cosine similarity for a memory point to be considered relevant.
    # Without a floor, an unrelated query still returns top_k weak matches (e.g. 0.24)
    # that get injected into the prompt as if they were about this student's topic.
    memory_min_score: float = 0.30
    # A recalled memory is only kept if its case shares at least this many clinical
    # concepts with the current case (Dgraph verification). 0 disables the check.
    # 2 is the observed floor that separates genuine presentations from cases that
    # happen to share one generic symptom such as "nausea".
    memory_graph_min_shared: int = 2
    # When True, memories from cases the graph cannot connect are discarded entirely.
    memory_graph_required: bool = True

    dgraph_addr: str = ""

    score_diagnosis_weight: float = 0.6
    score_process_weight: float = 0.4

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        return value

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
