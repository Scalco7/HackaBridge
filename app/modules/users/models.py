"""Modelos ORM de Utilizadores e Perfis de Acesso (RBAC)."""

from enum import StrEnum
import uuid

from sqlalchemy import Boolean, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserRole(StrEnum):
    """Perfis de acesso da plataforma Modellame."""

    ADMIN = "ADMIN"
    SECURITY_MANAGER = "SECURITY_MANAGER"  # Gerente / Responsável / Delegado de Segurança
    LOCAL_TECHNICIAN = "LOCAL_TECHNICIAN"  # Técnico de manutenção local (tickets internos)
    EMPLOYEE = "EMPLOYEE"  # Funcionário do estabelecimento (login básico)
    CONSULTANT = "CONSULTANT"  # Consultor SCIE (ex.: Modellame)
    MAINTENANCE_COMPANY = "MAINTENANCE_COMPANY"  # Representante de empresa de manutenção


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Utilizador autenticado da plataforma."""

    __tablename__ = "users"

    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum", native_enum=False),
        nullable=False,
        default=UserRole.EMPLOYEE,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
