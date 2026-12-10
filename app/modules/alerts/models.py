"""Modelos ORM de Alertas Preventivos e Auditoria (histórico de alterações)."""

from datetime import datetime, timezone
from enum import StrEnum
import uuid

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class AlertType(StrEnum):
    """Tipos de alertas gerados pela plataforma."""

    MAINTENANCE_DUE_60D = "MAINTENANCE_DUE_60D"  # 2 meses antes do vencimento
    MAINTENANCE_DUE_30D = "MAINTENANCE_DUE_30D"
    MAINTENANCE_DUE_15D = "MAINTENANCE_DUE_15D"
    MAINTENANCE_DUE_7D = "MAINTENANCE_DUE_7D"
    MAINTENANCE_DUE_TODAY = "MAINTENANCE_DUE_TODAY"
    MAINTENANCE_OVERDUE = "MAINTENANCE_OVERDUE"
    MISSING_INFO = "MISSING_INFO"
    CRITICAL_ANOMALY = "CRITICAL_ANOMALY"


class AlertStatus(StrEnum):
    """Estado de tratamento de um alerta."""

    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class Alert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Alertas de manutenção periódica, falta de informação e anomalias críticas."""

    __tablename__ = "alerts"

    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    equipment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    maintenance_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipment_maintenance_plans.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    anomaly_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("anomalies.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    alert_type: Mapped[AlertType] = mapped_column(
        Enum(AlertType, name="alert_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus, name="alert_status_enum", native_enum=False),
        nullable=False,
        default=AlertStatus.ACTIVE,
        index=True,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    acknowledged_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Trilha imutável de auditoria para histórico de alterações (conformidade SCIE / 10 anos)."""

    __tablename__ = "audit_logs"

    entity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    table_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    record_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # CREATE, UPDATE, VALIDATE, ARCHIVE
    old_values: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    new_values: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
