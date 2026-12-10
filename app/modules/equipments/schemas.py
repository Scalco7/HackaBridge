"""Schemas Pydantic do módulo `equipments` (incluindo visão pública e reporte anônimo)."""

from datetime import date, datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.modules.equipments.models import EquipmentStatus, SystemType
from app.modules.maintenance.models import PlanStatus
from app.modules.safety_records.models import AnomalySeverity, InterventionResult


class EquipmentCreate(BaseModel):
    """Payload para cadastro de um equipamento no inventário."""

    building_id: uuid.UUID
    system_id: uuid.UUID
    parent_equipment_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    zone_id: uuid.UUID | None = None

    asset_code: str = Field(..., min_length=1, max_length=100, examples=["EXT-201"])
    serial_number: str | None = Field(default=None, max_length=120)
    qr_code: str | None = Field(default=None, max_length=150)
    is_public_visible: bool = True

    equipment_type: str = Field(..., min_length=2, max_length=100, examples=["Extintor Pó ABC 6kg"])
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    specs: dict | None = None

    manufacture_date: date | None = None
    installation_date: date | None = None
    last_maintenance_date: date | None = None
    next_maintenance_date: date | None = None
    status: EquipmentStatus = EquipmentStatus.OK

    location_description: str | None = Field(default=None, max_length=255)
    pos_2d_x: float | None = None
    pos_2d_y: float | None = None
    pos_3d_x: float | None = None
    pos_3d_y: float | None = None
    pos_3d_z: float | None = None
    rotation_3d: dict | None = None
    model_3d_node_id: str | None = Field(default=None, max_length=150)


class EquipmentResponse(BaseModel):
    """Representação completa de um equipamento (uso interno/autenticado)."""

    id: uuid.UUID
    building_id: uuid.UUID
    system_id: uuid.UUID
    parent_equipment_id: uuid.UUID | None
    floor_id: uuid.UUID | None
    zone_id: uuid.UUID | None

    asset_code: str
    serial_number: str | None
    qr_code: str | None
    public_token: uuid.UUID
    is_public_visible: bool

    equipment_type: str
    brand: str | None
    model: str | None
    specs: dict | None
    manufacture_date: date | None
    installation_date: date | None
    last_maintenance_date: date | None
    next_maintenance_date: date | None
    status: EquipmentStatus

    location_description: str | None
    pos_2d_x: float | None
    pos_2d_y: float | None
    pos_3d_x: float | None
    pos_3d_y: float | None
    pos_3d_z: float | None
    rotation_3d: dict | None
    model_3d_node_id: str | None

    model_config = ConfigDict(from_attributes=True)


class EquipmentUpdate(BaseModel):
    """Payload para alteração parcial de um equipamento existente."""

    system_id: uuid.UUID | None = None
    parent_equipment_id: uuid.UUID | None = None
    floor_id: uuid.UUID | None = None
    zone_id: uuid.UUID | None = None

    asset_code: str | None = Field(default=None, min_length=1, max_length=100)
    serial_number: str | None = Field(default=None, max_length=120)
    qr_code: str | None = Field(default=None, max_length=150)
    is_public_visible: bool | None = None

    equipment_type: str | None = Field(default=None, min_length=2, max_length=100)
    brand: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    specs: dict | None = None

    manufacture_date: date | None = None
    installation_date: date | None = None
    last_maintenance_date: date | None = None
    next_maintenance_date: date | None = None
    status: EquipmentStatus | None = None

    location_description: str | None = Field(default=None, max_length=255)
    pos_2d_x: float | None = None
    pos_2d_y: float | None = None
    pos_3d_x: float | None = None
    pos_3d_y: float | None = None
    pos_3d_z: float | None = None
    rotation_3d: dict | None = None
    model_3d_node_id: str | None = Field(default=None, max_length=150)


class EquipmentDetailResponse(EquipmentResponse):
    """Equipamento enriquecido com nomes legíveis de edifício, sistema, piso e setor."""

    building_name: str | None = None
    system_name: str | None = None
    system_type: SystemType | None = None
    floor_name: str | None = None
    zone_name: str | None = None
    public_url: str


class BuildingOption(BaseModel):
    id: uuid.UUID
    name: str
    code: str | None = None


class SystemOption(BaseModel):
    id: uuid.UUID
    building_id: uuid.UUID
    name: str
    system_type: SystemType


class FloorOption(BaseModel):
    id: uuid.UUID
    building_id: uuid.UUID
    name: str
    level_number: int


class ZoneOption(BaseModel):
    id: uuid.UUID
    building_id: uuid.UUID
    floor_id: uuid.UUID | None = None
    name: str
    code: str | None = None


class ParentEquipmentOption(BaseModel):
    id: uuid.UUID
    building_id: uuid.UUID
    asset_code: str
    equipment_type: str


class EquipmentFormOptionsResponse(BaseModel):
    """Opções de selects para o formulário de registo e edição de equipamentos."""

    buildings: list[BuildingOption]
    systems: list[SystemOption]
    floors: list[FloorOption]
    zones: list[ZoneOption]
    parent_equipments: list[ParentEquipmentOption]


class PublicMaintenanceEvent(BaseModel):
    """Registro público (não sensível) de uma manutenção ou troca recente (RS 5)."""

    occurred_at: datetime
    title: str
    operation_name: str | None = None
    result: InterventionResult
    company_name: str | None = None


class PublicMaintenancePlanItem(BaseModel):
    """Próxima operação periódica prevista para o equipamento (dados públicos)."""

    operation_name: str
    technical_reference: str | None = None
    next_due_date: date | None = None
    status: PlanStatus


class PublicEquipmentResponse(BaseModel):
    """Dados públicos (não sensíveis) exibidos na página pública / QR Code do equipamento."""

    public_token: uuid.UUID
    asset_code: str
    serial_number: str | None = None
    equipment_type: str
    system_type: SystemType
    system_name: str
    brand: str | None = None
    model: str | None = None
    specs: dict | None = None

    building_name: str
    floor_name: str | None = None
    zone_name: str | None = None
    location_description: str | None = None

    status: EquipmentStatus
    status_label: str
    manufacture_date: date | None = None
    installation_date: date | None = None
    last_maintenance_date: date | None = None
    next_maintenance_date: date | None = None

    open_anomalies_count: int = 0
    upcoming_plans: list[PublicMaintenancePlanItem] = []
    recent_maintenances: list[PublicMaintenanceEvent] = []


class PublicAnomalyReportCreate(BaseModel):
    """Payload simplificado para reporte de ocorrência/anomalia por visitante ou funcionário (RS 3)."""

    title: str = Field(
        ...,
        min_length=3,
        max_length=200,
        examples=["Lacre do extintor rompido ou obstruído"],
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
        examples=["O extintor está sem lacre e com o manômetro na faixa vermelha."],
    )
    severity: AnomalySeverity = AnomalySeverity.MEDIUM
    reporter_name: str | None = Field(default=None, max_length=150)
    reporter_contact: str | None = Field(default=None, max_length=150)


class PublicAnomalyReportResponse(BaseModel):
    """Confirmação amigável retornada após abertura de anomalia pública (RS 3)."""

    record_number: str
    status: str
    message: str
