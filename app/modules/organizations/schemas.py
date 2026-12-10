"""Schemas Pydantic para recomendação de empresas certificadas pela ANEPC (região de Bragança)."""

from datetime import date
import uuid

from pydantic import BaseModel

from app.modules.equipments.models import SystemType

SCOPE_LABELS: dict[str, str] = {
    SystemType.EXTINGUISHER.value: "Extintores (NP 4413)",
    SystemType.HOSE_REEL_RIA.value: "Carretéis / RIA (NP EN 671-3)",
    SystemType.SADI.value: "Deteção de Incêndio (SADI)",
    SystemType.TECHNICAL_INSTALLATION.value: "Portas Corta-Fogo e Instalações Técnicas",
    SystemType.OTHER.value: "Extinção Automática e Outros Sistemas",
}


class AnepcCompanyItem(BaseModel):
    """Empresa de manutenção SCIE com registo ativo na ANEPC."""

    id: uuid.UUID
    name: str
    tax_id: str | None = None
    anepc_registration: str
    anepc_valid_until: date | None = None
    district: str
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    address: str | None = None
    certified_scopes: list[str]
    certified_scope_labels: list[str]


class AnepcRecommendationResponse(BaseModel):
    """Lista de empresas certificadas pela ANEPC recomendadas para uma manutenção."""

    district: str
    system_type: str | None = None
    system_type_label: str | None = None
    anepc_portal_url: str
    companies: list[AnepcCompanyItem]
