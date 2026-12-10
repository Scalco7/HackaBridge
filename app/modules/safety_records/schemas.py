"""Schemas Pydantic para criação de Registos de Segurança (RS 5 e RS 7)."""

from datetime import date, datetime
import uuid

from pydantic import BaseModel, Field


class RS5MaintenanceCreate(BaseModel):
    """Payload para registar uma ação de manutenção periódica ou corretiva (RS 5)."""

    equipment_ids: list[uuid.UUID] = Field(
        default_factory=list,
        description="Lista de UUIDs dos equipamentos intervencionados (opcional se equipment_codes for fornecido).",
    )
    equipment_codes: list[str] = Field(
        default_factory=list,
        description="Lista de códigos físicos (asset_code) dos equipamentos intervencionados.",
    )
    maintenance_kind: str = Field(
        default="periodic",
        pattern="^(periodic|corrective)$",
        description="Tipo de manutenção: periodic (periódica) ou corrective (resolução de RS 3).",
    )
    work_description: str = Field(..., min_length=3, max_length=4000)
    performed_at: date
    provider_name: str = Field(..., min_length=2, max_length=150)
    report_reference: str | None = Field(default=None, max_length=120)
    materials: str | None = Field(default=None, max_length=1000)
    observations: str | None = Field(default=None, max_length=2000)
    technical_report_document_id: uuid.UUID
    responsibility_term_document_id: uuid.UUID


class RS5MaintenanceResponse(BaseModel):
    """Resposta da criação de um registo de manutenção RS 5."""

    id: uuid.UUID
    record_number: str
    rs_group: str
    equipment_codes: list[str]
    performed_at: date
    provider_name: str
    message: str


class RS7EquipmentItem(BaseModel):
    """Equipamento envolvido numa ocorrência RS 7 com descrição individual."""

    equipment_id: uuid.UUID
    description: str = Field(..., min_length=3, max_length=2000)


class RS7OccurrenceCreate(BaseModel):
    """Payload para registar uma ocorrência relacionada com SCIE (RS 7)."""

    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=3, max_length=4000)
    occurred_at: datetime | None = None
    location_text: str | None = Field(default=None, max_length=255)
    intervener_name: str | None = Field(default=None, max_length=150)
    observations: str | None = Field(default=None, max_length=2000)
    equipments: list[RS7EquipmentItem] = Field(..., min_length=1)


class RS7EquipmentItemResponse(BaseModel):
    """Detalhe de um equipamento associado à ocorrência RS 7."""

    equipment_id: uuid.UUID
    asset_code: str
    equipment_type: str
    description: str


class RS7OccurrenceResponse(BaseModel):
    """Resposta da criação de uma ocorrência RS 7."""

    id: uuid.UUID
    record_number: str
    rs_group: str
    title: str
    occurred_at: datetime
    equipments: list[RS7EquipmentItemResponse]
    message: str
