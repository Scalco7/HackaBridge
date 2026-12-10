"""Carrega no banco a planta SCIE de demonstração fornecida com o projeto.

Uso:
    python -m scripts.seed_scie_map_demo
"""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import SessionLocal, init_db
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.maintenance.models import (
    EquipmentMaintenancePlan,
    MaintenanceOperation,
    PlanStatus,
)
from app.modules.organizations.models import Building, Entity, Floor
from app.modules.safety_records.models import (
    Anomaly,
    AnomalySeverity,
    RecordStatus,
    RSGroup,
    SafetyRecord,
)


# Código, descrição, sistema, piso, X (m), Y (m), estado, última manutenção,
# próxima manutenção, localização. As datas são exemplos provenientes da planta anexada.
EQUIPMENT_ROWS = [
    (
        "CAR-01", "Carretel de incêndio", SystemType.HOSE_REEL_RIA, 1, 4.00, 6.84,
        "OK", "2026-04-20", "2027-04-20", "Receção",
    ),
    (
        "CAR-03", "Carretel de incêndio", SystemType.HOSE_REEL_RIA, 1, 22.32, 21.00,
        "OK", "2026-04-20", "2027-04-20", "Corredor B",
    ),
    (
        "CEN-01", "Central de deteção de incêndio", SystemType.SADI, 1, 9.85, 4.20,
        "DUE_SOON", "2026-01-14", "2027-01-14", "Central de incêndios",
    ),
    (
        "EXT-01", "Extintor n.º 1", SystemType.EXTINGUISHER, 1, 0.45, 3.00,
        "OK", "2026-03-12", "2027-03-12", "Hall de entrada",
    ),
    (
        "EXT-02", "Extintor n.º 2", SystemType.EXTINGUISHER, 1, 13.55, 6.82,
        "OK", "2026-03-12", "2027-03-12", "Corredor A",
    ),
    (
        "EXT-03", "Extintor n.º 3", SystemType.EXTINGUISHER, 1, 20.00, 4.82,
        "CRITICAL", "2026-03-12", "2027-03-12", "Open space 1",
    ),
    (
        "EXT-07", "Extintor n.º 7", SystemType.EXTINGUISHER, 1, 20.68, 17.00,
        "OK", "2026-03-12", "2027-03-12", "Corredor B",
    ),
    (
        "EXT-08", "Extintor n.º 8", SystemType.EXTINGUISHER, 1, 26.50, 6.82,
        "OK", "2026-03-12", "2027-03-12", "Copa / refeitório",
    ),
    (
        "EXT-09", "Extintor n.º 9", SystemType.EXTINGUISHER, 1, 18.30, 7.18,
        "OK", "2026-03-12", "2027-03-12", "Sala de servidores",
    ),
    (
        "PCF-01", "Porta corta-fogo", SystemType.TECHNICAL_INSTALLATION, 1, 22.50, 23.75,
        "OK", "2026-05-06", "2027-05-06", "Escadas direitas",
    ),
    (
        "PCF-04", "Porta corta-fogo", SystemType.TECHNICAL_INSTALLATION, 1, 2.50, 7.00,
        "OK", "2026-05-06", "2027-05-06", "Escadas esquerdas",
    ),
    (
        "PCF-06", "Porta corta-fogo", SystemType.TECHNICAL_INSTALLATION, 1, 17.25, 7.00,
        "DUE_SOON", "2026-01-20", "2027-01-20", "Sala de servidores",
    ),
    (
        "CAR-02", "Carretel de incêndio", SystemType.HOSE_REEL_RIA, 2, 22.32, 21.00,
        "OK", "2026-04-20", "2027-04-20", "Sala 8",
    ),
    (
        "CAR-04", "Carretel de incêndio", SystemType.HOSE_REEL_RIA, 2, 4.00, 6.84,
        "OK", "2026-04-20", "2027-04-20", "Átrio do piso",
    ),
    (
        "EXT-04", "Extintor n.º 4", SystemType.EXTINGUISHER, 2, 9.20, 5.18,
        "OK", "2026-03-12", "2027-03-12", "Sala de formação",
    ),
    (
        "EXT-05", "Extintor n.º 5", SystemType.EXTINGUISHER, 2, 22.00, 4.82,
        "OK", "2026-03-12", "2027-03-12", "Open space 2",
    ),
    (
        "EXT-06", "Extintor n.º 6", SystemType.EXTINGUISHER, 2, 20.68, 17.00,
        "OK", "2026-03-12", "2027-03-12", "Corredor A",
    ),
    (
        "EXT-10", "Extintor n.º 10", SystemType.EXTINGUISHER, 2, 26.50, 6.82,
        "OK", "2026-03-12", "2027-03-12", "Open space 2",
    ),
    (
        "EXT-11", "Extintor n.º 11", SystemType.EXTINGUISHER, 2, 13.55, 6.82,
        "OK", "2026-03-12", "2027-03-12", "Corredor A",
    ),
    (
        "EXT-12", "Extintor n.º 12", SystemType.EXTINGUISHER, 2, 0.45, 6.00,
        "OK", "2026-03-12", "2027-03-12", "Escadas esquerdas",
    ),
    (
        "PCF-02", "Porta corta-fogo", SystemType.TECHNICAL_INSTALLATION, 2, 2.50, 7.00,
        "CRITICAL", "2026-05-06", "2027-05-06", "Escadas esquerdas",
    ),
    (
        "PCF-03", "Porta corta-fogo", SystemType.TECHNICAL_INSTALLATION, 2, 14.00, 6.00,
        "DUE_SOON", "2026-01-28", "2027-01-28", "Corredor A",
    ),
    (
        "PCF-05", "Porta corta-fogo", SystemType.TECHNICAL_INSTALLATION, 2, 22.50, 23.75,
        "OK", "2026-05-06", "2027-05-06", "Escadas direitas",
    ),
    (
        "PT-QGBT", "Porta técnica corta-fogo", SystemType.TECHNICAL_INSTALLATION, 1,
        None, None, "MISSING_INFO", None, None, "QGBT",
    ),
    (
        "PT-QP2", "Porta técnica corta-fogo", SystemType.TECHNICAL_INSTALLATION, 2,
        None, None, "MISSING_INFO", None, None, "QP2",
    ),
    (
        "EXT-GAS", "Extinção automática por gás", SystemType.OTHER, 1,
        None, None, "MISSING_INFO", None, None, "Sala de servidores",
    ),
]

