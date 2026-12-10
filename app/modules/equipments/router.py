"""Rotas HTTP (API JSON + Página Pública HTML) do módulo `equipments`."""

from pathlib import Path
from urllib.parse import urlencode
import uuid

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException, NotFoundError
from app.modules.equipments.models import EquipmentStatus
from app.modules.equipments.schemas import (
    EquipmentCreate,
    EquipmentDetailResponse,
    EquipmentFormOptionsResponse,
    EquipmentUpdate,
    PublicAnomalyReportCreate,
    PublicAnomalyReportResponse,
    PublicEquipmentResponse,
)
from app.modules.equipments.service import EquipmentService
from app.shared.dependencies import PaginationParams, get_pagination
from app.shared.schemas import PaginatedResponse

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(prefix="/equipments", tags=["Equipments"])
public_page_router = APIRouter(tags=["Public Pages"])


def get_equipment_service(db: Session = Depends(get_db)) -> EquipmentService:
    """Fábrica de dependência para injetar EquipmentService nas rotas."""
    return EquipmentService(db)


# --- Endpoints da API v1 (/api/v1/equipments) ---


@router.get("", response_model=PaginatedResponse[EquipmentDetailResponse], summary="Listar equipamentos")
def list_equipments(
    building_id: uuid.UUID | None = None,
    floor_id: uuid.UUID | None = None,
    zone_id: uuid.UUID | None = None,
    status_filter: EquipmentStatus | None = None,
    search: str | None = None,
    pagination: PaginationParams = Depends(get_pagination),
    service: EquipmentService = Depends(get_equipment_service),
) -> PaginatedResponse[EquipmentDetailResponse]:
    items, total = service.list_equipments(
        building_id=building_id,
        floor_id=floor_id,
        zone_id=zone_id,
        status=status_filter,
        search=search,
        skip=pagination.skip,
        limit=pagination.limit,
    )
    return PaginatedResponse[EquipmentDetailResponse](
        items=items,
        total=total,
        skip=pagination.skip,
        limit=pagination.limit,
    )


@router.get(
    "/options",
    response_model=EquipmentFormOptionsResponse,
    summary="Opções de edifícios, sistemas, pisos e setores para o formulário de equipamentos",
)
def get_equipment_form_options(
    service: EquipmentService = Depends(get_equipment_service),
) -> EquipmentFormOptionsResponse:
    return service.get_form_options()


@router.post(
    "",
    response_model=EquipmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registar equipamento no inventário",
)
def create_equipment(
    payload: EquipmentCreate,
    service: EquipmentService = Depends(get_equipment_service),
) -> EquipmentDetailResponse:
    return service.create_equipment(payload)


@router.get(
    "/public/{identifier}",
    response_model=PublicEquipmentResponse,
    summary="Dados públicos (não sensíveis) do equipamento via token ou QR Code",
)
def get_public_equipment_json(
    identifier: str,
    service: EquipmentService = Depends(get_equipment_service),
) -> PublicEquipmentResponse:
    return service.get_public_equipment(identifier)


@router.post(
    "/public/{identifier}/report",
    response_model=PublicAnomalyReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Reportar ocorrência/anomalia pública (RS 3) sem login",
)
def report_public_equipment_anomaly(
    identifier: str,
    payload: PublicAnomalyReportCreate,
    service: EquipmentService = Depends(get_equipment_service),
) -> PublicAnomalyReportResponse:
    return service.report_public_anomaly(identifier, payload)


@router.get(
    "/{equipment_id}",
    response_model=EquipmentDetailResponse,
    summary="Obter detalhes de um equipamento pelo UUID",
)
def get_equipment_by_id(
    equipment_id: uuid.UUID,
    service: EquipmentService = Depends(get_equipment_service),
) -> EquipmentDetailResponse:
    return service.get_equipment_detail(equipment_id)


@router.patch(
    "/{equipment_id}",
    response_model=EquipmentDetailResponse,
    summary="Alterar dados de um equipamento existente",
)
def update_equipment(
    equipment_id: uuid.UUID,
    payload: EquipmentUpdate,
    service: EquipmentService = Depends(get_equipment_service),
) -> EquipmentDetailResponse:
    return service.update_equipment(equipment_id, payload)


# --- Página Pública HTML (/p/equipment/{identifier}) ---


@public_page_router.get(
    "/equipamentos",
    response_class=HTMLResponse,
    summary="Gestão de inventário de equipamentos",
)
@public_page_router.get(
    "/equipments",
    response_class=HTMLResponse,
    include_in_schema=False,
)
@public_page_router.get(
    "/manager/equipments",
    response_class=HTMLResponse,
    summary="Gestão de inventário de equipamentos (registo e alteração para gestor de segurança)",
)
def manager_equipments_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="manager_equipments.html",
        context={"active_nav": "equipamentos"},
    )


@public_page_router.get(
    "/p/equipment/{identifier}",
    response_class=HTMLResponse,
    summary="Página pública do equipamento (QR Code / Consulta sem login)",
)
def public_equipment_page(
    request: Request,
    identifier: str,
    service: EquipmentService = Depends(get_equipment_service),
) -> HTMLResponse:
    try:
        equipment = service.get_public_equipment(identifier)
    except NotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="public_equipment_not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return templates.TemplateResponse(
        request=request,
        name="public_equipment.html",
        context={"equipment": equipment},
    )


