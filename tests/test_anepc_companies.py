"""Testes da recomendação de empresas certificadas pela ANEPC na região de Bragança."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.organizations.models import ExternalCompany


def test_recommend_anepc_companies_only_returns_valid_braganca_certified(
    client: TestClient,
    db_session: Session,
) -> None:
    # Adiciona empresas que NÃO devem aparecer (sem ANEPC, caducada e de outro distrito)
    db_session.add_all(
        [
            ExternalCompany(
                name="Empresa Sem Registo Lda",
                tax_id="599000001",
                anepc_registration=None,
                district="Bragança",
                certified_scopes=["EXTINGUISHER"],
            ),
            ExternalCompany(
                name="Empresa Registo Caducado Lda",
                tax_id="599000002",
                anepc_registration="ANEPC-0001",
                anepc_valid_until=date.today() - timedelta(days=10),
                district="Bragança",
                certified_scopes=["EXTINGUISHER"],
            ),
            ExternalCompany(
                name="Empresa de Lisboa Lda",
                tax_id="599000003",
                anepc_registration="ANEPC-9999",
                anepc_valid_until=date.today() + timedelta(days=365),
                district="Lisboa",
                certified_scopes=["EXTINGUISHER"],
            ),
        ]
    )
    db_session.commit()

    resp = client.get("/api/v1/companies/recommended?equipment_code=EXT-001&district=Bragan%C3%A7a")
    assert resp.status_code == 200
    body = resp.json()
    assert body["district"] == "Bragança"
    assert body["system_type"] == "EXTINGUISHER"
    companies = body["companies"]
    assert len(companies) >= 3

    names = {c["name"] for c in companies}
    assert "Empresa Sem Registo Lda" not in names
    assert "Empresa Registo Caducado Lda" not in names
    assert "Empresa de Lisboa Lda" not in names
    for comp in companies:
        assert comp["anepc_registration"].startswith("ANEPC-")
        assert comp["district"] == "Bragança"
        assert "EXTINGUISHER" in comp["certified_scopes"]


def test_recommend_anepc_companies_filters_by_equipment_type_sadi_and_pcf(
    client: TestClient,
) -> None:
    sadi_resp = client.get("/api/v1/companies/recommended?equipment_code=CA-001")
    assert sadi_resp.status_code == 200
    sadi_body = sadi_resp.json()
    assert sadi_body["system_type"] == "SADI"
    assert len(sadi_body["companies"]) >= 2
    assert all("SADI" in c["certified_scopes"] for c in sadi_body["companies"])

    pcf_resp = client.get("/api/v1/companies/recommended?equipment_code=PCF-014")
    assert pcf_resp.status_code == 200
    pcf_body = pcf_resp.json()
    assert pcf_body["system_type"] == "TECHNICAL_INSTALLATION"
    assert len(pcf_body["companies"]) >= 2
    assert all("TECHNICAL_INSTALLATION" in c["certified_scopes"] for c in pcf_body["companies"])


def test_dashboard_includes_anepc_contacts_modal(client: TestClient) -> None:
    html = client.get("/").text
    assert 'id="anepcContactsDialog"' in html
    assert "EMPRESAS CERTIFICADAS ANEPC · BRAGANÇA" in html
