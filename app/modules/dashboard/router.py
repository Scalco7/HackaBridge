"""Rotas da demonstração do dashboard."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
STATIC = Path(__file__).resolve().parents[2] / "static"


@router.get("/", include_in_schema=False)
def dashboard_page() -> FileResponse:
    return FileResponse(STATIC / "dashboard/index.html")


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
