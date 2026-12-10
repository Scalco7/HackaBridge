"""Rotas HTTP da API v1 para consulta de empresas certificadas pela ANEPC (região de Bragança)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.equipments.models import SystemType
from app.modules.organizations.schemas import AnepcRecommendationResponse
from app.modules.organizations.service import AnepcCompanyService

router = APIRouter(prefix="/companies", tags=["Certified Companies (ANEPC)"])


def get_anepc_service(db: Session = Depends(get_db)) -> AnepcCompanyService:
    return AnepcCompanyService(db)


@router.get(
    "/recommended",
    response_model=AnepcRecommendationResponse,
    summary="Listar empresas certificadas pela ANEPC (Bragança) para o tipo de manutenção",
)
def recommend_anepc_companies(
    system_type: SystemType | None = None,
    equipment_code: str | None = None,
    district: str = "Bragança",
    service: AnepcCompanyService = Depends(get_anepc_service),
) -> AnepcRecommendationResponse:
    return service.recommend(
        system_type=system_type,
        equipment_code=equipment_code,
        district=district,
    )
