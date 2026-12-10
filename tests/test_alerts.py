"""Testes das notificações/alertas no header e marcação como visualizada."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.equipments.models import Equipment, SafetySystem, SystemType
from app.modules.organizations.models import Building, Entity


def _seed_building_and_equipments(db_session: Session) -> Equipment:
    entity = Entity(name="Entidade Alertas", tax_id="507777111")
    db_session.add(entity)
    db_session.flush()

    building = Building(entity_id=entity.id, code="ED-A", name="Bloco Alertas")
    db_session.add(building)
    db_session.flush()

    system = SafetySystem(
        building_id=building.id,
        system_type=SystemType.EXTINGUISHER,
        name="Extintores",
    )
    db_session.add(system)
    db_session.flush()

    eq = Equipment(
        building_id=building.id,
        system_id=system.id,
        asset_code="EXT-900",
        qr_code="QR-EXT-900",
        equipment_type="Extintor ABC 6kg",
    )
    db_session.add(eq)
    db_session.commit()
    db_session.refresh(eq)
    return eq


def test_alerts_auto_seed_and_mark_read_flow(client: TestClient, db_session: Session) -> None:
    _seed_building_and_equipments(db_session)

    # 1. Primeira chamada cria 3 notificações de demonstração não lidas
    resp = client.get("/api/v1/alerts")
    assert resp.status_code == 200
    data = resp.json()
    assert data["unread_count"] == 3
    assert len(data["items"]) == 3

    # 2. Marcar 1 notificação como visualizada
    first_id = data["items"][0]["id"]
    read_one = client.post(f"/api/v1/alerts/{first_id}/read")
    assert read_one.status_code == 200
    assert read_one.json()["is_unread"] is False

    after_one = client.get("/api/v1/alerts").json()
    assert after_one["unread_count"] == 2

    # 3. Marcar todas como visualizadas
    read_all = client.post("/api/v1/alerts/read-all")
    assert read_all.status_code == 200

    # Confirma que fica em 0 e não recria notificações de teste
    after_all = client.get("/api/v1/alerts").json()
    assert after_all["unread_count"] == 0


def test_public_anomaly_report_triggers_new_unread_alert(
    client: TestClient, db_session: Session
) -> None:
    eq = _seed_building_and_equipments(db_session)

    # Limpa eventuais alertas iniciais
    client.get("/api/v1/alerts")
    client.post("/api/v1/alerts/read-all")
    assert client.get("/api/v1/alerts").json()["unread_count"] == 0

    # Reportar anomalia gera automaticamente uma nova notificação não lida
    report_resp = client.post(
        f"/api/v1/equipments/public/{eq.public_token}/report",
        json={"title": "Lacre rompido no corredor"},
    )
    assert report_resp.status_code == 201

    alerts_after = client.get("/api/v1/alerts").json()
    assert alerts_after["unread_count"] == 1
    assert "EXT-900" in alerts_after["items"][0]["message"]


def test_alerts_bell_static_assets(client: TestClient) -> None:
    assert client.get("/static/css/alerts-bell.css").status_code == 200
    assert client.get("/static/js/alerts-bell.js").status_code == 200
