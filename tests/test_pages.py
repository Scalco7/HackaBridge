"""Testes das rotas principais da aplicação e padronização da UI (shell compartilhado)."""

import pytest
from fastapi.testclient import TestClient

MAIN_ROUTES = [
    ("/", "Segurança do edifício", 'href="/"'),
    ("/dashboard", "Segurança do edifício", 'href="/"'),
    ("/plantas", "Plantas e equipamentos", 'href="/plantas"'),
    ("/historico", "Histórico de avarias e manutenções", 'href="/historico"'),
    ("/documentos", "Documentos e laudos", 'href="/documentos"'),
    ("/equipamentos", "Equipamentos do Edifício", 'href="/equipamentos"'),
    ("/equipments", "Equipamentos do Edifício", 'href="/equipamentos"'),
    ("/manager/equipments", "Equipamentos do Edifício", 'href="/equipamentos"'),
]

NAV_LINKS = [
    'href="/"',
    'href="/plantas"',
    'href="/historico"',
    'href="/documentos"',
    'href="/equipamentos"',
]


@pytest.mark.parametrize(("path", "expected_heading", "active_href"), MAIN_ROUTES)
def test_main_page_routes_share_unified_shell(
    client: TestClient,
    path: str,
    expected_heading: str,
    active_href: str,
) -> None:
    resp = client.get(path)
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]

    html = resp.text
    assert expected_heading in html
    # Shell unificado: topbar, sino de alertas, perfil e sidebar recolhível
    assert "modellame-topbar" in html
    assert 'id="alertsBellMount"' in html
    assert 'id="profileButton"' in html
    assert 'id="sideMenu"' in html
    assert 'id="sideCollapseBtn"' in html

    # Todas as páginas principais contêm os mesmos 5 links de navegação
    for nav_href in NAV_LINKS:
        assert nav_href in html

    # Link ativo marcado com aria-current="page"
    assert 'aria-current="page"' in html
    assert active_href in html


def test_new_page_static_assets_accessible(client: TestClient) -> None:
    assert client.get("/static/css/design-tokens.css").status_code == 200
    assert client.get("/static/css/layout.css").status_code == 200
    assert client.get("/static/css/sidebar.css").status_code == 200
    assert client.get("/static/js/sidebar.js").status_code == 200
    assert client.get("/static/js/history.js").status_code == 200
    assert client.get("/static/js/documents-page.js").status_code == 200
