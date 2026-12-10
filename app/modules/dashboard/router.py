"""Rotas da demonstração do dashboard e exportação oficial de Registos de Segurança (RS 1–10)."""

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.organizations.models import Building, ExternalCompany, Floor, Zone
from app.modules.safety_records.models import RSGroup, SafetyRecord

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
page_router = APIRouter(tags=["App Pages"])
STATIC = Path(__file__).resolve().parents[2] / "static"
TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@page_router.get("/", response_class=HTMLResponse, summary="Visão geral — Dashboard principal")
@page_router.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def root_dashboard_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"active_nav": "dashboard"},
    )


@page_router.get("/historico", response_class=HTMLResponse, summary="Histórico de avarias e manutenções (RS 1–RS 10)")
def history_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="history.html",
        context={"active_nav": "historico"},
    )


@page_router.get("/documentos", response_class=HTMLResponse, summary="Arquivo documental SCIE")
def documents_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="documents.html",
        context={"active_nav": "documentos"},
    )


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={"active_nav": "dashboard"},
    )


@router.get("/styles.css", include_in_schema=False)
def stylesheet() -> FileResponse:
    return FileResponse(STATIC / "dashboard/styles.css")


@router.get("/app.js", include_in_schema=False)
def javascript() -> FileResponse:
    return FileResponse(STATIC / "dashboard/app.js")


@router.get("/data")
def dashboard_data() -> dict:
    return {"building": "Edifício Atlântico", "manager": "Mariana Silva",
            "date": "10 de dezembro de 2026", "history": [],
            "healthy": [
                {"id": "EXT-022", "equipment": "Extintor de pó ABC", "location": "Piso 2 · corredor", "dueDate": "10 out 2027"},
                {"id": "PCF-002", "equipment": "Porta corta-fogo", "location": "Piso 0 · saída sul", "dueDate": "15 set 2027"},
                {"id": "BIA-004", "equipment": "Boca de incêndio", "location": "Piso 1 · escadas", "dueDate": "20 ago 2027"}],
            "incidents": [
                {"id": "PCF-014", "equipment": "Porta corta-fogo",
                 "location": "Piso 1 · corredor norte", "description": "Não fecha automaticamente.",
                 "reportedAt": "08 dez 2026", "priority": "Urgente"},
                {"id": "EXT-001", "equipment": "Extintor de pó ABC",
                 "location": "Piso 1 · bloco D", "description": "Pó extintor no exterior.",
                 "reportedAt": "06 dez 2026", "priority": "Urgente"}],
            "maintenance": [
                {"id": "CA-001", "equipment": "Central de alarme", "location": "Piso 0",
                 "dueDate": "02 fev 2027", "daysUntil": 54}]}


@router.get("/logo", include_in_schema=False)
def logo() -> FileResponse:
    return FileResponse(STATIC / "images/brand/logo-big.png")


@router.get("/report-data", summary="Dados estruturados RS 1 a RS 10 para exportação oficial MAPS")
def dashboard_report_data(db: Session = Depends(get_db)) -> dict:
    """Retorna os Registos de Segurança (RS 1–RS 10) agrupados para o relatório oficial Capítulo VI."""
    building = db.scalar(select(Building).order_by(Building.created_at.asc()))
    rows = db.execute(
        select(SafetyRecord, ExternalCompany, Floor, Zone)
        .outerjoin(ExternalCompany, SafetyRecord.external_company_id == ExternalCompany.id)
        .outerjoin(Floor, SafetyRecord.floor_id == Floor.id)
        .outerjoin(Zone, SafetyRecord.zone_id == Zone.id)
        .order_by(SafetyRecord.occurred_at.desc())
    ).all()

    grouped: dict[str, list[dict]] = {group.value: [] for group in RSGroup}
    for record, company, floor, zone in rows:
        location_parts = [
            floor.name if floor else None,
            zone.name if zone else None,
            record.location_text,
        ]
        location = " · ".join(part for part in location_parts if part) or "—"
        grouped[record.rs_group.value].append(
            {
                "id": str(record.id),
                "record_number": record.record_number,
                "installation": record.installation_name or "—",
                "date": record.occurred_at.strftime("%d/%m/%Y") if record.occurred_at else "",
                "start_date": record.started_at.strftime("%d/%m/%Y") if record.started_at else (record.occurred_at.strftime("%d/%m/%Y") if record.occurred_at else ""),
                "start_time": record.started_at.strftime("%H:%M") if record.started_at else "",
                "end_date": record.ended_at.strftime("%d/%m/%Y") if record.ended_at else "",
                "end_time": record.ended_at.strftime("%H:%M") if record.ended_at else "",
                "report_reference": record.report_reference or record.record_number,
                "title": record.title,
                "description": record.description or record.title,
                "location": location,
                "company": company.name if company else ("Interna" if not record.is_guest_report else "—"),
                "intervener_name": record.intervener_name or record.reporter_name or "",
                "intervener_role": record.intervener_role or ("Visitante" if record.is_guest_report else ""),
                "cost": f"{record.cost:.2f} €" if record.cost is not None else "",
                "observations": record.observations or "",
                "rubric": record.signature_rubric or "",
                "details": record.details or {},
            }
        )

    now = datetime.now()
    months_pt = [
        "janeiro", "fevereiro", "março", "abril", "maio", "junho",
        "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
    ]
    return {
        "building": building.name if building else "CENTRO OFTALMOLÓGICO DE BRAGANÇA",
        "elaborating_entity": "MODELLAME · ENGENHARIA",
        "elaboration_date": f"{months_pt[now.month - 1]} {now.year}",
        "edition": f"N.º 1 de {now.year}",
        "records_by_group": grouped,
    }
