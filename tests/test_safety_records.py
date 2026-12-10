"""Testes dos endpoints de Ocorrências (RS 7) e Manutenções realizadas (RS 5)."""

from datetime import date, timedelta
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.alerts.models import Alert
from app.modules.documents.models import Document, DocumentType, ExtractionStatus
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.organizations.models import Building, Entity, Floor, Zone
from app.modules.safety_records.models import (
    Anomaly,
    EquipmentDocument,
    MaintenanceIntervention,
    RecordLinkType,
    RecordStatus,
    RSGroup,
    SafetyRecord,
    SafetyRecordDocument,
    SafetyRecordLink,
)


def _seed_building_and_equipments(db: Session) -> tuple[Building, Equipment, Equipment]:
    entity = Entity(name="Hospital Teste", tax_id="501234567")
    db.add(entity)
    db.flush()

    building = Building(entity_id=entity.id, code="ED-01", name="Edifício Principal")
    db.add(building)
    db.flush()

    floor = Floor(building_id=building.id, name="Piso 1", level_number=1)
    db.add(floor)
    db.flush()

    zone = Zone(building_id=building.id, floor_id=floor.id, name="Corredor Norte", code="CN")
    system = SafetySystem(
        building_id=building.id,
        system_type=SystemType.EXTINGUISHER,
        name="Extintores Portáteis",
    )
    db.add_all([zone, system])
    db.flush()

    eq1 = Equipment(
        building_id=building.id,
        system_id=system.id,
        floor_id=floor.id,
        zone_id=zone.id,
        asset_code="EXT-010",
        equipment_type="Extintor Pó ABC 6kg",
        status=EquipmentStatus.OK,
        location_description="Junto à copa",
    )
    eq2 = Equipment(
        building_id=building.id,
        system_id=system.id,
        floor_id=floor.id,
        zone_id=zone.id,
        asset_code="EXT-011",
        equipment_type="Extintor CO2 5kg",
        status=EquipmentStatus.OK,
        location_description="Quadro elétrico",
    )
    db.add_all([eq1, eq2])
    db.commit()
    db.refresh(eq1)
    db.refresh(eq2)
    return building, eq1, eq2


def _seed_mandatory_docs(db: Session, building: Building) -> tuple[Document, Document]:
    tech_doc = Document(
        entity_id=building.entity_id,
        building_id=building.id,
        document_type=DocumentType.TECHNICAL_REPORT,
        document_reference="LAUDO-2026-50",
        title="Laudo Técnico Preventivo",
        file_name="laudo.pdf",
        file_path="uploads/documents/laudo.pdf",
        mime_type="application/pdf",
        file_size_bytes=1234,
        sha256_hash="a" * 64,
        issued_at=date(2026, 12, 1),
        extraction_status=ExtractionStatus.NOT_APPLICABLE,
    )
    term_doc = Document(
        entity_id=building.entity_id,
        building_id=building.id,
        document_type=DocumentType.RESPONSIBILITY_TERM,
        document_reference="TR-2026-50",
        title="Termo de Responsabilidade",
        file_name="termo.pdf",
        file_path="uploads/documents/termo.pdf",
        mime_type="application/pdf",
        file_size_bytes=987,
        sha256_hash="b" * 64,
        issued_at=date(2026, 12, 1),
        extraction_status=ExtractionStatus.NOT_APPLICABLE,
    )
    db.add_all([tech_doc, term_doc])
    db.commit()
    db.refresh(tech_doc)
    db.refresh(term_doc)
    return tech_doc, term_doc


