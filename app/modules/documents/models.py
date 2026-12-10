"""Modelos ORM de Documentos (Laudos Técnicos, Termos de Responsabilidade e Extração de PDF)."""

from datetime import date, datetime
from enum import StrEnum
import uuid

from sqlalchemy import BigInteger, Date, DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class DocumentType(StrEnum):
    """Tipos de documentos arquivados na plataforma (retenção mínima de 10 anos)."""

    TECHNICAL_REPORT = "TECHNICAL_REPORT"  # Laudo técnico da empresa/técnico
    RESPONSIBILITY_TERM = "RESPONSIBILITY_TERM"  # Termo de responsabilidade sobre equipamentos
    INSPECTION_REPORT = "INSPECTION_REPORT"  # Relatório de vistoria/inspeção/fiscalização
    FIREFIGHTER_REPORT = "FIREFIGHTER_REPORT"  # Cópia de relatório dos bombeiros/emergência
    PHOTO_EVIDENCE = "PHOTO_EVIDENCE"  # Foto tirada no terreno
    TRAINING_RECORD = "TRAINING_RECORD"  # Certificado/lista de presenças de formação
    DRILL_REPORT = "DRILL_REPORT"  # Relatório/avaliação de simulacro
    CERTIFICATE = "CERTIFICATE"
    OTHER = "OTHER"


class ExtractionStatus(StrEnum):
    """Estado do pipeline de extração automática de dados de PDFs."""

    NOT_APPLICABLE = "NOT_APPLICABLE"
    PENDING = "PENDING"
    EXTRACTED = "EXTRACTED"
    REVIEWED = "REVIEWED"
    FAILED = "FAILED"


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Arquivo documental centralizado — pode ser vinculado a N registos e N equipamentos sem duplicação."""

    __tablename__ = "documents"

    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    document_type: Mapped[DocumentType] = mapped_column(
        Enum(DocumentType, name="document_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    document_reference: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Metadados do arquivo físico/storage + integridade (prova legal de 10 anos)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    # Dados do emissor (laudo técnico / termo de responsabilidade)
    issued_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    issuer_company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_companies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    issuer_technician_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    issuer_technician_role: Mapped[str | None] = mapped_column(String(120), nullable=True)
    issuer_technician_license: Mapped[str | None] = mapped_column(String(80), nullable=True)

    # Extração automática de dados de PDFs para autopreenchimento
    extraction_status: Mapped[ExtractionStatus] = mapped_column(
        Enum(ExtractionStatus, name="extraction_status_enum", native_enum=False),
        nullable=False,
        default=ExtractionStatus.NOT_APPLICABLE,
    )
    extracted_data: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
