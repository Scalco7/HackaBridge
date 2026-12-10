"""Modelos ORM dos Registos de Segurança (RS 1 a RS 10), encadeamentos, anomalias e intervenções.

Baseado no Capítulo VI das MAPS (artigo 201.º do RT-SCIE — retenção mínima de 10 anos).
"""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
import uuid

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class RSGroup(StrEnum):
    """Os dez grupos oficiais de Registos de Segurança (RS 1 a RS 10)."""

    RS1 = "RS1"  # Relatórios de vistoria, inspeção e fiscalização
    RS2 = "RS2"  # Anomalias relacionadas com instalações técnicas
    RS3 = "RS3"  # Anomalias relacionadas com equipamentos e sistemas de segurança (prioritário)
    RS4 = "RS4"  # Ações de manutenção efetuadas nas instalações técnicas
    RS5 = "RS5"  # Ações de manutenção nos equipamentos e sistemas de segurança (prioritário)
    RS6 = "RS6"  # Modificações, alterações e trabalhos perigosos efetuados
    RS7 = "RS7"  # Ocorrências relacionadas com segurança contra incêndio
    RS8 = "RS8"  # Cópias dos relatórios de intervenção dos bombeiros ou outras emergências
    RS9 = "RS9"  # Relatórios das ações de formação
    RS10 = "RS10"  # Relatórios dos exercícios de simulação / simulacros


class RecordStatus(StrEnum):
    """Estado do ciclo de vida de um Registo de Segurança."""

    DRAFT = "DRAFT"
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_VALIDATION = "PENDING_VALIDATION"
    VALIDATED = "VALIDATED"
    PARTIAL = "PARTIAL"
    CLOSED = "CLOSED"


class RecordLinkType(StrEnum):
    """Tipo de relação/encadeamento entre dois Registos de Segurança (ex.: RS 5 resolve RS 3)."""

    RESOLVES = "RESOLVES"
    ORIGINATED_FROM = "ORIGINATED_FROM"
    FOLLOW_UP = "FOLLOW_UP"
    RELATED = "RELATED"


