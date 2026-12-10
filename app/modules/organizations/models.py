"""Modelos ORM de Entidades, Edifícios, Andares, Setores/Zonas (2D/3D) e Empresas Externas."""

from datetime import date
import uuid

from sqlalchemy import Date, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class Entity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Empresa / entidade cliente da Modellame (multi-tenant)."""

    __tablename__ = "entities"

    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    tax_id: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True, index=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    buildings: Mapped[list["Building"]] = relationship(
        back_populates="entity",
        cascade="all, delete-orphan",
    )


class Building(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Edifício / estabelecimento pertencente a uma entidade."""

    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("entity_id", "code", name="uq_buildings_entity_code"),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    code: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    utilization_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    risk_category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    safety_delegate_name: Mapped[str | None] = mapped_column(String(150), nullable=True)

    # Modelo 3D geral do edifício (GLB/glTF/OBJ/IFC)
    model_3d_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_3d_format: Mapped[str | None] = mapped_column(String(20), nullable=True)
    model_3d_config: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    entity: Mapped["Entity"] = relationship(back_populates="buildings")
    floors: Mapped[list["Floor"]] = relationship(
        back_populates="building",
        cascade="all, delete-orphan",
    )
    zones: Mapped[list["Zone"]] = relationship(
        back_populates="building",
        cascade="all, delete-orphan",
    )


class Floor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Andar / piso de um edifício com suporte a planta 2D e modelo 3D opcional."""

    __tablename__ = "floors"
    __table_args__ = (
        UniqueConstraint("building_id", "level_number", name="uq_floors_building_level"),
    )

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    level_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    elevation_meters: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Planta 2D (SVG/PNG) e dimensões de referência
    plan_2d_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    plan_2d_width: Mapped[float | None] = mapped_column(Float, nullable=True)
    plan_2d_height: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Modelo 3D específico do andar (opcional caso não use modelo único no edifício)
    model_3d_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    building: Mapped["Building"] = relationship(back_populates="floors")
    zones: Mapped[list["Zone"]] = relationship(back_populates="floor")


class Zone(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Setor / zona de um edifício ou andar (ex.: Pediatria, Obstetrícia, Garagem)."""

    __tablename__ = "zones"
    __table_args__ = (
        UniqueConstraint("building_id", "code", name="uq_zones_building_code"),
    )

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    floor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("floors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_zone_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    code: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    zone_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    color_hex: Mapped[str | None] = mapped_column(String(16), nullable=True)

    # Geometria opcional para destaque visual na planta 2D e cena 3D
    polygon_2d: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    bounds_3d: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    building: Mapped["Building"] = relationship(back_populates="zones")
    floor: Mapped["Floor | None"] = relationship(back_populates="zones")
    parent_zone: Mapped["Zone | None"] = relationship(
        remote_side="Zone.id",
        back_populates="sub_zones",
    )
    sub_zones: Mapped[list["Zone"]] = relationship(back_populates="parent_zone")


class ExternalCompany(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Empresas terceiras de manutenção, entidades inspetoras, bombeiros ou formadoras."""

    __tablename__ = "external_companies"

    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    tax_id: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True, index=True)
    anepc_registration: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    company_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    district: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    certified_scopes: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    anepc_valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
