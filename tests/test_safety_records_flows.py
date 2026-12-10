"""Testes dos fluxos principais do dashboard: RS 3 (anomalia), RS 5 (manutenção periódica) e RS 7 (ocorrência)."""

from datetime import date, datetime, timezone
import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.equipments.models import Equipment, SafetySystem, SystemType
from app.modules.organizations.models import Building, Entity

PDF_BYTES = b"%PDF-1.4\n%%EOF"


def _seed_two_equipments(db_session: Session) -> tuple[Equipment, Equipment]:
    entity = Entity(name="Centro Teste SCIE", tax_id="509111222")
    db_session.add(entity)
    db_session.flush()

    building = Building(entity_id=entity.id, code="CT-01", name="Edifício Central")
    db_session.add(building)
    db_session.flush()

    system = SafetySystem(
        building_id=building.id,
        system_type=SystemType.EXTINGUISHER,
        name="Extintores",
    )
    db_session.add(system)
    db_session.flush()

    eq1 = Equipment(
        building_id=building.id,
        system_id=system.id,
        asset_code="EXT-101",
        qr_code="QR-EXT-101",
        equipment_type="Extintor Pó ABC 6kg",
    )
    eq2 = Equipment(
        building_id=building.id,
        system_id=system.id,
        asset_code="PCF-201",
        qr_code="QR-PCF-201",
        equipment_type="Porta Corta-Fogo",
    )
    db_session.add_all([eq1, eq2])
    db_session.commit()
    db_session.refresh(eq1)
    db_session.refresh(eq2)
    return eq1, eq2