def test_create_rs7_occurrence_without_affected_equipments(
    client: TestClient, db_session: Session
) -> None:
    _seed_building_and_equipments(db_session)

    resp = client.post(
        "/api/v1/safety-records/occurrences",
        json={
            "title": "Falso alarme na receção",
            "description": "Detetor acionado por vapor durante limpeza.",
            "location_text": "Piso 0 · Receção",
            "preventive_measures": "Proteger detetores durante higienização a vapor.",
            "corrective_actions": "Verificação visual e rearme da central.",
            "affected_equipments": [],
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["rs_group"] == "RS7"
    assert body["record_number"].startswith("RS7-")
    assert body["generated_anomalies"] == []

    # Verifica presença no endpoint de relatório oficial
    report_resp = client.get("/api/v1/dashboard/report-data")
    assert report_resp.status_code == 200
    rs7_rows = report_resp.json()["records_by_group"]["RS7"]
    assert len(rs7_rows) == 1
    assert rs7_rows[0]["details"]["preventive_measures"] == "Proteger detetores durante higienização a vapor."
    assert rs7_rows[0]["details"]["corrective_actions"] == "Verificação visual e rearme da central."


def test_create_rs7_occurrence_with_multiple_damaged_and_used_equipments(
    client: TestClient, db_session: Session
) -> None:
    _, eq1, eq2 = _seed_building_and_equipments(db_session)

    resp = client.post(
        "/api/v1/safety-records/occurrences",
        json={
            "title": "Princípio de incêndio na copa",
            "description": "Pequeno foco controlado com extintores locais.",
            "location_text": "Piso 1 · Copa",
            "affected_equipments": [
                {"equipment_id": str(eq1.id), "reason": "USED", "severity": "HIGH"},
                {"equipment_id": str(eq2.id), "reason": "DAMAGED", "severity": "CRITICAL"},
            ],
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["rs_group"] == "RS7"
    assert len(body["generated_anomalies"]) == 2
    codes = {item["asset_code"] for item in body["generated_anomalies"]}
    assert codes == {"EXT-010", "EXT-011"}

    # Confirma registos RS 3, anomalias, encadeamento RS3->RS7 e alertas no banco
    rs3_records = db_session.scalars(
        select(SafetyRecord).where(SafetyRecord.rs_group == RSGroup.RS3)
    ).all()
    assert len(rs3_records) == 2

    anomalies = db_session.scalars(select(Anomaly)).all()
    assert len(anomalies) == 2

    links = db_session.scalars(select(SafetyRecordLink)).all()
    assert len(links) == 2
    assert all(link.relation_type == RecordLinkType.ORIGINATED_FROM for link in links)

    alerts = db_session.scalars(select(Alert)).all()
    assert len(alerts) == 2

    db_session.refresh(eq1)
    db_session.refresh(eq2)
    assert eq1.status == EquipmentStatus.CRITICAL
    assert eq2.status == EquipmentStatus.CRITICAL


def test_create_standalone_rs5_preventive_maintenance_with_mandatory_docs(
    client: TestClient, db_session: Session
) -> None:
    building, eq1, eq2 = _seed_building_and_equipments(db_session)
    tech_doc, term_doc = _seed_mandatory_docs(db_session, building)

    performed_at = date(2026, 12, 1)
    next_date = date(2027, 12, 1)
    resp = client.post(
        "/api/v1/safety-records/maintenances",
        json={
            "maintenance_type": "PREVENTIVE",
            "equipment_ids": [str(eq1.id), str(eq2.id)],
            "performed_at": performed_at.isoformat(),
            "provider_name": "SegurFogo Lda",
            "work_description": "Verificação anual preventiva e selagem de extintores.",
            "report_reference": "LAUDO-2026-50",
            "materials": "2 lacres de segurança",
            "observations": "Equipamentos em total conformidade.",
            "next_recommended_date": next_date.isoformat(),
            "technical_report_document_id": str(tech_doc.id),
            "responsibility_term_document_id": str(term_doc.id),
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["rs_group"] == "RS5"
    assert body["record_number"].startswith("RS5-")
    assert body["maintenance_type"] == "PREVENTIVE"
    assert body["status"] == RecordStatus.VALIDATED.value
    assert body["equipment_codes"] == ["EXT-010", "EXT-011"]

    interventions = db_session.scalars(select(MaintenanceIntervention)).all()
    assert len(interventions) == 2
    assert all(iv.is_validated for iv in interventions)

    db_session.refresh(eq1)
    db_session.refresh(eq2)
    assert eq1.last_maintenance_date == performed_at
    assert eq1.next_maintenance_date == next_date
    assert eq2.last_maintenance_date == performed_at
    assert eq2.next_maintenance_date == next_date

    # 2 documentos ligados ao RS5 e a cada um dos 2 equipamentos (4 links em equipment_documents)
    record_docs = db_session.scalars(select(SafetyRecordDocument)).all()
    assert len(record_docs) == 2
    eq_docs = db_session.scalars(select(EquipmentDocument)).all()
    assert len(eq_docs) == 4


def test_create_rs5_maintenance_rejects_future_date_and_missing_doc(
    client: TestClient, db_session: Session
) -> None:
    building, eq1, _ = _seed_building_and_equipments(db_session)
    tech_doc, term_doc = _seed_mandatory_docs(db_session, building)

    future_resp = client.post(
        "/api/v1/safety-records/maintenances",
        json={
            "maintenance_type": "PREVENTIVE",
            "equipment_ids": [str(eq1.id)],
            "performed_at": (date.today() + timedelta(days=5)).isoformat(),
            "provider_name": "SegurFogo Lda",
            "work_description": "Manutenção futura inválida.",
            "technical_report_document_id": str(tech_doc.id),
            "responsibility_term_document_id": str(term_doc.id),
        },
    )
    assert future_resp.status_code == 400

    missing_doc_resp = client.post(
        "/api/v1/safety-records/maintenances",
        json={
            "maintenance_type": "PREVENTIVE",
            "equipment_ids": [str(eq1.id)],
            "performed_at": date(2026, 12, 1).isoformat(),
            "provider_name": "SegurFogo Lda",
            "work_description": "Manutenção sem termo existente.",
            "technical_report_document_id": str(tech_doc.id),
            "responsibility_term_document_id": str(uuid.uuid4()),
        },
    )
    assert missing_doc_resp.status_code == 404