SYSTEM_NAMES = {
    SystemType.EXTINGUISHER: "Extintores",
    SystemType.HOSE_REEL_RIA: "Carretéis de incêndio",
    SystemType.SADI: "Sistema de deteção de incêndio",
    SystemType.TECHNICAL_INSTALLATION: "Instalações técnicas e portas corta-fogo",
    SystemType.OTHER: "Outros meios SCIE",
}
STATUS_BY_CODE = {
    "OK": EquipmentStatus.OK,
    "DUE_SOON": EquipmentStatus.WARNING,
    "CRITICAL": EquipmentStatus.CRITICAL,
    "MISSING_INFO": EquipmentStatus.OK,
}


def seed_scie_map_demo() -> None:
    """Cria edifício, pisos, meios e planos ilustrativos de forma repetível."""
    init_db()
    db = SessionLocal()
    try:
        entity = db.scalar(select(Entity).where(Entity.tax_id == "509999000"))
        if not entity:
            entity = Entity(name="Centro Oftalmológico de Bragança (exemplo)", tax_id="509999000")
            db.add(entity)
            db.flush()

        building = db.scalar(
            select(Building).where(Building.entity_id == entity.id, Building.code == "COB-MAP-01")
        )
        if not building:
            building = Building(
                entity_id=entity.id,
                code="COB-MAP-01",
                name="Edifício comercial (exemplo)",
                risk_category="2.ª Categoria",
            )
            db.add(building)
            db.flush()

        floors: dict[int, Floor] = {}
        for level, plan_url in ((1, "/static/maps/piso-1.png"), (2, "/static/maps/piso-2.png")):
            floor = db.scalar(
                select(Floor).where(Floor.building_id == building.id, Floor.level_number == level)
            )
            if not floor:
                floor = Floor(
                    building_id=building.id,
                    name=f"Piso {level}",
                    level_number=level,
                    elevation_meters=(level - 1) * 3.2,
                )
                db.add(floor)
                db.flush()
            floor.plan_2d_url = plan_url
            floor.plan_2d_width = 28
            floor.plan_2d_height = 26
            floors[level] = floor

        systems: dict[SystemType, SafetySystem] = {}
        operations: dict[SystemType, MaintenanceOperation] = {}
        for system_type, name in SYSTEM_NAMES.items():
            system = db.scalar(
                select(SafetySystem).where(
                    SafetySystem.building_id == building.id,
                    SafetySystem.system_type == system_type,
                )
            )
            if not system:
                system = SafetySystem(
                    building_id=building.id,
                    system_type=system_type,
                    name=name,
                )
                db.add(system)
                db.flush()
            systems[system_type] = system

            operation = db.scalar(
                select(MaintenanceOperation).where(
                    MaintenanceOperation.system_type == system_type,
                    MaintenanceOperation.name == "Manutenção preventiva de demonstração",
                )
            )
            if not operation:
                operation = MaintenanceOperation(
                    system_type=system_type,
                    name="Manutenção preventiva de demonstração",
                    default_periodicity_days=365,
                    technical_reference="Dado ilustrativo do mapa anexado",
                    is_mandatory=False,
                )
                db.add(operation)
                db.flush()
            operations[system_type] = operation

        for (
            code,
            name,
            system_type,
            level,
            x,
            y,
            state,
            last_date,
            due_date,
            location,
        ) in EQUIPMENT_ROWS:
            equipment = db.scalar(
                select(Equipment).where(
                    Equipment.building_id == building.id,
                    Equipment.asset_code == code,
                )
            )
            if not equipment:
                equipment = Equipment(
                    building_id=building.id,
                    system_id=systems[system_type].id,
                    asset_code=code,
                    equipment_type=name,
                )
                db.add(equipment)
                db.flush()

            equipment.system_id = systems[system_type].id
            equipment.floor_id = floors[level].id
            equipment.equipment_type = name
            equipment.location_description = location
            equipment.pos_2d_x = x
            equipment.pos_2d_y = y
            equipment.status = STATUS_BY_CODE[state]
            equipment.last_maintenance_date = date.fromisoformat(last_date) if last_date else None
            equipment.next_maintenance_date = date.fromisoformat(due_date) if due_date else None

            plan = db.scalar(
                select(EquipmentMaintenancePlan).where(
                    EquipmentMaintenancePlan.equipment_id == equipment.id,
                    EquipmentMaintenancePlan.operation_id == operations[system_type].id,
                )
            )
            if not plan:
                plan = EquipmentMaintenancePlan(
                    equipment_id=equipment.id,
                    operation_id=operations[system_type].id,
                    alert_days_before=[60, 30, 15, 7, 0],
                )
                db.add(plan)
            plan.next_due_date = date.fromisoformat(due_date) if due_date else None
            plan.status = _plan_status(plan.next_due_date)

            if state == "CRITICAL":
                record_number = f"RS3-DEMO-{code}"
                record = db.scalar(
                    select(SafetyRecord).where(
                        SafetyRecord.building_id == building.id,
                        SafetyRecord.record_number == record_number,
                    )
                )
                if not record:
                    record = SafetyRecord(
                        entity_id=entity.id,
                        building_id=building.id,
                        floor_id=floors[level].id,
                        rs_group=RSGroup.RS3,
                        record_number=record_number,
                        title=f"Anomalia de demonstração · {code}",
                        occurred_at=datetime.now(timezone.utc),
                        status=RecordStatus.OPEN,
                    )
                    db.add(record)
                    db.flush()
                anomaly = db.scalar(
                    select(Anomaly).where(Anomaly.safety_record_id == record.id)
                )
                if not anomaly:
                    db.add(
                        Anomaly(
                            safety_record_id=record.id,
                            equipment_id=equipment.id,
                            severity=AnomalySeverity.MEDIUM,
                            detected_at=record.occurred_at,
                        )
                    )

        db.commit()
        print(f"Planta de demonstração pronta: /plantas · {len(EQUIPMENT_ROWS)} equipamentos")
    finally:
        db.close()


def _plan_status(due_date: date | None) -> PlanStatus:
    if due_date is None:
        return PlanStatus.MISSING_INFO
    if due_date < date.today():
        return PlanStatus.OVERDUE
    if due_date <= date.today() + timedelta(days=60):
        return PlanStatus.DUE_SOON
    return PlanStatus.UP_TO_DATE


if __name__ == "__main__":
    seed_scie_map_demo()