def _upload_doc(client: TestClient, doc_type: str, title: str) -> str:
    resp = client.post(
        "/api/v1/documents",
        data={
            "metadata": json.dumps(
                {
                    "title": title,
                    "document_type": doc_type,
                    "issued_at": "2026-12-09",
                    "issuer": "SegurFogo Lda",
                    "reference": "REF-2026",
                    "equipment_codes": "EXT-101, PCF-201",
                    "summary": "Intervenção anual concluída.",
                }
            )
        },
        files={"file": (f"{doc_type.lower()}.pdf", PDF_BYTES, "application/pdf")},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_dashboard_renders_three_main_action_buttons(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert 'id="actionRegisterAnomalyBtn"' in html
    assert 'id="actionPeriodicMaintBtn"' in html
    assert 'id="actionRegisterOccurrenceBtn"' in html
    assert "Registar anomalia" in html
    assert "Finalizar manutenção periódica" in html
    assert "Registar ocorrência" in html
    assert 'id="occurrenceDialog"' in html


def test_create_rs5_periodic_maintenance_persists_and_appears_in_report(
    client: TestClient,
    db_session: Session,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    eq1, eq2 = _seed_two_equipments(db_session)
    tech_doc_id = _upload_doc(client, "TECHNICAL_REPORT", "Laudo Anual")
    term_doc_id = _upload_doc(client, "RESPONSIBILITY_TERM", "Termo Anual")

    resp = client.post(
        "/api/v1/safety-records/rs5",
        json={
            "equipment_ids": [str(eq1.id), str(eq2.id)],
            "equipment_codes": [eq1.asset_code, eq2.asset_code],
            "maintenance_kind": "periodic",
            "work_description": "Manutenção periódica anual executada conforme NP 4413.",
            "performed_at": "2026-12-10",
            "provider_name": "SegurFogo Lda",
            "report_reference": "LAUDO-2026-99",
            "materials": "Lacre de segurança",
            "observations": "Tudo conforme.",
            "technical_report_document_id": tech_doc_id,
            "responsibility_term_document_id": term_doc_id,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["rs_group"] == "RS5"
    assert body["record_number"].startswith("RS5-")
    assert set(body["equipment_codes"]) == {"EXT-101", "PCF-201"}

    db_session.refresh(eq1)
    db_session.refresh(eq2)
    assert eq1.last_maintenance_date == date(2026, 12, 10)
    assert eq2.last_maintenance_date == date(2026, 12, 10)

    report = client.get("/api/v1/dashboard/report-data").json()
    rs5_list = report["records_by_group"]["RS5"]
    assert any(item["record_number"] == body["record_number"] for item in rs5_list)


def test_create_rs7_occurrence_with_multiple_equipments_and_individual_descriptions(
    client: TestClient,
    db_session: Session,
) -> None:
    eq1, eq2 = _seed_two_equipments(db_session)

    # Rejeita lista vazia de equipamentos
    invalid_resp = client.post(
        "/api/v1/safety-records/rs7",
        json={
            "title": "Princípio de incêndio na copa",
            "description": "Fumo detetado na zona técnica.",
            "equipments": [],
        },
    )
    assert invalid_resp.status_code == 422

    resp = client.post(
        "/api/v1/safety-records/rs7",
        json={
            "title": "Princípio de incêndio controlado na copa",
            "description": "Foi utilizado extintor portátil e a porta corta-fogo fechou automaticamente.",
            "occurred_at": datetime(2026, 12, 10, 14, 30, tzinfo=timezone.utc).isoformat(),
            "location_text": "Piso 1 · Copa",
            "intervener_name": "Mariana Silva",
            "observations": "Sem danos estruturais; solicitar recarga do extintor.",
            "equipments": [
                {
                    "equipment_id": str(eq1.id),
                    "description": "Descarregado parcialmente durante combate inicial ao foco.",
                },
                {
                    "equipment_id": str(eq2.id),
                    "description": "Fechou corretamente e isolou o corredor adjacente.",
                },
            ],
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["rs_group"] == "RS7"
    assert body["record_number"].startswith("RS7-")
    assert len(body["equipments"]) == 2
    assert body["equipments"][0]["asset_code"] == "EXT-101"
    assert "Descarregado parcialmente" in body["equipments"][0]["description"]
    assert body["equipments"][1]["asset_code"] == "PCF-201"
    assert "Fechou corretamente" in body["equipments"][1]["description"]

    report = client.get("/api/v1/dashboard/report-data").json()
    rs7_list = report["records_by_group"]["RS7"]
    saved = next(item for item in rs7_list if item["record_number"] == body["record_number"])
    assert len(saved["details"]["equipments"]) == 2
    assert saved["details"]["equipments"][0]["description"].startswith("Descarregado parcialmente")


def test_rs7_with_firefighters_creates_and_completes_rs8_task(
    client: TestClient,
    db_session: Session,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    eq1, _ = _seed_two_equipments(db_session)

    occ_resp = client.post(
        "/api/v1/safety-records/rs7",
        json={
            "title": "Fumo intenso na sala técnica",
            "description": "Bombeiros acionados para verificação e ventilação.",
            "location_text": "Piso 1 · Sala Técnica",
            "firefighters_called": True,
            "equipments": [
                {
                    "equipment_id": str(eq1.id),
                    "description": "Utilizado preventivamente durante a ocorrência.",
                }
            ],
        },
    )
    assert occ_resp.status_code == 201, occ_resp.text
    occ_body = occ_resp.json()
    assert occ_body["firefighters_called"] is True
    assert occ_body["firefighter_task_id"] is not None
    assert occ_body["firefighter_task_record_number"].startswith("RS8-")

    # Tarefa aparece pendente na lista de tarefas dos bombeiros
    tasks_resp = client.get("/api/v1/safety-records/firefighter-tasks")
    assert tasks_resp.status_code == 200
    tasks = tasks_resp.json()
    assert len(tasks) == 1
    assert tasks[0]["id"] == occ_body["firefighter_task_id"]

    # Faz upload do relatório dos bombeiros e conclui a tarefa RS 8
    ff_doc_id = _upload_doc(client, "FIREFIGHTER_REPORT", "Relatório Bombeiros Voluntários")
    complete_resp = client.post(
        f"/api/v1/safety-records/rs8/{occ_body['firefighter_task_id']}/complete",
        json={
            "firefighter_report_document_id": ff_doc_id,
            "report_reference": "BVB-2026-099",
            "observations": "Relatório arquivado conforme exigência legal.",
        },
    )
    assert complete_resp.status_code == 200, complete_resp.text
    assert complete_resp.json()["rs_group"] == "RS8"
    assert complete_resp.json()["status"] == "VALIDATED"

    # Não deve mais constar como pendente
    tasks_after = client.get("/api/v1/safety-records/firefighter-tasks").json()
    assert tasks_after == []

    # Consta no relatório oficial RS 8
    report = client.get("/api/v1/dashboard/report-data").json()
    rs8_list = report["records_by_group"]["RS8"]
    assert any(item["report_reference"] == "BVB-2026-099" for item in rs8_list)


def test_user_facing_pages_omit_rs_jargon_and_include_firefighters_checkbox(
    client: TestClient,
) -> None:
    dash_html = client.get("/").text
    assert 'id="occurrenceFirefightersCalled"' in dash_html
    assert 'id="firefighterReportDialog"' in dash_html
    assert "RS 3" not in dash_html
    assert "RS 5" not in dash_html
    assert "RS 7" not in dash_html
    assert "RS 8" not in dash_html

    hist_html = client.get("/historico").text
    assert "RS 3" not in hist_html
    assert "RS 5" not in hist_html
    assert "RS 1–RS 10" not in hist_html


def test_guest_anomaly_report_appears_on_dashboard_and_closes_on_rs5_resolution(
    client: TestClient,
    db_session: Session,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    eq1, _ = _seed_two_equipments(db_session)

    # 1. Visitante/anónimo reporta anomalia via página pública QR Code
    guest_resp = client.post(
        f"/p/equipment/{eq1.qr_code}/report/form",
        data={
            "reporter_type": "guest",
            "description": "Extintor sem lacre e manómetro no vermelho.",
        },
    )
    assert guest_resp.status_code == 201

    # 2. Ticket aparece imediatamente em /api/v1/dashboard/data -> incidents
    dash_before = client.get("/api/v1/dashboard/data").json()
    matching = [item for item in dash_before["incidents"] if item["id"] == eq1.asset_code]
    assert len(matching) == 1
    assert "Extintor sem lacre" in matching[0]["description"]

    # 3. Gestor trata o ticket registando manutenção corretiva (RS 5) com documentos obrigatórios
    tech_doc_id = _upload_doc(client, "TECHNICAL_REPORT", "Laudo Recarga EXT-101")
    term_doc_id = _upload_doc(client, "RESPONSIBILITY_TERM", "Termo Recarga EXT-101")
    resolve_resp = client.post(
        "/api/v1/safety-records/rs5",
        json={
            "equipment_codes": [eq1.asset_code],
            "maintenance_kind": "corrective",
            "work_description": "Extintor recarregado e selado conforme NP 4413.",
            "performed_at": "2026-12-10",
            "provider_name": "SegurFogo Manutenções, Lda.",
            "technical_report_document_id": tech_doc_id,
            "responsibility_term_document_id": term_doc_id,
        },
    )
    assert resolve_resp.status_code == 201, resolve_resp.text

    # 4. Ticket desaparece de incidents e equipamento volta a estar em dia (OK)
    dash_after = client.get("/api/v1/dashboard/data").json()
    assert not any(item["id"] == eq1.asset_code for item in dash_after["incidents"])
    db_session.refresh(eq1)
    assert eq1.status.value == "OK"


def test_rs5_maintenance_renews_due_date_and_moves_equipment_from_yellow_to_healthy(
    client: TestClient,
    db_session: Session,
    tmp_path,
    monkeypatch,
) -> None:
    """Equipamento em amarelo (manutenção próxima/vencida) deve ficar em dia (verde) após RS 5."""
    from datetime import timedelta

    from app.modules.alerts.models import Alert, AlertStatus, AlertType
    from app.modules.equipments.models import EquipmentStatus
    from app.modules.maintenance.models import (
        EquipmentMaintenancePlan,
        MaintenanceOperation,
        PlanStatus,
    )
    from app.modules.organizations.models import Building

    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path))
    eq1, _ = _seed_two_equipments(db_session)
    building = db_session.get(Building, eq1.building_id)
    assert building is not None

    today = date.today()
    soon_due = today + timedelta(days=20)
    eq1.status = EquipmentStatus.WARNING
    eq1.next_maintenance_date = soon_due

    op = MaintenanceOperation(
        system_type=SystemType.EXTINGUISHER,
        name="Manutenção anual NP 4413",
        default_periodicity_days=365,
    )
    db_session.add(op)
    db_session.flush()

    plan = EquipmentMaintenancePlan(
        equipment_id=eq1.id,
        operation_id=op.id,
        next_due_date=soon_due,
        status=PlanStatus.DUE_SOON,
    )
    alert = Alert(
        entity_id=building.entity_id,
        building_id=building.id,
        equipment_id=eq1.id,
        alert_type=AlertType.MAINTENANCE_DUE_30D,
        status=AlertStatus.ACTIVE,
        message=f"[{eq1.asset_code}] Manutenção a vencer em 20 dias",
        triggered_at=datetime.now(timezone.utc),
    )
    db_session.add_all([plan, alert])
    db_session.commit()

    # Antes do RS 5: equipamento aparece em amarelo (maintenance)
    dash_before = client.get("/api/v1/dashboard/data").json()
    assert any(item["id"] == eq1.asset_code for item in dash_before["maintenance"])
    assert not any(item["id"] == eq1.asset_code for item in dash_before["healthy"])

    # Lança manutenção periódica (RS 5)
    tech_doc_id = _upload_doc(client, "TECHNICAL_REPORT", "Laudo Periódico EXT-101")
    term_doc_id = _upload_doc(client, "RESPONSIBILITY_TERM", "Termo Periódico EXT-101")
    resp = client.post(
        "/api/v1/safety-records/rs5",
        json={
            "equipment_ids": [str(eq1.id)],
            "equipment_codes": [eq1.asset_code],
            "maintenance_kind": "periodic",
            "work_description": "Manutenção periódica anual concluída.",
            "performed_at": today.isoformat(),
            "provider_name": "SegurFogo Lda",
            "technical_report_document_id": tech_doc_id,
            "responsibility_term_document_id": term_doc_id,
        },
    )
    assert resp.status_code == 201, resp.text

    # Depois do RS 5: equipamento sai do amarelo e vai para verde (healthy) com nova data +365 dias
    dash_after = client.get("/api/v1/dashboard/data").json()
    assert not any(item["id"] == eq1.asset_code for item in dash_after["maintenance"])
    assert any(item["id"] == eq1.asset_code for item in dash_after["healthy"])

    db_session.refresh(eq1)
    db_session.refresh(plan)
    db_session.refresh(alert)
    expected_next = today + timedelta(days=365)
    assert eq1.status == EquipmentStatus.OK
    assert eq1.next_maintenance_date == expected_next
    assert plan.status == PlanStatus.UP_TO_DATE
    assert plan.next_due_date == expected_next
    assert alert.status == AlertStatus.RESOLVED
