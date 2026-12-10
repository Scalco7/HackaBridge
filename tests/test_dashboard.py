"""Testes das rotas do dashboard e assets estáticos."""

from fastapi.testclient import TestClient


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


def test_dashboard_static_assets_accessible(client: TestClient) -> None:
    assert client.get("/static/dashboard/styles.css").status_code == 200
    assert client.get("/static/dashboard/app.js").status_code == 200
    assert client.get("/static/dashboard/report.js").status_code == 200
    assert client.get("/static/images/brand/logo-big.png").status_code == 200