class AnomalySeverity(StrEnum):
    """Impacto/gravidade de uma anomalia (RS 2 / RS 3)."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class InterventionResult(StrEnum):
    """Resultado de uma ação de manutenção em um equipamento (RS 4 / RS 5)."""

    APPROVED = "APPROVED"
    APPROVED_WITH_OBSERVATIONS = "APPROVED_WITH_OBSERVATIONS"
    PARTIAL = "PARTIAL"  # Não renova automaticamente todos os prazos!
    FAILED = "FAILED"


class DocumentRole(StrEnum):
    """Papel de um documento anexado a um Registo de Segurança."""

    PRIMARY_REPORT = "PRIMARY_REPORT"  # Laudo técnico / relatório principal
    RESPONSIBILITY_TERM = "RESPONSIBILITY_TERM"  # Termo de responsabilidade
    EVIDENCE = "EVIDENCE"  # Foto ou evidência complementar
    OTHER_ATTACHMENT = "OTHER_ATTACHMENT"


class SafetyRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tabela central dos 10 grupos de Registos de Segurança (RS 1 a RS 10)."""

    __tablename__ = "safety_records"
    __table_args__ = (
        UniqueConstraint("building_id", "record_number", name="uq_safety_records_building_number"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("floors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    zone_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    rs_group: Mapped[RSGroup] = mapped_column(
        Enum(RSGroup, name="rs_group_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    # Código legível do registo (ex.: RS5-2026-0014) e referência oficial do relatório externo
    record_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    report_reference: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    installation_name: Mapped[str | None] = mapped_column(String(150), nullable=True)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    location_text: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Datas / horários oficiais (suporta data simples e início/fim de RS 6 e RS 8)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Quem abriu (suporta Guest/Anônimo quando created_by_user_id é NULL)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_guest_report: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reporter_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    reporter_contact: Mapped[str | None] = mapped_column(String(150), nullable=True)

    # Responsável interno e executante/entidade externa (colunas oficiais dos formulários RS)
    responsible_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    intervener_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    intervener_role: Mapped[str | None] = mapped_column(String(120), nullable=True)

    # Custo, observações e rúbrica/assinatura (presentes em todos os modelos do Capítulo VI)
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    signed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    signature_rubric: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[RecordStatus] = mapped_column(
        Enum(RecordStatus, name="record_status_enum", native_enum=False),
        nullable=False,
        default=RecordStatus.OPEN,
        index=True,
    )

    # Metadados específicos de RS 1, RS 6, RS 7, RS 8, RS 9 e RS 10 (incluindo anexos de simulacros)
    details: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    # Retenção mínima de 10 anos — nunca remover fisicamente
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    anomaly: Mapped["Anomaly | None"] = relationship(
        back_populates="safety_record",
        uselist=False,
        cascade="all, delete-orphan",
    )
    interventions: Mapped[list["MaintenanceIntervention"]] = relationship(
        back_populates="safety_record",
        cascade="all, delete-orphan",
    )
    document_links: Mapped[list["SafetyRecordDocument"]] = relationship(
        back_populates="safety_record",
        cascade="all, delete-orphan",
    )


class SafetyRecordLink(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Encadeamento N:M entre Registos de Segurança (ex.: RS 5 resolve RS 3; RS 1 origina RS 3)."""

    __tablename__ = "safety_record_links"
    __table_args__ = (
        UniqueConstraint(
            "source_record_id",
            "target_record_id",
            "relation_type",
            name="uq_record_link_source_target_type",
        ),
    )

    source_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    relation_type: Mapped[RecordLinkType] = mapped_column(
        Enum(RecordLinkType, name="record_link_type_enum", native_enum=False),
        nullable=False,
        default=RecordLinkType.RESOLVES,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class Anomaly(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Detalhamento de Anomalias (RS 2 e RS 3) + fluxo de tickets do técnico local."""

    __tablename__ = "anomalies"

    safety_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_records.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    equipment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    severity: Mapped[AnomalySeverity] = mapped_column(
        Enum(AnomalySeverity, name="anomaly_severity_enum", native_enum=False),
        nullable=False,
        default=AnomalySeverity.MEDIUM,
        index=True,
    )
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    repair_duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Fluxo de ticket para Técnico de Manutenção Local vs. Empresa Externa
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requires_external_company: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    safety_record: Mapped["SafetyRecord"] = relationship(back_populates="anomaly")


class MaintenanceIntervention(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Detalhamento de intervenções por equipamento e operação (RS 4 e RS 5)."""

    __tablename__ = "maintenance_interventions"

    safety_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    equipment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    operation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("maintenance_operations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    result: Mapped[InterventionResult] = mapped_column(
        Enum(InterventionResult, name="intervention_result_enum", native_enum=False),
        nullable=False,
        default=InterventionResult.APPROVED,
    )
    # Regra MAPS: intervenção parcial ou não validada NÃO renova automaticamente os prazos
    is_validated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    validated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_recommended_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    safety_record: Mapped["SafetyRecord"] = relationship(back_populates="interventions")


class SafetyRecordDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tabela N:M que associa documentos (laudos/termos/fotos) a Registos de Segurança sem duplicação."""

    __tablename__ = "safety_record_documents"
    __table_args__ = (
        UniqueConstraint("safety_record_id", "document_id", name="uq_safety_record_document"),
    )

    safety_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    role: Mapped[DocumentRole] = mapped_column(
        Enum(DocumentRole, name="document_role_enum", native_enum=False),
        nullable=False,
        default=DocumentRole.PRIMARY_REPORT,
    )

    safety_record: Mapped["SafetyRecord"] = relationship(back_populates="document_links")


class EquipmentDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tabela N:M que vincula 1 laudo ou termo de responsabilidade a vários equipamentos sem duplicação."""

    __tablename__ = "equipment_documents"
    __table_args__ = (
        UniqueConstraint("equipment_id", "document_id", name="uq_equipment_document"),
    )

    equipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
