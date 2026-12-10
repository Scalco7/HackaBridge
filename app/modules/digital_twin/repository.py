"""Consultas de edifícios, pisos, equipamentos e registos para a vista 2D/3D."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.modules.equipments.models import Equipment
from app.modules.maintenance.models import EquipmentMaintenancePlan
from app.modules.organizations.models import Building, Floor, Zone
from app.modules.safety_records.models import Anomaly, MaintenanceIntervention, SafetyRecord


class DigitalTwinRepository:
    """Agrupa as leituras necessárias para apresentar um edifício no mapa."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_buildings(self) -> list[Building]:
        statement = (
            select(Building)
            .options(selectinload(Building.floors))
            .where(Building.floors.any(Floor.plan_2d_url.is_not(None)))
            .order_by(Building.name)
        )
        return list(self.db.scalars(statement).all())

    def list_equipments(self, building_id: uuid.UUID) -> list[Equipment]:
        statement = (
            select(Equipment)
            .options(joinedload(Equipment.system))
            .where(Equipment.building_id == building_id, Equipment.is_public_visible.is_(True))
            .order_by(Equipment.asset_code)
        )
        return list(self.db.scalars(statement).all())

    def list_zones(self, building_id: uuid.UUID) -> list[Zone]:
        statement = select(Zone).where(Zone.building_id == building_id)
        return list(self.db.scalars(statement).all())

    def list_plans(self, equipment_ids: list[uuid.UUID]) -> list[EquipmentMaintenancePlan]:
        if not equipment_ids:
            return []
        statement = (
            select(EquipmentMaintenancePlan)
            .options(joinedload(EquipmentMaintenancePlan.operation))
            .where(EquipmentMaintenancePlan.equipment_id.in_(equipment_ids))
            .order_by(EquipmentMaintenancePlan.next_due_date)
        )
        return list(self.db.scalars(statement).all())

    def list_anomalies(self, equipment_ids: list[uuid.UUID]) -> list[tuple[Anomaly, SafetyRecord]]:
        if not equipment_ids:
            return []
        statement = (
            select(Anomaly, SafetyRecord)
            .join(SafetyRecord, SafetyRecord.id == Anomaly.safety_record_id)
            .where(Anomaly.equipment_id.in_(equipment_ids), SafetyRecord.archived_at.is_(None))
            .order_by(SafetyRecord.occurred_at.desc())
        )
        return list(self.db.execute(statement).all())

    def list_interventions(
        self, equipment_ids: list[uuid.UUID]
    ) -> list[tuple[MaintenanceIntervention, SafetyRecord]]:
        if not equipment_ids:
            return []
        statement = (
            select(MaintenanceIntervention, SafetyRecord)
            .join(SafetyRecord, SafetyRecord.id == MaintenanceIntervention.safety_record_id)
            .where(
                MaintenanceIntervention.equipment_id.in_(equipment_ids),
                SafetyRecord.archived_at.is_(None),
            )
            .order_by(SafetyRecord.occurred_at.desc())
        )
        return list(self.db.execute(statement).all())
