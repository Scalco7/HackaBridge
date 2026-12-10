"""Testes de exemplo do módulo `items` (CRUD completo)."""

from fastapi.testclient import TestClient


def test_items_crud_flow(client: TestClient) -> None:
    # 1. Criar
    create_resp = client.post(
        "/api/v1/items",
        json={"title": "Primeiro Item", "description": "Criado no teste"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    item_id = created["id"]
    assert created["title"] == "Primeiro Item"

    # 2. Listar
    list_resp = client.get("/api/v1/items")
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1

    # 3. Buscar por ID
    get_resp = client.get(f"/api/v1/items/{item_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == item_id

    # 4. Atualizar
    patch_resp = client.patch(
        f"/api/v1/items/{item_id}",
        json={"title": "Item Atualizado"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Item Atualizado"

    # 5. Remover
    del_resp = client.delete(f"/api/v1/items/{item_id}")
    assert del_resp.status_code == 200

    # 6. Confirmar 404 após remoção
    not_found_resp = client.get(f"/api/v1/items/{item_id}")
    assert not_found_resp.status_code == 404
    assert not_found_resp.json()["error"]["code"] == "NOT_FOUND"
