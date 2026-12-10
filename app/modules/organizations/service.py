"""Camada de regras de negócio (Service) para recomendação de empresas certificadas ANEPC."""

from sqlalchemy.orm import Session

from app.modules.equipments.models import SystemType
from app.modules.organizations.repository import AnepcCompanyRepository
from app.modules.organizations.schemas import (
    SCOPE_LABELS,
    AnepcCompanyItem,
    AnepcRecommendationResponse,
)

ANEPC_OFFICIAL_PORTAL_URL = "https://www.prociv.gov.pt"


def _infer_system_type_from_code(equipment_code: str) -> SystemType | None:
    """Fallback determinístico por prefixo de código físico caso o equipamento seja apenas da demo."""
    upper = equipment_code.strip().upper()
    if upper.startswith(("EXT", "EX")):
        return SystemType.EXTINGUISHER
    if upper.startswith(("CAR", "RIA", "BIA")):
        return SystemType.HOSE_REEL_RIA
    if upper.startswith(("CEN", "CA-", "SADI", "DET")):
        return SystemType.SADI
    if upper.startswith(("PCF", "CF", "PT-")):
        return SystemType.TECHNICAL_INSTALLATION
    return None


class AnepcCompanyService:
    """Filtra e recomenda apenas empresas com registo ANEPC válido na região de Bragança."""

    def __init__(self, db: Session) -> None:
        self.repository = AnepcCompanyRepository(db)

    def recommend(
        self,
        *,
        system_type: SystemType | None = None,
        equipment_code: str | None = None,
        district: str = "Bragança",
    ) -> AnepcRecommendationResponse:
        self.repository.ensure_braganca_certified_companies()

        resolved_type = system_type
        if resolved_type is None and equipment_code and equipment_code.strip():
            resolved_type = self.repository.resolve_system_type_by_equipment_code(equipment_code)
            if resolved_type is None:
                resolved_type = _infer_system_type_from_code(equipment_code)

        companies = self.repository.list_valid_anepc_companies(district=district)

        filtered: list[AnepcCompanyItem] = []
        for comp in companies:
            scopes = list(comp.certified_scopes or [])
            if resolved_type and scopes and resolved_type.value not in scopes:
                continue
            filtered.append(
                AnepcCompanyItem(
                    id=comp.id,
                    name=comp.name,
                    tax_id=comp.tax_id,
                    anepc_registration=comp.anepc_registration or "",
                    anepc_valid_until=comp.anepc_valid_until,
                    district=comp.district or district,
                    phone=comp.phone,
                    email=comp.email,
                    website=comp.website,
                    address=comp.address,
                    certified_scopes=scopes,
                    certified_scope_labels=[SCOPE_LABELS.get(s, s) for s in scopes],
                )
            )

        return AnepcRecommendationResponse(
            district=district,
            system_type=resolved_type.value if resolved_type else None,
            system_type_label=SCOPE_LABELS.get(resolved_type.value) if resolved_type else None,
            anepc_portal_url=ANEPC_OFFICIAL_PORTAL_URL,
            companies=filtered,
        )
