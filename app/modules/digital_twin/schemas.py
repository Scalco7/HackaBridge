"""Schemas da vista de planta 2D e gémeo digital 3D."""

from datetime import date, datetime
import uuid

from pydantic import BaseModel


class TwinRecord(BaseModel):
    record_number: str
    rs_group: str
    title: str
    occurred_at: datetime
    status: str


class TwinPlan(BaseModel):
    operation_name: str
    next_due_date: date | None
    status: str


class TwinEquipment(BaseModel):
    id: uuid.UUID
    asset_code: str
    equipment_type: str
    system_type: str
    floor_id: uuid.UUID | None
    floor_name: str | None
    zone_name: str | None
    location_description: str | None
    pos_2d_x: float | None
    pos_2d_y: float | None
    pos_3d_x: float | None
    pos_3d_y: float | None
    pos_3d_z: float | None
    model_3d_node_id: str | None
    status: str
    status_label: str
    next_due_date: date | None
    last_maintenance_date: date | None
    open_anomalies_count: int
    plans: list[TwinPlan]
    records: list[TwinRecord]


class TwinFloor(BaseModel):
    id: uuid.UUID
    name: str
    level_number: int
    elevation_meters: float | None
    plan_2d_url: str | None
    plan_2d_width: float | None
    plan_2d_height: float | None
    model_3d_url: str | None
    equipments: list[TwinEquipment]


class TwinBuilding(BaseModel):
    id: uuid.UUID
    name: str
    model_3d_url: str | None
    model_3d_format: str | None
    floors: list[TwinFloor]

