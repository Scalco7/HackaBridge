"""Rotas da API e da página do gémeo digital."""

from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.digital_twin.schemas import TwinBuilding
from app.modules.digital_twin.service import DigitalTwinService

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
router = APIRouter(prefix="/digital-twin", tags=["Digital Twin"])
page_router = APIRouter(tags=["Digital Twin Page"])


@router.get(
    "/buildings",
    response_model=list[TwinBuilding],
    summary="Plantas 2D/3D e estado dos equipamentos",
)
def list_building_twins(db: Session = Depends(get_db)) -> list[TwinBuilding]:
    """Retorna apenas campos de localização e estado necessários à visualização."""
    return DigitalTwinService(db).list_buildings()


@page_router.get("/plantas", include_in_schema=False)
def digital_twin_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "digital-twin/index.html")

