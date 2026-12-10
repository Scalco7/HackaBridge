"""Script idempotente para popular dados de demonstração e testar a página pública.

Uso:
    python -m scripts.seed_demo
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.core.database import SessionLocal, init_db
from app.modules.alerts.models import Alert, AlertStatus, AlertType
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.maintenance.models import EquipmentMaintenancePlan, MaintenanceOperation, PlanStatus
from app.modules.organizations.models import Building, Entity, ExternalCompany, Floor, Zone
from app.modules.safety_records.models import (
    InterventionResult,
    MaintenanceIntervention,
    RecordStatus,
    RSGroup,
    SafetyRecord,
)


def seed_demo_data() -> None:
    """Insere dados realistas de demonstração (se ainda não existirem) e imprime as URLs públicas."""
    init_db()
    db = SessionLocal()

    try:
        entity = db.scalar(select(Entity).where(Entity.tax_id == "509999000"))
        if not entity:
            entity = Entity(
                name="Centro Oftalmológico de Bragança",
                tax_id="509999000",
                address="Av. Sá Carneiro, Bragança",
                contact_email="seguranca@cob-demo.pt",
            )
            db.add(entity)
            db.flush()

        building = db.scalar(
            select(Building).where(Building.entity_id == entity.id, Building.code == "COB-01")
        )
        if not building:
            building = Building(
                entity_id=entity.id,
                code="COB-01",
                name="Edifício Principal",
                address="Av. Sá Carneiro, Bragança",
                risk_category="2.ª Categoria",
                safety_delegate_name="Eng. Artur Pires",
            )
            db.add(building)
            db.flush()

        floor_1 = db.scalar(
            select(Floor).where(Floor.building_id == building.id, Floor.level_number == 1)
        )
        if not floor_1:
            floor_1 = Floor(building_id=building.id, name="Piso 1", level_number=1)
            db.add(floor_1)
            db.flush()
        floor_1.plan_2d_url = "/static/maps/piso-1.png"
        floor_1.plan_2d_width = 28
        floor_1.plan_2d_height = 26

        floor_2 = db.scalar(
            select(Floor).where(Floor.building_id == building.id, Floor.level_number == 2)
        )
        if not floor_2:
            floor_2 = Floor(building_id=building.id, name="Piso 2", level_number=2)
            db.add(floor_2)
            db.flush()
        floor_2.plan_2d_url = "/static/maps/piso-2.png"
        floor_2.plan_2d_width = 28
        floor_2.plan_2d_height = 26

        zone_ped = db.scalar(
            select(Zone).where(Zone.building_id == building.id, Zone.code == "PED")
        )
        if not zone_ped:
            zone_ped = Zone(
                building_id=building.id,
                floor_id=floor_1.id,
                code="PED",
                name="Pediatria",
                zone_type="CLINICAL",
            )
            db.add(zone_ped)
            db.flush()

        zone_corr = db.scalar(
            select(Zone).where(Zone.building_id == building.id, Zone.code == "COR-N")
        )
        if not zone_corr:
            zone_corr = Zone(
                building_id=building.id,
                floor_id=floor_1.id,
                code="COR-N",
                name="Corredor Norte",
                zone_type="COMMON",
            )
            db.add(zone_corr)
            db.flush()

        company = db.scalar(select(ExternalCompany).where(ExternalCompany.tax_id == "508888111"))
        if not company:
            company = ExternalCompany(
                name="SegurFogo Manutenções Lda",
                tax_id="508888111",
                anepc_registration="ANEPC-4413",
            )
            db.add(company)
            db.flush()

        ext_sys = db.scalar(
            select(SafetySystem).where(
                SafetySystem.building_id == building.id,
                SafetySystem.system_type == SystemType.EXTINGUISHER,
            )
        )
        if not ext_sys:
            ext_sys = SafetySystem(
                building_id=building.id,
                system_type=SystemType.EXTINGUISHER,
                name="Rede de Extintores",
            )
            db.add(ext_sys)
            db.flush()

        ria_sys = db.scalar(
            select(SafetySystem).where(
                SafetySystem.building_id == building.id,
                SafetySystem.system_type == SystemType.HOSE_REEL_RIA,
            )
        )
        if not ria_sys:
            ria_sys = SafetySystem(
                building_id=building.id,
                system_type=SystemType.HOSE_REEL_RIA,
                name="Carretéis (RIA)",
            )
            db.add(ria_sys)
            db.flush()

        op_ext = db.scalar(
            select(MaintenanceOperation).where(
                MaintenanceOperation.system_type == SystemType.EXTINGUISHER,
                MaintenanceOperation.name == "Manutenção Anual",
            )
        )
        if not op_ext:
            op_ext = MaintenanceOperation(
                system_type=SystemType.EXTINGUISHER,
                name="Manutenção Anual",
                default_periodicity_days=365,
                technical_reference="NP 4413",
            )
            db.add(op_ext)
            db.flush()

        op_ria = db.scalar(
            select(MaintenanceOperation).where(
                MaintenanceOperation.system_type == SystemType.HOSE_REEL_RIA,
                MaintenanceOperation.name == "Ensaio de Pressão da Mangueira",
            )
        )
        if not op_ria:
            op_ria = MaintenanceOperation(
                system_type=SystemType.HOSE_REEL_RIA,
                name="Ensaio de Pressão da Mangueira",
                default_periodicity_days=1825,
                technical_reference="NP EN 671-3",
            )
            db.add(op_ria)
            db.flush()

        # Equipamento 1: Extintor em dia (OK)
        extintor = db.scalar(select(Equipment).where(Equipment.qr_code == "QR-EXT-101"))
        if not extintor:
            extintor = Equipment(
                building_id=building.id,
                system_id=ext_sys.id,
                floor_id=floor_1.id,
                zone_id=zone_ped.id,
                asset_code="EXT-101",
                serial_number="SN-2026-101",
                qr_code="QR-EXT-101",
                equipment_type="Extintor Pó ABC 6kg",
                brand="ExtinPro",
                model="ABC-6",
                specs={"agent": "ABC", "capacity_kg": 6},
                installation_date=date(2024, 6, 10),
                last_maintenance_date=date(2026, 6, 10),
                next_maintenance_date=date(2027, 6, 10),
                status=EquipmentStatus.OK,
                location_description="Junto à porta de emergência da ala de Pediatria",
                pos_2d_x=0.35,
                pos_2d_y=0.52,
            )
            db.add(extintor)
            db.flush()

            db.add(
                EquipmentMaintenancePlan(
                    equipment_id=extintor.id,
                    operation_id=op_ext.id,
                    next_due_date=date(2027, 6, 10),
                    status=PlanStatus.UP_TO_DATE,
                )
            )

            rs5 = SafetyRecord(
                entity_id=entity.id,
                building_id=building.id,
                floor_id=floor_1.id,
                zone_id=zone_ped.id,
                rs_group=RSGroup.RS5,
                record_number="RS5-2026-0001",
                report_reference="LAUDO-2026-101",
                title="Manutenção preventiva anual e verificação de carga",
                occurred_at=datetime(2026, 6, 10, 10, 30, tzinfo=timezone.utc),
                external_company_id=company.id,
                intervener_name="João Silva",
                intervener_role="Técnico Certificado NP 4413",
                cost=Decimal("42.00"),
                status=RecordStatus.VALIDATED,
            )
            db.add(rs5)
            db.flush()

            db.add(
                MaintenanceIntervention(
                    safety_record_id=rs5.id,
                    equipment_id=extintor.id,
                    operation_id=op_ext.id,
                    result=InterventionResult.APPROVED,
                    is_validated=True,
                )
            )

        # Equipamento 2: Carretel RIA com manutenção próxima (WARNING)
        carretel = db.scalar(select(Equipment).where(Equipment.qr_code == "QR-RIA-201"))
        if not carretel:
            carretel = Equipment(
                building_id=building.id,
                system_id=ria_sys.id,
                floor_id=floor_1.id,
                zone_id=zone_corr.id,
                asset_code="RIA-201",
                serial_number="SN-2022-201",
                qr_code="QR-RIA-201",
                equipment_type="Carretel de Incêndio Armado (RIA) 25mm",
                brand="HidroSafe",
                model="RIA-25M",
                installation_date=date(2022, 1, 15),
                last_maintenance_date=date(2026, 1, 15),
                next_maintenance_date=date(2027, 1, 15),
                status=EquipmentStatus.WARNING,
                location_description="Corredor Norte, ao lado dos elevadores",
                pos_2d_x=0.72,
                pos_2d_y=0.28,
            )
            db.add(carretel)
            db.flush()

            db.add(
                EquipmentMaintenancePlan(
                    equipment_id=carretel.id,
                    operation_id=op_ria.id,
                    next_due_date=date(2027, 1, 15),
                    status=PlanStatus.DUE_SOON,
                )
            )

        # Notificações de teste no sino do header (apenas se ainda não houver alertas)
        alerts_count = db.scalar(select(func.count()).select_from(Alert)) or 0
        if alerts_count == 0:
            now = datetime.now(timezone.utc)
            db.add_all(
                [
                    Alert(
                        entity_id=entity.id,
                        building_id=building.id,
                        equipment_id=extintor.id,
                        alert_type=AlertType.CRITICAL_ANOMALY,
                        status=AlertStatus.ACTIVE,
                        message="Nova anomalia reportada no EXT-101 — verificar integridade do lacre.",
                        triggered_at=now - timedelta(minutes=15),
                    ),
                    Alert(
                        entity_id=entity.id,
                        building_id=building.id,
                        equipment_id=carretel.id,
                        alert_type=AlertType.MAINTENANCE_DUE_60D,
                        status=AlertStatus.ACTIVE,
                        message="Ensaio de pressão do carretel RIA-201 vence em menos de 2 meses — agendar manutenção.",
                        triggered_at=now - timedelta(hours=4),
                    ),
                    Alert(
                        entity_id=entity.id,
                        building_id=building.id,
                        equipment_id=extintor.id,
                        alert_type=AlertType.MISSING_INFO,
                        status=AlertStatus.ACTIVE,
                        message="Falta anexar o termo de responsabilidade da última recarga de extintores.",
                        triggered_at=now - timedelta(days=1),
                    ),
                ]
            )

        db.commit()

        print("\n=== Dados de demonstração prontos! ===")
        print(f"1. Extintor (Em dia):            http://127.0.0.1:8000/p/equipment/{extintor.qr_code}")
        print(f"   (ou via token UUID):          http://127.0.0.1:8000/p/equipment/{extintor.public_token}")
        print(f"   (API JSON):                   http://127.0.0.1:8000/api/v1/equipments/public/{extintor.qr_code}")
        print(f"2. Carretel RIA (A vencer):      http://127.0.0.1:8000/p/equipment/{carretel.qr_code}")
        print("======================================\n")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_data()
