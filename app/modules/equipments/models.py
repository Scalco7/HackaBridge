"""Modelos ORM de Sistemas de Segurança e Equipamentos (com ID real, QR Code e 2D/3D)."""

from datetime import date
from enum import StrEnum
import uuid

from sqlalchemy import Boolean, Date, Enum, Float, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class SystemType(StrEnum):
    """Tipos de sistemas abrangidos pela plataforma (prioritários: Extintores, Carretéis/RIA, SADI)."""

    EXTINGUISHER = "EXTINGUISHER"
    HOSE_REEL_RIA = "HOSE_REEL_RIA"
    SADI = "SADI"
    TECHNICAL_INSTALLATION = "TECHNICAL_INSTALLATION"
    OTHER = "OTHER"


class EquipmentStatus(StrEnum):
    """Estado operacional/conformidade atual do equipamento."""

    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    INACTIVE = "INACTIVE"


class SafetySystem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Sistema de segurança instalado em um edifício (ex.: Rede de Extintores, SADI Piso 1)."""

    __tablename__ = "safety_systems"

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    system_type: Mapped[SystemType] = mapped_column(
        Enum(SystemType, name="system_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    equipments: Mapped[list["Equipment"]] = relationship(
        back_populates="system",
        cascade="all, delete-orphan",
    )


class Equipment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Equipamento individual de segurança (extintor, carretel, central/componente SADI, etc.).

    Combina:
    - `id` (UUID): chave interna imutável do sistema.
    - `asset_code`: ID/código real do equipamento no mundo físico (ex.: `EXT-001`, `SADI-C01`).
    - `serial_number`: número de série do fabricante.
    - `public_token` / `qr_code`: identificação para página pública e leitura de QR Code no terreno.
    """

    __tablename__ = "equipments"
    __table_args__ = (
        UniqueConstraint("building_id", "asset_code", name="uq_equipments_building_asset_code"),
    )

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    system_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_systems.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Self-FK para associar detetores, botoneiras, sirenes, módulos e baterias à Central SADI
    parent_equipment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("equipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Identificação do mundo real e página pública
    asset_code: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    serial_number: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    qr_code: Mapped[str | None] = mapped_column(String(150), nullable=True, unique=True, index=True)
    public_token: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        unique=True,
        default=uuid.uuid4,
        index=True,
    )
    is_public_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Caracterização técnica
    equipment_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Ex.: {"agent": "ABC", "capacity_kg": 6, "pressure_bar": 15} ou dados de mangueira/SADI
    specs: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    manufacture_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    installation_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_maintenance_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_maintenance_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)

    status: Mapped[EquipmentStatus] = mapped_column(
        Enum(EquipmentStatus, name="equipment_status_enum", native_enum=False),
        nullable=False,
        default=EquipmentStatus.OK,
        index=True,
    )

    # Localização estruturada (Andar + Setor/Zona)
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
    location_description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Coordenadas na planta 2D (normalizadas 0..1 ou unidades da planta)
    pos_2d_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    pos_2d_y: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Coordenadas e vínculo no modelo 3D (GLB/glTF/IFC)
    pos_3d_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    pos_3d_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    pos_3d_z: Mapped[float | None] = mapped_column(Float, nullable=True)
    rotation_3d: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    model_3d_node_id: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)

    system: Mapped["SafetySystem"] = relationship(back_populates="equipments")
    parent_equipment: Mapped["Equipment | None"] = relationship(
        remote_side="Equipment.id",
        back_populates="components",
    )
    components: Mapped[list["Equipment"]] = relationship(back_populates="parent_equipment")
