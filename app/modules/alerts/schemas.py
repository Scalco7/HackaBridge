"""Schemas Pydantic do módulo `alerts` (notificações no header)."""

from datetime import datetime
import uuid

from pydantic import BaseModel

from app.modules.alerts.models import AlertStatus, AlertType


class AlertItemResponse(BaseModel):
    """Notificação exibida no sino de alertas do header."""

    id: uuid.UUID
    alert_type: AlertType
    status: AlertStatus
    tone: str  # "critical" | "warning" | "info"
    title: str
    message: str
    building_name: str | None = None
    equipment_code: str | None = None
    equipment_type: str | None = None
    equipment_url: str | None = None
    triggered_at: datetime
    is_unread: bool


class AlertListResponse(BaseModel):
    """Resposta da listagem de notificações com contador de não lidas."""

    unread_count: int
    items: list[AlertItemResponse]
