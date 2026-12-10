"""Configuração da conexão com o banco de dados (SQLAlchemy 2.0 + PostgreSQL)."""

from collections.abc import Generator
from datetime import datetime, timezone
import importlib.util
import uuid

from sqlalchemy import JSON, DateTime, Uuid, create_engine, inspect, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import settings


def normalize_database_url(url: str) -> str:
    """Ajusta URLs `postgres://` e `postgresql://` para o driver PostgreSQL instalado (`psycopg` v3 ou `psycopg2`)."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and importlib.util.find_spec("psycopg") is not None:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


DATABASE_URL = normalize_database_url(settings.DATABASE_URL)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Tipo portável: usa JSONB nativo no PostgreSQL e JSON padrão no SQLite (testes em memória).
JSONType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    """Classe base para todos os modelos SQLAlchemy do projeto."""


class UUIDPrimaryKeyMixin:
    """Mixin para chave primária interna em UUID v4."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


class TimestampMixin:
    """Mixin padrão de auditoria temporal (UTC)."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


def get_db() -> Generator[Session, None, None]:
    """Dependência FastAPI que fornece uma sessão de banco por requisição."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Cria as tabelas registradas no metadata do SQLAlchemy.

    Nota: importe os modelos de novos módulos em `app/modules/__init__.py`
    para garantir que sejam registrados no `Base.metadata`.
    """
    import app.modules  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_external_company_anepc_columns()


def _ensure_external_company_anepc_columns() -> None:
    """Garante colunas de certificação ANEPC em bancos já existentes (PostgreSQL/SQLite)."""
    inspector = inspect(engine)
    if "external_companies" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("external_companies")}
    is_pg = engine.dialect.name == "postgresql"
    json_sql = "JSONB" if is_pg else "JSON"
    additions = [
        ("website", "VARCHAR(255)"),
        ("district", "VARCHAR(80)"),
        ("certified_scopes", json_sql),
        ("anepc_valid_until", "DATE"),
    ]
    missing = [(name, col_type) for name, col_type in additions if name not in existing]
    if not missing:
        return
    with engine.begin() as conn:
        for name, col_type in missing:
            conn.execute(text(f"ALTER TABLE external_companies ADD COLUMN {name} {col_type}"))
