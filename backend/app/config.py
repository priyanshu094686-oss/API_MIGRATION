"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with safe defaults for local development."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MigrationIQ"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    # AI Providers
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:1.5b"
    OLLAMA_TIMEOUT_SECONDS: int = 60
    DEFAULT_AI_PROVIDER: str = "ollama"

    # Database
    DATABASE_URL: str = "sqlite:///./migrationiq.db"

    # Migration & Security limits
    MAX_MIGRATION_RETRIES: int = 3
    MAX_UPLOAD_SIZE_MB: int = 25
    MAX_EXTRACTED_SIZE_MB: int = 50
    MAX_ARCHIVE_FILES: int = 1000
    TEST_TIMEOUT_SECONDS: int = 30
    DOCKER_SANDBOX_ENABLED: bool = False
    DOCKER_SANDBOX_IMAGE: str = "python:3.12-slim"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Directories
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    WORKSPACES_DIR: Path = BASE_DIR / "workspaces"
    UPLOADS_DIR: Path = BASE_DIR / "uploads"
    REPORTS_DIR: Path = BASE_DIR / "reports_output"
    DEMO_PROJECT_DIR: Path = BASE_DIR / "demo_project"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def ensure_directories(self) -> None:
        self.WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
        self.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        self.REPORTS_DIR.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
