"""Rotas da API e da página do gémeo digital."""

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.digital_twin.schemas import TwinBuilding
from app.modules.digital_twin.service import DigitalTwinService

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
router = APIRouter(prefix="/digital-twin", tags=["Digital Twin"])
page_router = APIRouter(tags=["App Pages"])


@router.get(
    "/buildings",
    response_model=list[TwinBuilding],
    summary="Plantas 2D/3D e estado dos equipamentos",
)
def list_building_twins(db: Session = Depends(get_db)) -> list[TwinBuilding]:
    """Retorna apenas campos de localização e estado necessários à visualização."""
    return DigitalTwinService(db).list_buildings()


@page_router.get("/plantas", response_class=HTMLResponse, summary="Plantas 2D e Gémeo Digital 3D")
def digital_twin_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="digital_twin.html",
        context={"active_nav": "plantas"},
    )

