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
