"""Camada de acesso a dados (Repository) do módulo `alerts`."""

from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modules.alerts.models import Alert, AlertStatus, AlertType
from app.modules.equipments.models import Equipment
from app.modules.organizations.models import Building


class AlertRepository:
    """Queries e persistência de notificações e alertas."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def count_all(self) -> int:
        return self.db.scalar(select(func.count()).select_from(Alert)) or 0

    def list_alerts(
        self, *, include_resolved: bool = False, limit: int = 30
    ) -> list[tuple[Alert, Building | None, Equipment | None]]:
        filters = []
        if not include_resolved:
            filters.append(Alert.status != AlertStatus.RESOLVED)

        unread_order = case((Alert.status == AlertStatus.ACTIVE, 0), else_=1)
        stmt = (
            select(Alert, Building, Equipment)
            .outerjoin(Building, Alert.building_id == Building.id)
            .outerjoin(Equipment, Alert.equipment_id == Equipment.id)
            .where(*filters)
            .order_by(unread_order.asc(), Alert.triggered_at.desc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).all())

    def get_by_id(self, alert_id: uuid.UUID) -> Alert | None:
        return self.db.get(Alert, alert_id)

    def mark_as_acknowledged(self, alert: Alert) -> Alert:
        if alert.status == AlertStatus.ACTIVE:
            alert.status = AlertStatus.ACKNOWLEDGED
            self.db.commit()
            self.db.refresh(alert)
        return alert

    def mark_all_as_acknowledged(self) -> int:
        active_alerts = list(
            self.db.scalars(select(Alert).where(Alert.status == AlertStatus.ACTIVE)).all()
        )
        for alert in active_alerts:
            alert.status = AlertStatus.ACKNOWLEDGED
        if active_alerts:
            self.db.commit()
        return len(active_alerts)

    def seed_sample_alerts_if_possible(self) -> int:
        """Cria notificações de teste realistas caso o banco já tenha edifício/equipamentos e 0 alertas."""
        building = self.db.scalar(select(Building).order_by(Building.created_at.asc()))
        if not building:
            return 0

        equipments = list(
            self.db.scalars(
                select(Equipment)
                .where(Equipment.building_id == building.id)
                .order_by(Equipment.asset_code.asc())
                .limit(3)
            ).all()
        )
        eq_first = equipments[0] if len(equipments) >= 1 else None
        eq_second = equipments[1] if len(equipments) >= 2 else eq_first

        now = datetime.now(timezone.utc)
        samples = [
            Alert(
                entity_id=building.entity_id,
                building_id=building.id,
                equipment_id=eq_first.id if eq_first else None,
                alert_type=AlertType.CRITICAL_ANOMALY,
                status=AlertStatus.ACTIVE,
                message=(
                    f"Nova anomalia reportada no equipamento {eq_first.asset_code} — verificar lacre e pressão."
                    if eq_first
                    else "Nova anomalia crítica reportada no edifício — verificação necessária."
                ),
                triggered_at=now - timedelta(minutes=18),
            ),
            Alert(
                entity_id=building.entity_id,
                building_id=building.id,
                equipment_id=eq_second.id if eq_second else None,
                alert_type=AlertType.MAINTENANCE_DUE_60D,
                status=AlertStatus.ACTIVE,
                message=(
                    f"Manutenção periódica do {eq_second.asset_code} vence dentro de 2 meses — agendar intervenção."
                    if eq_second
                    else "Manutenção periódica vence dentro de 2 meses — agendar com empresa certificada."
                ),
                triggered_at=now - timedelta(hours=3),
            ),
            Alert(
                entity_id=building.entity_id,
                building_id=building.id,
                equipment_id=eq_first.id if eq_first else None,
                alert_type=AlertType.MISSING_INFO,
                status=AlertStatus.ACTIVE,
                message="Falta anexar o termo de responsabilidade da última inspeção preventiva.",
                triggered_at=now - timedelta(days=1),
            ),
        ]
        self.db.add_all(samples)
        self.db.commit()
        return len(samples)
