"""Rotas da demonstração do dashboard e exportação oficial de Registos de Segurança (RS 1–10)."""

from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.equipments.models import Equipment, EquipmentStatus
from app.modules.organizations.models import Building, ExternalCompany, Floor, Zone
from app.modules.safety_records.models import (
    Anomaly,
    AnomalySeverity,
    RecordStatus,
    RSGroup,
    SafetyRecord,
)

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


_MONTHS_SHORT_PT = [
    "jan", "fev", "mar", "abr", "mai", "jun",
    "jul", "ago", "set", "out", "nov", "dez",
]
_MONTHS_FULL_PT = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


def _fmt_short_date(d: date | datetime | None) -> str:
    if d is None:
        return "Sem data"
    return f"{d.day:02d} {_MONTHS_SHORT_PT[d.month - 1]} {d.year}"


@router.get("/data")
def dashboard_data(db: Session = Depends(get_db)) -> dict:
    """Retorna avarias abertas, manutenções próximas e equipamentos em dia a partir do banco de dados."""
    today = date.today()
    today_label = f"{today.day} de {_MONTHS_FULL_PT[today.month - 1]} de {today.year}"

    # Carrega avarias abertas (RS 2 / RS 3 — incluindo reportes de visitantes/anónimos via QR Code)
    open_anomaly_rows = db.execute(
        select(Anomaly, SafetyRecord, Equipment, Floor, Zone)
        .join(SafetyRecord, Anomaly.safety_record_id == SafetyRecord.id)
        .outerjoin(Equipment, Anomaly.equipment_id == Equipment.id)
        .outerjoin(Floor, Equipment.floor_id == Floor.id)
        .outerjoin(Zone, Equipment.zone_id == Zone.id)
        .where(SafetyRecord.status.in_([RecordStatus.OPEN, RecordStatus.IN_PROGRESS]))
        .order_by(SafetyRecord.occurred_at.desc())
    ).all()

    equipment_rows = db.execute(
        select(Equipment, Floor, Zone, Building)
        .outerjoin(Floor, Equipment.floor_id == Floor.id)
        .outerjoin(Zone, Equipment.zone_id == Zone.id)
        .outerjoin(Building, Equipment.building_id == Building.id)
        .order_by(Equipment.asset_code.asc())
    ).all()

    # Fallback para demonstração caso o banco esteja completamente vazio
    if not open_anomaly_rows and not equipment_rows:
        return {
            "building": "Edifício Atlântico",
            "manager": "Mariana Silva",
            "date": today_label,
            "history": [],
            "healthy": [
                {"id": "EXT-022", "equipment": "Extintor de pó ABC", "location": "Piso 2 · corredor", "dueDate": "10 out 2027"},
                {"id": "PCF-002", "equipment": "Porta corta-fogo", "location": "Piso 0 · saída sul", "dueDate": "15 set 2027"},
                {"id": "BIA-004", "equipment": "Boca de incêndio", "location": "Piso 1 · escadas", "dueDate": "20 ago 2027"},
            ],
            "incidents": [
                {
                    "id": "PCF-014",
                    "equipment": "Porta corta-fogo",
                    "location": "Piso 1 · corredor norte",
                    "description": "Não fecha automaticamente.",
                    "reportedAt": "08 dez 2026",
                    "priority": "Urgente",
                },
                {
                    "id": "EXT-001",
                    "equipment": "Extintor de pó ABC",
                    "location": "Piso 1 · bloco D",
                    "description": "Pó extintor no exterior.",
                    "reportedAt": "06 dez 2026",
                    "priority": "Urgente",
                },
            ],
            "maintenance": [
                {
                    "id": "CA-001",
                    "equipment": "Central de alarme",
                    "location": "Piso 0",
                    "dueDate": "02 fev 2027",
                    "daysUntil": 54,
                }
            ],
        }

    # Determina o edifício principal (prefere o que tem equipamentos)
    building = (
        equipment_rows[0][3]
        if equipment_rows and equipment_rows[0][3]
        else db.scalar(select(Building).order_by(Building.created_at.asc()))
    )
    building_name = building.name if building else "Edifício Atlântico"
    manager_name = (building.safety_delegate_name if building and building.safety_delegate_name else "Mariana Silva")

    incidents: list[dict] = []
    incident_eq_codes: set[str] = set()
    for anomaly, record, eq, floor, zone in open_anomaly_rows:
        loc_parts = [
            floor.name if floor else None,
            zone.name if zone else None,
            (eq.location_description if eq else None) or record.location_text,
        ]
        location = " · ".join(p for p in loc_parts if p) or building_name
        code = eq.asset_code if eq else (record.installation_name or record.record_number)
        incident_eq_codes.add(code)
        reporter_suffix = (
            f" (reportado por {record.reporter_name})"
            if record.reporter_name
            else (" (reportado por Visitante)" if record.is_guest_report else "")
        )
        desc = record.description or record.title
        if reporter_suffix and reporter_suffix not in desc:
            desc = f"{desc}{reporter_suffix}"
        incidents.append(
            {
                "record_id": str(record.id),
                "id": code,
                "equipment": eq.equipment_type if eq else (record.installation_name or "Equipamento"),
                "location": location,
                "description": desc,
                "reportedAt": _fmt_short_date(record.occurred_at),
                "priority": (
                    "Urgente"
                    if anomaly.severity in (AnomalySeverity.HIGH, AnomalySeverity.CRITICAL)
                    else "Pendente"
                ),
                "reference": record.record_number,
            }
        )

    maintenance: list[dict] = []
    healthy: list[dict] = []
    for eq, floor, zone, _ in equipment_rows:
        if eq.asset_code in incident_eq_codes:
            continue
        loc_parts = [
            floor.name if floor else None,
            zone.name if zone else None,
            eq.location_description,
        ]
        location = " · ".join(p for p in loc_parts if p) or building_name
        due = eq.next_maintenance_date
        days_until = (due - today).days if due else None
        is_due_soon = (
            eq.status in (EquipmentStatus.WARNING, EquipmentStatus.CRITICAL)
            or (days_until is not None and days_until <= 60)
        )
        if is_due_soon:
            maintenance.append(
                {
                    "id": eq.asset_code,
                    "equipment": eq.equipment_type,
                    "location": location,
                    "dueDate": _fmt_short_date(due),
                    "daysUntil": days_until,
                }
            )
        else:
            healthy.append(
                {
                    "id": eq.asset_code,
                    "equipment": eq.equipment_type,
                    "location": location,
                    "dueDate": _fmt_short_date(due),
                }
            )

    maintenance.sort(key=lambda item: (item["daysUntil"] is None, item["daysUntil"] if item["daysUntil"] is not None else 9999))

    return {
        "building": building_name,
        "manager": manager_name,
        "date": today_label,
        "history": [],
        "incidents": incidents,
        "maintenance": maintenance,
        "healthy": healthy,
    }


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
        "elaborating_entity": "SOTER · ENGENHARIA",
        "elaboration_date": f"{months_pt[now.month - 1]} {now.year}",
        "edition": f"N.º 1 de {now.year}",
        "records_by_group": grouped,
    }
