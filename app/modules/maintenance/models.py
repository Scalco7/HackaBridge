"""Modelos ORM de Operações e Planos de Manutenção com prazos configuráveis."""

from datetime import date, datetime
from enum import StrEnum
import uuid

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.equipments.models import SystemType


class PlanStatus(StrEnum):
    """Estado de conformidade de um plano de manutenção."""

    UP_TO_DATE = "UP_TO_DATE"
    DUE_SOON = "DUE_SOON"  # Dentro da janela de alerta (ex.: 60 dias antes)
    OVERDUE = "OVERDUE"
    MISSING_INFO = "MISSING_INFO"  # Falta de informação deve ser sinalizada (regra MAPS)


class MaintenanceOperation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Catálogo configurável de operações periódicas (não fixas no código).

    Referências técnicas indicativas: NP 4413, NP EN 671-3, Nota Técnica n.º 12 ANEPC.
    """

    __tablename__ = "maintenance_operations"

    system_type: Mapped[SystemType] = mapped_column(
        Enum(SystemType, name="operation_system_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_periodicity_days: Mapped[int] = mapped_column(Integer, nullable=False)
    technical_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class EquipmentMaintenancePlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Plano de manutenção aplicado a um equipamento para uma operação específica."""

    __tablename__ = "equipment_maintenance_plans"
    __table_args__ = (
        UniqueConstraint("equipment_id", "operation_id", name="uq_plan_equipment_operation"),
    )

    equipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    operation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("maintenance_operations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    custom_periodicity_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Intervalos configuráveis de alerta em dias antes do vencimento (inclui 60 dias = 2 meses)
    alert_days_before: Mapped[list[int]] = mapped_column(
        JSONType,
        nullable=False,
        default=lambda: [60, 30, 15, 7, 0],
    )
    last_validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[PlanStatus] = mapped_column(
        Enum(PlanStatus, name="plan_status_enum", native_enum=False),
        nullable=False,
        default=PlanStatus.MISSING_INFO,
        index=True,
    )

    operation: Mapped["MaintenanceOperation"] = relationship()
