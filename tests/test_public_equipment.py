"""Testes da página pública do equipamento (API JSON, HTML e reporte anônimo RS 3)."""

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.documents.models import Document, DocumentType
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.maintenance.models import EquipmentMaintenancePlan, MaintenanceOperation, PlanStatus
from app.modules.organizations.models import Building, Entity, ExternalCompany, Floor, Zone
from app.modules.safety_records.models import (
    InterventionResult,
    MaintenanceIntervention,
    RecordStatus,
    RSGroup,
    SafetyRecord,
    SafetyRecordDocument,
)
from app.modules.users.models import User, UserRole


def _seed_equipment(db_session: Session, *, is_public_visible: bool = True) -> Equipment:
    entity = Entity(name="Centro Oftalmológico de Bragança", tax_id="509999111")
    db_session.add(entity)
    db_session.flush()

    building = Building(entity_id=entity.id, code="COB-01", name="Edifício Principal")
    db_session.add(building)
    db_session.flush()

    floor = Floor(building_id=building.id, name="Piso 1", level_number=1)
    db_session.add(floor)
    db_session.flush()

    zone = Zone(building_id=building.id, floor_id=floor.id, code="PED", name="Pediatria")
    db_session.add(zone)
    db_session.flush()

    system = SafetySystem(
        building_id=building.id,
        system_type=SystemType.EXTINGUISHER,
        name="Rede de Extintores",
    )
    company = ExternalCompany(name="SegurFogo Lda", phone="999000111", email="privado@segurfogo.pt")
    db_session.add_all([system, company])
    db_session.flush()

    equipment = Equipment(
        building_id=building.id,
        system_id=system.id,
        floor_id=floor.id,
        zone_id=zone.id,
        asset_code="EXT-104",
        serial_number="SN-2026-104",
        qr_code="QR-EXT-104",
        is_public_visible=is_public_visible,
        equipment_type="Extintor Pó ABC 6kg",
        brand="ExtinPro",
        model="ABC-6",
        status=EquipmentStatus.OK,
        last_maintenance_date=date(2026, 6, 10),
        next_maintenance_date=date(2027, 6, 10),
        location_description="Corredor da Pediatria, junto à porta de emergência",
    )
    db_session.add(equipment)
    db_session.flush()

    operation = MaintenanceOperation(
        system_type=SystemType.EXTINGUISHER,
        name="Manutenção Anual",
        default_periodicity_days=365,
        technical_reference="NP 4413",
    )
    db_session.add(operation)
    db_session.flush()

    db_session.add(
        EquipmentMaintenancePlan(
            equipment_id=equipment.id,
            operation_id=operation.id,
            next_due_date=date(2027, 6, 10),
            status=PlanStatus.UP_TO_DATE,
        )
    )

    rs5 = SafetyRecord(
        entity_id=entity.id,
        building_id=building.id,
        floor_id=floor.id,
        zone_id=zone.id,
        rs_group=RSGroup.RS5,
        record_number="RS5-2026-0010",
        title="Manutenção preventiva anual e recarga",
        occurred_at=datetime(2026, 6, 10, 10, 0, tzinfo=timezone.utc),
        external_company_id=company.id,
        cost=Decimal("125.50"),  # Dado sensível: NÃO deve aparecer na página pública!
        status=RecordStatus.VALIDATED,
    )
    db_session.add(rs5)
    db_session.flush()

    db_session.add(
        MaintenanceIntervention(
            safety_record_id=rs5.id,
            equipment_id=equipment.id,
            operation_id=operation.id,
            result=InterventionResult.APPROVED,
            is_validated=True,
        )
    )
    db_session.commit()
    db_session.refresh(equipment)
    return equipment


