"""Testes de registo, listagem filtrada e alteração de equipamentos pelo gestor de segurança."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.equipments.models import SafetySystem, SystemType
from app.modules.organizations.models import Building, Entity, Floor, Zone


def _seed_context(db_session: Session) -> dict:
    entity = Entity(name="Hospital Teste", tax_id="501111222")
    db_session.add(entity)
    db_session.flush()

    building = Building(entity_id=entity.id, code="BL-1", name="Bloco A")
    db_session.add(building)
    db_session.flush()

    floor = Floor(building_id=building.id, name="Piso 2", level_number=2)
    db_session.add(floor)
    db_session.flush()

    zone_ped = Zone(building_id=building.id, floor_id=floor.id, code="PED", name="Pediatria")
    zone_obs = Zone(building_id=building.id, floor_id=floor.id, code="OBS", name="Obstetrícia")
    system = SafetySystem(
        building_id=building.id,
        system_type=SystemType.EXTINGUISHER,
        name="Extintores",
    )
    db_session.add_all([zone_ped, zone_obs, system])
    db_session.commit()

    return {
        "building_id": str(building.id),
        "floor_id": str(floor.id),
        "zone_ped_id": str(zone_ped.id),
        "zone_obs_id": str(zone_obs.id),
        "system_id": str(system.id),
    }


def test_manager_equipments_page_html(client: TestClient) -> None:
    resp = client.get("/manager/equipments")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Equipamentos do Edifício" in resp.text


def test_equipment_register_filter_and_update_flow(client: TestClient, db_session: Session) -> None:
    ctx = _seed_context(db_session)

    # 1. Opções de selects
    opts_resp = client.get("/api/v1/equipments/options")
    assert opts_resp.status_code == 200
    opts = opts_resp.json()
    assert len(opts["buildings"]) == 1
    assert len(opts["zones"]) == 2

    # 2. Registar novo equipamento
    create_resp = client.post(
        "/api/v1/equipments",
        json={
            "building_id": ctx["building_id"],
            "system_id": ctx["system_id"],
            "floor_id": ctx["floor_id"],
            "zone_id": ctx["zone_ped_id"],
            "asset_code": "EXT-301",
            "qr_code": "QR-EXT-301",
            "equipment_type": "Extintor CO2 5kg",
            "brand": "FireStop",
            "status": "OK",
            "pos_2d_x": 0.25,
            "pos_2d_y": 0.8,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    eq_id = created["id"]
    assert created["asset_code"] == "EXT-301"
    assert created["zone_name"] == "Pediatria"
    assert created["public_url"] == "/p/equipment/QR-EXT-301"

    # 3. Impedir duplicação de asset_code no mesmo edifício (409)
    dup_resp = client.post(
        "/api/v1/equipments",
        json={
            "building_id": ctx["building_id"],
            "system_id": ctx["system_id"],
            "asset_code": "EXT-301",
            "equipment_type": "Extintor Duplicado",
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "CONFLICT"

    # 4. Listar com filtros (setor e pesquisa)
    filtered_ped = client.get(f"/api/v1/equipments?zone_id={ctx['zone_ped_id']}&search=EXT-301")
    assert filtered_ped.status_code == 200
    assert filtered_ped.json()["total"] == 1

    filtered_obs = client.get(f"/api/v1/equipments?zone_id={ctx['zone_obs_id']}")
    assert filtered_obs.status_code == 200
    assert filtered_obs.json()["total"] == 0

    # 5. Alterar equipamento (mover para Obstetrícia e mudar estado para WARNING)
    patch_resp = client.patch(
        f"/api/v1/equipments/{eq_id}",
        json={
            "zone_id": ctx["zone_obs_id"],
            "status": "WARNING",
            "location_description": "Sala de partos — entrada lateral",
            "pos_3d_x": 4.2,
            "pos_3d_y": 1.1,
            "pos_3d_z": -2.5,
        },
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["zone_name"] == "Obstetrícia"
    assert updated["status"] == "WARNING"
    assert updated["pos_3d_x"] == 4.2

    # 6. Impedir auto-referência em parent_equipment_id
    self_parent = client.patch(
        f"/api/v1/equipments/{eq_id}",
        json={"parent_equipment_id": eq_id},
    )
    assert self_parent.status_code == 400
