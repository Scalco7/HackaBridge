"""Testes das rotas do dashboard e assets estáticos."""

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.organizations.models import Building, Entity, ExternalCompany
from app.modules.safety_records.models import RecordStatus, RSGroup, SafetyRecord


def test_root_serves_dashboard_html(client: TestClient) -> None:
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Segurança do edifício" in resp.text


def test_dashboard_data_endpoint(client: TestClient) -> None:
    resp = client.get("/api/v1/dashboard/data")
    assert resp.status_code == 200
    data = resp.json()
    assert "building" in data
    assert "incidents" in data
    assert "maintenance" in data
    assert "healthy" in data


def test_dashboard_report_data_returns_all_rs_groups(
    client: TestClient, db_session: Session
) -> None:
    entity = Entity(name="Centro Oftalmológico de Bragança", tax_id="509888777")
    db_session.add(entity)
    db_session.flush()

    building = Building(entity_id=entity.id, code="COB", name="Centro Oftalmológico de Bragança")
    company = ExternalCompany(name="SegurFogo Lda")
    db_session.add_all([building, company])
    db_session.flush()

    db_session.add(
        SafetyRecord(
            entity_id=entity.id,
            building_id=building.id,
            rs_group=RSGroup.RS5,
            record_number="RS5-2026-0099",
            report_reference="13.2",
            installation_name="EXT-101",
            title="Manutenção anual",
            occurred_at=datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc),
            external_company_id=company.id,
            intervener_name="João Silva",
            intervener_role="Técnico",
            cost=Decimal("45.00"),
            status=RecordStatus.VALIDATED,
        )
    )
    db_session.commit()

    resp = client.get("/api/v1/dashboard/report-data")
    assert resp.status_code == 200
    body = resp.json()
    assert body["building"] == "Centro Oftalmológico de Bragança"
    groups = body["records_by_group"]
    for i in range(1, 11):
        assert f"RS{i}" in groups
    assert len(groups["RS5"]) == 1
    assert groups["RS5"][0]["report_reference"] == "13.2"
    assert groups["RS5"][0]["cost"] == "45.00 €"


def test_dashboard_static_assets_accessible(client: TestClient) -> None:
    assert client.get("/static/dashboard/styles.css").status_code == 200
    assert client.get("/static/dashboard/letterhead.css").status_code == 200
    assert client.get("/static/dashboard/app.js").status_code == 200
    assert client.get("/static/dashboard/report.js").status_code == 200
    assert client.get("/static/images/brand/logo-big.png").status_code == 200
    assert client.get("/static/images/brand/logo.ico").status_code == 200
    assert client.get("/favicon.ico").status_code == 200
