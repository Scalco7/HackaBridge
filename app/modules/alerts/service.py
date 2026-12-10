"""Camada de regras de negócio (Service) do módulo `alerts`."""

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.alerts.models import Alert, AlertStatus, AlertType
from app.modules.alerts.repository import AlertRepository
from app.modules.alerts.schemas import AlertItemResponse, AlertListResponse

ALERT_TITLES: dict[AlertType, str] = {
    AlertType.MAINTENANCE_DUE_60D: "Manutenção em 2 meses",
    AlertType.MAINTENANCE_DUE_30D: "Manutenção em 30 dias",
    AlertType.MAINTENANCE_DUE_15D: "Manutenção em 15 dias",
    AlertType.MAINTENANCE_DUE_7D: "Manutenção em 7 dias",
    AlertType.MAINTENANCE_DUE_TODAY: "Manutenção vence hoje",
    AlertType.MAINTENANCE_OVERDUE: "Manutenção vencida",
    AlertType.MISSING_INFO: "Informação em falta",
    AlertType.CRITICAL_ANOMALY: "Anomalia crítica",
}

CRITICAL_TYPES = {
    AlertType.CRITICAL_ANOMALY,
    AlertType.MAINTENANCE_OVERDUE,
    AlertType.MAINTENANCE_DUE_TODAY,
}


class AlertService:
    """Gestão de notificações e alertas para o header da plataforma."""

    def __init__(self, db: Session) -> None:
        self.repository = AlertRepository(db)

    def _to_item(self, alert: Alert, building=None, equipment=None) -> AlertItemResponse:
        tone = "critical" if alert.alert_type in CRITICAL_TYPES else "warning"
        equipment_url = None
        if equipment:
            key = equipment.qr_code or str(equipment.public_token)
            equipment_url = f"/p/equipment/{key}"

        return AlertItemResponse(
            id=alert.id,
            alert_type=alert.alert_type,
            status=alert.status,
            tone=tone,
            title=ALERT_TITLES.get(alert.alert_type, "Alerta"),
            message=alert.message,
            building_name=building.name if building else None,
            equipment_code=equipment.asset_code if equipment else None,
            equipment_type=equipment.equipment_type if equipment else None,
            equipment_url=equipment_url,
            triggered_at=alert.triggered_at,
            is_unread=alert.status == AlertStatus.ACTIVE,
        )

    def list_alerts(self, *, auto_seed_demo: bool = True) -> AlertListResponse:
        if auto_seed_demo and self.repository.count_all() == 0:
            self.repository.seed_sample_alerts_if_possible()

        rows = self.repository.list_alerts(include_resolved=False)
        items = [self._to_item(alert, building, equipment) for alert, building, equipment in rows]
        unread_count = sum(1 for item in items if item.is_unread)
        return AlertListResponse(unread_count=unread_count, items=items)

    def mark_as_read(self, alert_id: uuid.UUID) -> AlertItemResponse:
        alert = self.repository.get_by_id(alert_id)
        if not alert:
            raise NotFoundError(f"Notificação {alert_id} não encontrada.")
        updated = self.repository.mark_as_acknowledged(alert)
        return self._to_item(updated)

    def mark_all_as_read(self) -> int:
        return self.repository.mark_all_as_acknowledged()
