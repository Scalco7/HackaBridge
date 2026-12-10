"""Rotas HTTP do módulo `alerts` (notificações do header)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.alerts.schemas import AlertItemResponse, AlertListResponse
from app.modules.alerts.service import AlertService
from app.shared.schemas import MessageResponse

router = APIRouter(prefix="/alerts", tags=["Alerts"])


def get_alert_service(db: Session = Depends(get_db)) -> AlertService:
    """Fábrica de dependência para injetar AlertService nas rotas."""
    return AlertService(db)


@router.get("", response_model=AlertListResponse, summary="Listar notificações e contador de não lidas")
def list_alerts(service: AlertService = Depends(get_alert_service)) -> AlertListResponse:
    return service.list_alerts()


@router.post("/{alert_id}/read", response_model=AlertItemResponse, summary="Marcar notificação como visualizada")
def mark_alert_read(
    alert_id: uuid.UUID,
    service: AlertService = Depends(get_alert_service),
) -> AlertItemResponse:
    return service.mark_as_read(alert_id)


@router.post("/read-all", response_model=MessageResponse, summary="Marcar todas as notificações como visualizadas")
def mark_all_alerts_read(
    service: AlertService = Depends(get_alert_service),
) -> MessageResponse:
    count = service.mark_all_as_read()
    return MessageResponse(message=f"{count} notificação(ões) marcada(s) como visualizada(s).")
