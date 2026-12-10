"""Regras de negócio para o estado atual do mapa e dos vencimentos."""

from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy.orm import Session

from app.modules.digital_twin.repository import DigitalTwinRepository
from app.modules.digital_twin.schemas import (
    TwinBuilding,
    TwinEquipment,
    TwinFloor,
    TwinPlan,
    TwinRecord,
)
from app.modules.equipments.models import Equipment, EquipmentStatus
from app.modules.maintenance.models import EquipmentMaintenancePlan
from app.modules.organizations.models import Building, Floor, Zone
from app.modules.safety_records.models import (
    Anomaly,
    InterventionResult,
    MaintenanceIntervention,
    SafetyRecord,
)


STATUS_LABELS = {
    "OK": "Em dia",
    "DUE_SOON": "A vencer",
    "OVERDUE": "Vencido",
    "CRITICAL": "Anomalia",
    "INACTIVE": "Inativo",
    "MISSING_INFO": "Por registar",
}


class DigitalTwinService:
    """Monta a resposta segura da planta a partir dos registos atuais do banco."""

    def __init__(self, db: Session) -> None:
        self.repository = DigitalTwinRepository(db)

    def list_buildings(self) -> list[TwinBuilding]:
        result: list[TwinBuilding] = []
        for building in self.repository.list_buildings():
            equipments = self.repository.list_equipments(building.id)
            zones_by_id = {zone.id: zone for zone in self.repository.list_zones(building.id)}
            equipment_ids = [equipment.id for equipment in equipments]
            plans_by_equipment: dict[uuid.UUID, list[EquipmentMaintenancePlan]] = {}
            for plan in self.repository.list_plans(equipment_ids):
                plans_by_equipment.setdefault(plan.equipment_id, []).append(plan)

            records_by_equipment: dict[uuid.UUID, list[TwinRecord]] = {}
            open_anomalies: dict[uuid.UUID, int] = {}
            recommendations: dict[tuple[uuid.UUID, uuid.UUID | None], tuple[datetime, date]] = {}
            for anomaly, record in self.repository.list_anomalies(equipment_ids):
                equipment_id = anomaly.equipment_id
                if not equipment_id:
                    continue
                records_by_equipment.setdefault(equipment_id, []).append(
                    self._record(record, title="Anomalia de equipamento")
                )
                if anomaly.resolved_at is None:
                    open_anomalies[equipment_id] = open_anomalies.get(equipment_id, 0) + 1
            for intervention, record in self.repository.list_interventions(equipment_ids):
                if intervention.equipment_id:
                    records_by_equipment.setdefault(intervention.equipment_id, []).append(
                        self._record(record, title="Manutenção registada")
                    )
                    if (
                        intervention.is_validated
                        and intervention.result
                        in {
                            InterventionResult.APPROVED,
                            InterventionResult.APPROVED_WITH_OBSERVATIONS,
                        }
                        and intervention.next_recommended_date
                    ):
                        key = (intervention.equipment_id, intervention.operation_id)
                        existing = recommendations.get(key)
                        occurred_at = self._as_utc(record.occurred_at)
                        if existing is None or occurred_at > existing[0]:
                            recommendations[key] = (occurred_at, intervention.next_recommended_date)

            floor_models = [
                self._floor(
                    floor,
                    building,
                    [equipment for equipment in equipments if equipment.floor_id == floor.id],
                    plans_by_equipment,
                    records_by_equipment,
                    open_anomalies,
                    zones_by_id,
                    recommendations,
                )
                for floor in sorted(building.floors, key=lambda item: item.level_number)
            ]
            result.append(
                TwinBuilding(
                    id=building.id,
                    name=building.name,
                    model_3d_url=building.model_3d_url,
                    model_3d_format=building.model_3d_format,
                    floors=floor_models,
                )
            )
        return result

    def _floor(
        self,
        floor: Floor,
        building: Building,
        equipments: list[Equipment],
        plans_by_equipment: dict[uuid.UUID, list[EquipmentMaintenancePlan]],
        records_by_equipment: dict[uuid.UUID, list[TwinRecord]],
        open_anomalies: dict[uuid.UUID, int],
        zones_by_id: dict[uuid.UUID, Zone],
        recommendations: dict[tuple[uuid.UUID, uuid.UUID | None], tuple[datetime, date]],
    ) -> TwinFloor:
        return TwinFloor(
            id=floor.id,
            name=floor.name,
            level_number=floor.level_number,
            elevation_meters=floor.elevation_meters,
            plan_2d_url=floor.plan_2d_url,
            plan_2d_width=floor.plan_2d_width,
            plan_2d_height=floor.plan_2d_height,
            model_3d_url=floor.model_3d_url or building.model_3d_url,
            equipments=[
                self._equipment(
                    equipment,
                    plans_by_equipment.get(equipment.id, []),
                    records_by_equipment.get(equipment.id, []),
                    open_anomalies.get(equipment.id, 0),
                    floor,
                    zones_by_id.get(equipment.zone_id) if equipment.zone_id else None,
                    recommendations,
                )
                for equipment in equipments
            ],
        )

    def _equipment(
        self,
        equipment: Equipment,
        plans: list[EquipmentMaintenancePlan],
        records: list[TwinRecord],
        open_anomalies: int,
        floor: Floor,
        zone: Zone | None,
        recommendations: dict[tuple[uuid.UUID, uuid.UUID | None], tuple[datetime, date]],
    ) -> TwinEquipment:
        effective_plan_dates: list[date] = []
        plan_rows: list[TwinPlan] = []
        for plan in plans:
            recommendation = recommendations.get((equipment.id, plan.operation_id))
            due_date = plan.next_due_date
            if recommendation and (
                plan.last_validated_at is None
                or recommendation[0] > self._as_utc(plan.last_validated_at)
            ):
                due_date = recommendation[1]
            if due_date:
                effective_plan_dates.append(due_date)
            plan_rows.append(
                TwinPlan(
                    operation_name=plan.operation.name,
                    next_due_date=due_date,
                    status=self._plan_status(due_date),
                )
            )
        due_dates = effective_plan_dates
        if not due_dates and equipment.next_maintenance_date:
            due_dates.append(equipment.next_maintenance_date)
        next_due_date = min(due_dates) if due_dates else None
        status = self._status(equipment, next_due_date, open_anomalies)
        zone_name = zone.name if zone else None
        return TwinEquipment(
            id=equipment.id,
            asset_code=equipment.asset_code,
            equipment_type=equipment.equipment_type,
            system_type=equipment.system.system_type.value,
            floor_id=equipment.floor_id,
            floor_name=floor.name,
            zone_name=zone_name,
            location_description=equipment.location_description,
            pos_2d_x=equipment.pos_2d_x,
            pos_2d_y=equipment.pos_2d_y,
            pos_3d_x=equipment.pos_3d_x,
            pos_3d_y=equipment.pos_3d_y,
            pos_3d_z=equipment.pos_3d_z,
            model_3d_node_id=equipment.model_3d_node_id,
            status=status,
            status_label=STATUS_LABELS[status],
            next_due_date=next_due_date,
            last_maintenance_date=equipment.last_maintenance_date,
            open_anomalies_count=open_anomalies,
            plans=plan_rows,
            records=sorted(
                records,
                key=lambda record: self._as_utc(record.occurred_at),
                reverse=True,
            )[:10],
        )

    @staticmethod
    def _status(equipment: Equipment, due_date: date | None, open_anomalies: int) -> str:
        if equipment.status == EquipmentStatus.INACTIVE:
            return "INACTIVE"
        if open_anomalies or equipment.status == EquipmentStatus.CRITICAL:
            return "CRITICAL"
        if due_date is None:
            return "MISSING_INFO"
        if due_date < date.today():
            return "OVERDUE"
        if (
            equipment.status == EquipmentStatus.WARNING
            or due_date <= date.today() + timedelta(days=60)
        ):
            return "DUE_SOON"
        return "OK"

    @staticmethod
    def _plan_status(due_date: date | None) -> str:
        if due_date is None:
            return "MISSING_INFO"
        if due_date < date.today():
            return "OVERDUE"
        if due_date <= date.today() + timedelta(days=60):
            return "DUE_SOON"
        return "OK"

    @staticmethod
    def _record(record: SafetyRecord, *, title: str) -> TwinRecord:
        return TwinRecord(
            record_number=record.record_number,
            rs_group=record.rs_group.value,
            title=title,
            occurred_at=record.occurred_at,
            status=record.status.value,
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        return (
            value.replace(tzinfo=timezone.utc)
            if value.tzinfo is None
            else value.astimezone(timezone.utc)
        )