def test_public_equipment_json_and_qr_lookup(client: TestClient, db_session: Session) -> None:
    equipment = _seed_equipment(db_session)

    # Busca por public_token (UUID)
    resp = client.get(f"/api/v1/equipments/public/{equipment.public_token}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["asset_code"] == "EXT-104"
    assert data["building_name"] == "Edifício Principal"
    assert data["floor_name"] == "Piso 1"
    assert data["zone_name"] == "Pediatria"
    assert data["status_label"] == "Em dia"
    assert len(data["upcoming_plans"]) == 1
    assert len(data["recent_maintenances"]) == 1
    assert data["recent_maintenances"][0]["company_name"] == "SegurFogo Lda"
    # Confirma que dados sensíveis (custo, telefone privado) não vazam no payload público
    assert "cost" not in data["recent_maintenances"][0]
    assert "125.50" not in resp.text
    assert "privado@segurfogo.pt" not in resp.text

    # Busca também funciona pelo código QR
    qr_resp = client.get("/api/v1/equipments/public/QR-EXT-104")
    assert qr_resp.status_code == 200
    assert qr_resp.json()["asset_code"] == "EXT-104"


def test_public_equipment_html_page(client: TestClient, db_session: Session) -> None:
    equipment = _seed_equipment(db_session)

    resp = client.get(f"/p/equipment/{equipment.public_token}")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "MODELLAME" in resp.text
    assert "EXT-104" in resp.text
    assert "Em dia" in resp.text
    assert "Pediatria" in resp.text
    assert "Manutenção preventiva anual e recarga" in resp.text

    not_found = client.get("/p/equipment/codigo-inexistente")
    assert not_found.status_code == 404
    assert "Equipamento não encontrado" in not_found.text


def test_hidden_equipment_returns_404(client: TestClient, db_session: Session) -> None:
    equipment = _seed_equipment(db_session, is_public_visible=False)

    assert client.get(f"/api/v1/equipments/public/{equipment.public_token}").status_code == 404
    assert client.get(f"/p/equipment/{equipment.public_token}").status_code == 404


def test_public_guest_anomaly_report_creates_rs3(client: TestClient, db_session: Session) -> None:
    equipment = _seed_equipment(db_session)

    report_resp = client.post(
        f"/api/v1/equipments/public/{equipment.public_token}/report",
        json={
            "title": "O lacre do extintor está rompido",
            "description": "Encontrado sem lacre durante passagem pelo corredor.",
            "severity": "HIGH",
            "reporter_name": "Visitante",
        },
    )
    assert report_resp.status_code == 201
    body = report_resp.json()
    assert body["record_number"].startswith("RS3-")
    assert body["status"] == "OPEN"

    # A consulta pública agora reflete 1 ocorrência em acompanhamento
    public_resp = client.get(f"/api/v1/equipments/public/{equipment.public_token}")
    assert public_resp.status_code == 200
    assert public_resp.json()["open_anomalies_count"] == 1


def test_field_report_flow_guest_without_photo(client: TestClient, db_session: Session) -> None:
    equipment = _seed_equipment(db_session)

    # Passo 1: tela pergunta se é funcionário ou visitante
    identify_resp = client.get(f"/p/equipment/{equipment.public_token}/report")
    assert identify_resp.status_code == 200
    assert "Você é funcionário deste local?" in identify_resp.text

    # Visitante vai direto para o formulário simples (foto opcional + descrição)
    form_resp = client.get(f"/p/equipment/{equipment.public_token}/report/form")
    assert form_resp.status_code == 200
    assert "Visitante" in form_resp.text

    submit_resp = client.post(
        f"/p/equipment/{equipment.public_token}/report/form",
        data={
            "reporter_type": "guest",
            "employee_email": "",
            "description": "Extintor sem lacre e fora do suporte.",
        },
    )
    assert submit_resp.status_code == 201
    assert "Registo enviado" in submit_resp.text
    assert "RS3-" in submit_resp.text

    rs3 = db_session.scalar(select(SafetyRecord).where(SafetyRecord.rs_group == RSGroup.RS3))
    assert rs3 is not None
    assert rs3.is_guest_report is True
    assert rs3.description == "Extintor sem lacre e fora do suporte."


def test_field_report_flow_employee_with_photo(
    client: TestClient, db_session: Session, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    equipment = _seed_equipment(db_session)

    building = db_session.get(Building, equipment.building_id)
    assert building is not None
    employee = User(
        entity_id=building.entity_id,
        building_id=building.id,
        name="Ana Enfermeira",
        email="ana@cob.pt",
        password_hash="hashed",
        role=UserRole.EMPLOYEE,
    )
    db_session.add(employee)
    db_session.commit()

    # Passo 2 (Funcionário): envia e-mail institucional e redireciona para o formulário
    email_resp = client.post(
        f"/p/equipment/{equipment.public_token}/report/employee",
        data={"email": "ana@cob.pt"},
        follow_redirects=False,
    )
    assert email_resp.status_code == 303
    assert "reporter_type=employee" in email_resp.headers["location"]
    assert "email=ana%40cob.pt" in email_resp.headers["location"]

    # Passo 3: submete descrição + foto
    fake_png = b"\x89PNG\r\n\x1a\nfake-image-bytes"
    submit_resp = client.post(
        f"/p/equipment/{equipment.public_token}/report/form",
        data={
            "reporter_type": "employee",
            "employee_email": "ana@cob.pt",
            "description": "Manômetro no vermelho no corredor da pediatria.",
        },
        files={"photo": ("extintor.png", fake_png, "image/png")},
    )
    assert submit_resp.status_code == 201
    assert "Registo enviado" in submit_resp.text

    rs3 = db_session.scalar(select(SafetyRecord).where(SafetyRecord.rs_group == RSGroup.RS3))
    assert rs3 is not None
    assert rs3.is_guest_report is False
    assert rs3.created_by_user_id == employee.id
    assert rs3.reporter_name == "Ana Enfermeira"
    assert rs3.reporter_contact == "ana@cob.pt"

    doc = db_session.scalar(select(Document).where(Document.document_type == DocumentType.PHOTO_EVIDENCE))
    assert doc is not None
    assert doc.file_name == "extintor.png"
    assert doc.file_path.startswith("anomalies/")
    assert (tmp_path / doc.file_path).exists()

    # Download da foto de evidência (attachment e inline)
    dl_resp = client.get(f"/api/v1/documents/{doc.id}/download")
    assert dl_resp.status_code == 200
    assert dl_resp.content == fake_png
    assert "attachment" in dl_resp.headers["content-disposition"]

    inline_resp = client.get(f"/api/v1/documents/{doc.id}/download?inline=true")
    assert inline_resp.status_code == 200
    assert inline_resp.content == fake_png
    assert "inline" in inline_resp.headers["content-disposition"]

    link = db_session.scalar(
        select(SafetyRecordDocument).where(
            SafetyRecordDocument.safety_record_id == rs3.id,
            SafetyRecordDocument.document_id == doc.id,
        )
    )
    assert link is not None
