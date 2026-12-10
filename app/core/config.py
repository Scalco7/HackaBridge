"""Configurações centralizadas da aplicação via variáveis de ambiente (.env)."""

from functools import lru_cache
import os
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_IS_VERCEL = bool(os.getenv("VERCEL"))
_DEFAULT_DATABASE_URL = "sqlite:////tmp/soter.db" if _IS_VERCEL else "sqlite:///./soter.db"
_DEFAULT_UPLOADS_DIR = "/tmp/uploads" if _IS_VERCEL else "uploads"


class Settings(BaseSettings):
    """Configurações carregadas automaticamente do arquivo .env e variáveis do ambiente."""

    APP_NAME: str = "SOTER"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    HOST: str = "0.0.0.0"
    PORT: int = 8000

    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] | str = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: list[str] | str) -> list[str]:
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return []
            if cleaned.startswith("["):
                import json

                parsed = json.loads(cleaned)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in cleaned.split(",") if item.strip()]
        return value

    DATABASE_URL: str = _DEFAULT_DATABASE_URL
    STORAGE_BACKEND: str = "local"
    UPLOADS_DIR: str = _DEFAULT_UPLOADS_DIR

    @property
    def resolved_uploads_dir(self) -> Path:
        """Resolve `UPLOADS_DIR` ancorado na raiz do projeto quando relativo."""
        path = Path(self.UPLOADS_DIR)
        if path.is_absolute():
            return path.resolve()
        return (_PROJECT_ROOT / path).resolve()
    GEMINI_API_KEY: SecretStr | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    SECRET_KEY: str = "troque-esta-chave-por-uma-string-secreta-segura"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    model_config = SettingsConfigDict(
        # Compatibilidade com o .env do extrator original; o .env principal tem prioridade.
        env_file=(
            Path(__file__).resolve().parents[2] / "pdf_extractor/.env",
            Path(__file__).resolve().parents[2] / ".env",
        ),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Retorna instância única (cacheada) das configurações."""
    return Settings()


settings = get_settings()
