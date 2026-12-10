"""Configurações centralizadas da aplicação via variáveis de ambiente (.env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações carregadas automaticamente do arquivo .env e variáveis do ambiente."""

    APP_NAME: str = "HackaBridge"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    HOST: str = "0.0.0.0"
    PORT: int = 8000

    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

    DATABASE_URL: str = "sqlite:///./hackabridge.db"
    UPLOADS_DIR: str = "uploads"

    SECRET_KEY: str = "troque-esta-chave-por-uma-string-secreta-segura"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Retorna instância única (cacheada) das configurações."""
    return Settings()


settings = get_settings()
