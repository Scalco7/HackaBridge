"""Testes de integridade do modelo de dados (UUID, ID real, 2D/3D, RS 3 -> RS 5, N:M documentos)."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.database import Base
from app.modules.alerts.models import Alert, AlertType, AuditLog
from app.modules.documents.models import Document, DocumentType, ExtractionStatus
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.maintenance.models import EquipmentMaintenancePlan, MaintenanceOperation, PlanStatus
from app.modules.organizations.models import Building, Entity, ExternalCompany, Floor, Zone
from app.modules.safety_records.models import (
    Anomaly,
    AnomalySeverity,
    DocumentRole,
    EquipmentDocument,
    InterventionResult,
    MaintenanceIntervention,
    RecordLinkType,
    RecordStatus,
    RSGroup,
    SafetyRecord,
    SafetyRecordDocument,
    SafetyRecordLink,
)
from app.modules.users.models import User, UserRole


def test_all_domain_tables_registered() -> None:
    expected_tables = {
        "entities",
        "buildings",
        "floors",
        "zones",
        "external_companies",
        "users",
        "safety_systems",
        "equipments",
        "maintenance_operations",
        "equipment_maintenance_plans",
        "documents",
        "safety_records",
        "safety_record_links",
        "anomalies",
        "maintenance_interventions",
        "safety_record_documents",
        "equipment_documents",
        "alerts",
        "audit_logs",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_full_fire_safety_workflow_persistence(db_session: Session) -> None:
    # 1. Organização + Hierarquia Espacial 2D/3D
    entity = Entity(name="Hospital Modelo", tax_id="501234567")
    db_session.add(entity)
    db_session.flush()

    building = Building(
        entity_id=entity.id,
        code="ED-01",
        name="Bloco Principal",
        model_3d_url="/static/models/bloco_principal.glb",
        model_3d_format="GLB",
    )
    db_session.add(building)
    db_session.flush()

    floor = Floor(
        building_id=building.id,
        name="Piso 2",
        level_number=2,
        plan_2d_url="/static/plans/piso_2.svg",
        plan_2d_width=1000.0,
        plan_2d_height=600.0,
    )
    db_session.add(floor)
    db_session.flush()

    zone = Zone(
        building_id=building.id,
        floor_id=floor.id,
        code="PED",
        name="Pediatria",
        zone_type="CLINICAL",
    )
    db_session.add(zone)
    db_session.flush()

    tech_user = User(
        entity_id=entity.id,
        building_id=building.id,
        name="Carlos Técnico",
        email="carlos@hospital.pt",
        password_hash="hashed",
        role=UserRole.LOCAL_TECHNICIAN,
    )
    company = ExternalCompany(name="ExtinSeg Lda", anepc_registration="ANEPC-1234")
    db_session.add_all([tech_user, company])
    db_session.flush()

    # 2. Equipamentos (Extintor com ID real + SADI Central/Detetor + 2D/3D)
    ext_sys = SafetySystem(building_id=building.id, system_type=SystemType.EXTINGUISHER, name="Extintores")
    sadi_sys = SafetySystem(building_id=building.id, system_type=SystemType.SADI, name="SADI Geral")
    db_session.add_all([ext_sys, sadi_sys])
    db_session.flush()

    extintor = Equipment(
        building_id=building.id,
        system_id=ext_sys.id,
        floor_id=floor.id,
        zone_id=zone.id,
        asset_code="EXT-201",
        serial_number="SN-998877",
        equipment_type="Extintor Pó ABC 6kg",
        specs={"agent": "ABC", "capacity_kg": 6},
        status=EquipmentStatus.OK,
        pos_2d_x=0.45,
        pos_2d_y=0.62,
        pos_3d_x=12.4,
        pos_3d_y=3.2,
        pos_3d_z=-4.1,
        model_3d_node_id="mesh_ext_201",
    )
    central_sadi = Equipment(
        building_id=building.id,
        system_id=sadi_sys.id,
        floor_id=floor.id,
        asset_code="SADI-CENTRAL-01",
        equipment_type="Central SADI",
    )
    db_session.add_all([extintor, central_sadi])
    db_session.flush()

    detetor = Equipment(
        building_id=building.id,
        system_id=sadi_sys.id,
        parent_equipment_id=central_sadi.id,
        floor_id=floor.id,
        zone_id=zone.id,
        asset_code="SADI-DET-014",
        equipment_type="Detetor Ótico de Fumo",
    )
    db_session.add(detetor)
    db_session.flush()

    # 3. Plano de manutenção configurável (alerta 60 dias antes)
    op = MaintenanceOperation(
        system_type=SystemType.EXTINGUISHER,
        name="Manutenção Anual",
        default_periodicity_days=365,
        technical_reference="NP 4413",
    )
    db_session.add(op)
    db_session.flush()

    plan = EquipmentMaintenancePlan(
        equipment_id=extintor.id,
        operation_id=op.id,
        next_due_date=date(2027, 6, 10),
        status=PlanStatus.UP_TO_DATE,
    )
    db_session.add(plan)
    db_session.flush()

    # 4. RS 3 (Anomalia reportada por Guest) -> RS 5 (Manutenção que resolve o RS 3)
    now = datetime.now(timezone.utc)
    rs3 = SafetyRecord(
        entity_id=entity.id,
        building_id=building.id,
        floor_id=floor.id,
        zone_id=zone.id,
        rs_group=RSGroup.RS3,
        record_number="RS3-2026-0001",
        title="Lacre do extintor EXT-201 rompido",
        occurred_at=now,
        is_guest_report=True,
        reporter_name="Visitante",
        status=RecordStatus.OPEN,
    )
    db_session.add(rs3)
    db_session.flush()

    anomaly = Anomaly(
        safety_record_id=rs3.id,
        equipment_id=extintor.id,
        severity=AnomalySeverity.HIGH,
        detected_at=now,
        assigned_to_user_id=tech_user.id,
        requires_external_company=True,
    )
    db_session.add(anomaly)

    rs5 = SafetyRecord(
        entity_id=entity.id,
        building_id=building.id,
        floor_id=floor.id,
        zone_id=zone.id,
        rs_group=RSGroup.RS5,
        record_number="RS5-2026-0001",
        report_reference="LAUDO-2026-99",
        title="Recarga e selagem do extintor EXT-201",
        occurred_at=now,
        external_company_id=company.id,
        intervener_name="João Silva",
        intervener_role="Técnico Certificado",
        cost=Decimal("45.00"),
        status=RecordStatus.VALIDATED,
    )
    db_session.add(rs5)
    db_session.flush()

    link = SafetyRecordLink(
        source_record_id=rs5.id,
        target_record_id=rs3.id,
        relation_type=RecordLinkType.RESOLVES,
    )
    intervention = MaintenanceIntervention(
        safety_record_id=rs5.id,
        equipment_id=extintor.id,
        operation_id=op.id,
        result=InterventionResult.APPROVED,
        is_validated=True,
    )

    # 5. Um único documento (Termo de Responsabilidade) associado a vários equipamentos sem duplicação
    term_doc = Document(
        entity_id=entity.id,
        building_id=building.id,
        document_type=DocumentType.RESPONSIBILITY_TERM,
        document_reference="TR-2026-01",
        file_name="termo_responsabilidade_2026.pdf",
        file_path="uploads/termo_responsabilidade_2026.pdf",
        mime_type="application/pdf",
        issuer_company_id=company.id,
        issuer_technician_name="João Silva",
        extraction_status=ExtractionStatus.EXTRACTED,
        extracted_data={"equipments_count": 2},
    )
    db_session.add(term_doc)
    db_session.flush()

    db_session.add_all(
        [
            link,
            intervention,
            SafetyRecordDocument(
                safety_record_id=rs5.id,
                document_id=term_doc.id,
                role=DocumentRole.RESPONSIBILITY_TERM,
            ),
            EquipmentDocument(equipment_id=extintor.id, document_id=term_doc.id),
            EquipmentDocument(equipment_id=detetor.id, document_id=term_doc.id),
            Alert(
                entity_id=entity.id,
                building_id=building.id,
                equipment_id=extintor.id,
                maintenance_plan_id=plan.id,
                alert_type=AlertType.MAINTENANCE_DUE_60D,
                message="Manutenção periódica vence em 60 dias.",
            ),
            AuditLog(
                entity_id=entity.id,
                user_id=tech_user.id,
                table_name="safety_records",
                record_id=str(rs5.id),
                action="CREATE",
                new_values={"record_number": "RS5-2026-0001"},
            ),
        ]
    )
    db_session.commit()

    assert detetor.parent_equipment_id == central_sadi.id
    assert extintor.asset_code == "EXT-201"
    assert rs5.cost == Decimal("45.00")
    assert plan.alert_days_before[0] == 60