@public_page_router.get(
    "/p/equipment/{identifier}/report",
    response_class=HTMLResponse,
    summary="Passo 1 do reporte: pergunta se é funcionário ou visitante",
)
def report_identify_page(
    request: Request,
    identifier: str,
    service: EquipmentService = Depends(get_equipment_service),
) -> HTMLResponse:
    try:
        equipment = service.get_public_equipment(identifier)
    except NotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="public_equipment_not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return templates.TemplateResponse(
        request=request,
        name="report_identify.html",
        context={"equipment": equipment},
    )


@public_page_router.get(
    "/p/equipment/{identifier}/report/employee",
    response_class=HTMLResponse,
    summary="Passo 2 (Funcionário): informar e-mail institucional",
)
def report_employee_email_page(
    request: Request,
    identifier: str,
    service: EquipmentService = Depends(get_equipment_service),
) -> HTMLResponse:
    try:
        equipment = service.get_public_equipment(identifier)
    except NotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="public_equipment_not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    return templates.TemplateResponse(
        request=request,
        name="report_employee_email.html",
        context={"equipment": equipment, "email": "", "error": None},
    )


@public_page_router.post(
    "/p/equipment/{identifier}/report/employee",
    response_model=None,
    summary="Valida e-mail institucional e redireciona para o formulário de reporte",
)
def submit_employee_email(
    request: Request,
    identifier: str,
    email: str = Form(...),
    service: EquipmentService = Depends(get_equipment_service),
) -> HTMLResponse | RedirectResponse:
    try:
        equipment = service.get_public_equipment(identifier)
    except NotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="public_equipment_not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    cleaned_email = email.strip().lower()
    if "@" not in cleaned_email or "." not in cleaned_email.split("@")[-1]:
        return templates.TemplateResponse(
            request=request,
            name="report_employee_email.html",
            status_code=status.HTTP_400_BAD_REQUEST,
            context={
                "equipment": equipment,
                "email": email,
                "error": "Por favor, informe um e-mail institucional válido.",
            },
        )

    query = urlencode({"reporter_type": "employee", "email": cleaned_email})
    return RedirectResponse(
        url=f"/p/equipment/{equipment.public_token}/report/form?{query}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@public_page_router.get(
    "/p/equipment/{identifier}/report/form",
    response_class=HTMLResponse,
    summary="Formulário rápido de reporte (foto opcional + descrição)",
)
def report_form_page(
    request: Request,
    identifier: str,
    reporter_type: str = "guest",
    email: str | None = None,
    service: EquipmentService = Depends(get_equipment_service),
) -> HTMLResponse:
    try:
        equipment = service.get_public_equipment(identifier)
    except NotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="public_equipment_not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    normalized_type = "employee" if reporter_type == "employee" and email else "guest"
    return templates.TemplateResponse(
        request=request,
        name="report_form.html",
        context={
            "equipment": equipment,
            "reporter_type": normalized_type,
            "employee_email": email,
            "description": "",
            "error": None,
            "success": None,
        },
    )


@public_page_router.post(
    "/p/equipment/{identifier}/report/form",
    response_class=HTMLResponse,
    summary="Submete o reporte rápido de anomalia (RS 3) com foto opcional",
)
async def submit_report_form(
    request: Request,
    identifier: str,
    description: str = Form(...),
    reporter_type: str = Form(default="guest"),
    employee_email: str | None = Form(default=None),
    photo: UploadFile | None = File(default=None),
    service: EquipmentService = Depends(get_equipment_service),
) -> HTMLResponse:
    try:
        equipment = service.get_public_equipment(identifier)
    except NotFoundError:
        return templates.TemplateResponse(
            request=request,
            name="public_equipment_not_found.html",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    photo_bytes: bytes | None = None
    photo_filename: str | None = None
    photo_content_type: str | None = None
    if photo and photo.filename:
        photo_bytes = await photo.read()
        if photo_bytes:
            photo_filename = photo.filename
            photo_content_type = photo.content_type

    try:
        result = service.submit_field_anomaly_report(
            identifier=identifier,
            description=description,
            reporter_type=reporter_type,
            employee_email=employee_email,
            photo_bytes=photo_bytes,
            photo_filename=photo_filename,
            photo_content_type=photo_content_type,
        )
    except AppException as exc:
        return templates.TemplateResponse(
            request=request,
            name="report_form.html",
            status_code=exc.status_code,
            context={
                "equipment": equipment,
                "reporter_type": reporter_type,
                "employee_email": employee_email,
                "description": description,
                "error": exc.message,
                "success": None,
            },
        )

    return templates.TemplateResponse(
        request=request,
        name="report_form.html",
        status_code=status.HTTP_201_CREATED,
        context={
            "equipment": equipment,
            "reporter_type": reporter_type,
            "employee_email": employee_email,
            "description": "",
            "error": None,
            "success": result,
        },
    )
