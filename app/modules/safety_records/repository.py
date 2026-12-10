"""Camada de acesso a dados (Repository) do módulo `safety_records`."""

from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.modules.alerts.models import Alert, AlertStatus, AlertType
from app.modules.documents.models import Document
from app.modules.equipments.models import Equipment, EquipmentStatus
from app.modules.maintenance.models import EquipmentMaintenancePlan, PlanStatus
from app.modules.organizations.models import Building
from app.modules.safety_records.models import (
    Anomaly,
    DocumentRole,
    EquipmentDocument,
    InterventionResult,
    MaintenanceIntervention,
    RecordLinkType,
    RSGroup,
    RecordStatus,
    SafetyRecord,
    SafetyRecordDocument,
    SafetyRecordLink,
)


class SafetyRecordRepository:
    """Operações de leitura e escrita para Registos de Segurança (RS 1–RS 10)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_default_building(self) -> Building | None:
        return self.db.scalar(select(Building).order_by(Building.created_at.asc()))

    def get_building_by_id(self, building_id: uuid.UUID) -> Building | None:
        return self.db.get(Building, building_id)

    def get_equipments_by_ids(self, ids: list[uuid.UUID]) -> list[Equipment]:
        if not ids:
            return []
        stmt = select(Equipment).where(Equipment.id.in_(ids))
        return list(self.db.scalars(stmt).all())

    def get_equipments_by_codes(self, codes: list[str]) -> list[Equipment]:
        if not codes:
            return []
        normalized = [c.strip().upper() for c in codes if c.strip()]
        if not normalized:
            return []
        stmt = select(Equipment).where(func.upper(Equipment.asset_code).in_(normalized))
        return list(self.db.scalars(stmt).all())

    def get_document_by_id(self, doc_id: uuid.UUID) -> Document | None:
        return self.db.get(Document, doc_id)

    def next_record_number(self, building_id: uuid.UUID, rs_group: RSGroup) -> str:
        year = datetime.now(timezone.utc).year
        prefix = f"{rs_group.value}-{year}-"
        count = self.db.scalar(
            select(func.count(SafetyRecord.id)).where(
                SafetyRecord.building_id == building_id,
                SafetyRecord.rs_group == rs_group,
                SafetyRecord.record_number.like(f"{prefix}%"),
            )
        )
        seq = (count or 0) + 1
        candidate = f"{prefix}{seq:04d}"
        while self.db.scalar(
            select(SafetyRecord.id).where(
                SafetyRecord.building_id == building_id,
                SafetyRecord.record_number == candidate,
            )
        ):
            seq += 1
            candidate = f"{prefix}{seq:04d}"
        return candidate

    def create_rs5_record(
        self,
        *,
        entity_id: uuid.UUID,
        building_id: uuid.UUID,
        record_number: str,
        title: str,
        description: str,
        installation_name: str,
        occurred_at: datetime,
        intervener_name: str,
        report_reference: str | None,
        observations: str | None,
        details: dict | None,
        equipments: list[Equipment],
        tech_doc_id: uuid.UUID,
        term_doc_id: uuid.UUID,
    ) -> SafetyRecord:
        record = SafetyRecord(
            entity_id=entity_id,
            building_id=building_id,
            rs_group=RSGroup.RS5,
            record_number=record_number,
            report_reference=report_reference or record_number,
            installation_name=installation_name,
            title=title,
            description=description,
            occurred_at=occurred_at,
            intervener_name=intervener_name,
            intervener_role="Técnico / Empresa de Manutenção",
            observations=observations,
            status=RecordStatus.VALIDATED,
            details=details,
        )
        self.db.add(record)
        self.db.flush()

        now = datetime.now(timezone.utc)
        performed_date = occurred_at.date()
        due_window_cutoff = max(performed_date, date.today()) + timedelta(days=60)
        resolved_alert_types = (
            AlertType.CRITICAL_ANOMALY,
            AlertType.MAINTENANCE_DUE_60D,
            AlertType.MAINTENANCE_DUE_30D,
            AlertType.MAINTENANCE_DUE_15D,
            AlertType.MAINTENANCE_DUE_7D,
            AlertType.MAINTENANCE_DUE_TODAY,
            AlertType.MAINTENANCE_OVERDUE,
            AlertType.MISSING_INFO,
        )

        for eq in equipments:
            # Renova os planos de manutenção vencidos, a vencer (<= 60 dias) ou sem data
            plans = list(
                self.db.scalars(
                    select(EquipmentMaintenancePlan)
                    .options(selectinload(EquipmentMaintenancePlan.operation))
                    .where(EquipmentMaintenancePlan.equipment_id == eq.id)
                ).all()
            )
            renewed_dates: list[date] = []
            for plan in plans:
                periodicity_days = (
                    plan.custom_periodicity_days
                    or (plan.operation.default_periodicity_days if plan.operation else None)
                    or 365
                )
                if plan.next_due_date is None or plan.next_due_date <= due_window_cutoff:
                    plan.next_due_date = performed_date + timedelta(days=periodicity_days)
                plan.last_validated_at = occurred_at
                plan.status = PlanStatus.UP_TO_DATE
                if plan.next_due_date is not None:
                    renewed_dates.append(plan.next_due_date)

            next_due = min(renewed_dates) if renewed_dates else (performed_date + timedelta(days=365))
            if eq.next_maintenance_date is None or eq.next_maintenance_date <= due_window_cutoff:
                eq.next_maintenance_date = next_due

            eq.last_maintenance_date = performed_date
            eq.status = EquipmentStatus.OK

            self.db.add(
                MaintenanceIntervention(
                    safety_record_id=record.id,
                    equipment_id=eq.id,
                    result=InterventionResult.APPROVED,
                    is_validated=True,
                    validated_at=now,
                    next_recommended_date=eq.next_maintenance_date,
                    notes=description,
                )
            )

            # Fecha automaticamente anomalias (RS 3) abertas deste equipamento e encadeia RS 5 -> RS 3
            open_anomalies = self.db.execute(
                select(Anomaly, SafetyRecord)
                .join(SafetyRecord, Anomaly.safety_record_id == SafetyRecord.id)
                .where(
                    Anomaly.equipment_id == eq.id,
                    SafetyRecord.status.in_([RecordStatus.OPEN, RecordStatus.IN_PROGRESS]),
                )
            ).all()
            for anomaly, open_rs3 in open_anomalies:
                anomaly.resolved_at = now
                anomaly.resolution_notes = description
                open_rs3.status = RecordStatus.CLOSED
                existing_link = self.db.scalar(
                    select(SafetyRecordLink).where(
                        SafetyRecordLink.source_record_id == record.id,
                        SafetyRecordLink.target_record_id == open_rs3.id,
                        SafetyRecordLink.relation_type == RecordLinkType.RESOLVES,
                    )
                )
                if not existing_link:
                    self.db.add(
                        SafetyRecordLink(
                            source_record_id=record.id,
                            target_record_id=open_rs3.id,
                            relation_type=RecordLinkType.RESOLVES,
                            notes=f"Resolvido por {record.record_number}",
                        )
                    )

            # Resolve alertas ativos de anomalia e de vencimento de manutenção deste equipamento
            active_alerts = list(
                self.db.scalars(
                    select(Alert).where(
                        Alert.equipment_id == eq.id,
                        Alert.status == AlertStatus.ACTIVE,
                        Alert.alert_type.in_(resolved_alert_types),
                    )
                ).all()
            )
            for alert in active_alerts:
                alert.status = AlertStatus.RESOLVED
                alert.resolved_at = now

            for doc_id in (tech_doc_id, term_doc_id):
                existing_eq_doc = self.db.scalar(
                    select(EquipmentDocument).where(
                        EquipmentDocument.equipment_id == eq.id,
                        EquipmentDocument.document_id == doc_id,
                    )
                )
                if not existing_eq_doc:
                    self.db.add(EquipmentDocument(equipment_id=eq.id, document_id=doc_id))

        self.db.add(
            SafetyRecordDocument(
                safety_record_id=record.id,
                document_id=tech_doc_id,
                role=DocumentRole.PRIMARY_REPORT,
            )
        )
        if term_doc_id != tech_doc_id:
            self.db.add(
                SafetyRecordDocument(
                    safety_record_id=record.id,
                    document_id=term_doc_id,
                    role=DocumentRole.RESPONSIBILITY_TERM,
                )
            )

        self.db.commit()
        self.db.refresh(record)
        return record

    def create_rs7_record(
        self,
        *,
        entity_id: uuid.UUID,
        building_id: uuid.UUID,
        record_number: str,
        title: str,
        description: str,
        installation_name: str,
        location_text: str | None,
        occurred_at: datetime,
        intervener_name: str | None,
        observations: str | None,
        details: dict,
        firefighters_called: bool = False,
        rs8_record_number: str | None = None,
    ) -> tuple[SafetyRecord, SafetyRecord | None]:
        record = SafetyRecord(
            entity_id=entity_id,
            building_id=building_id,
            rs_group=RSGroup.RS7,
            record_number=record_number,
            report_reference=record_number,
            installation_name=installation_name,
            title=title,
            description=description,
            location_text=location_text,
            occurred_at=occurred_at,
            intervener_name=intervener_name,
            intervener_role="Gestor de Segurança" if intervener_name else None,
            observations=observations,
            status=RecordStatus.OPEN,
            details=details,
        )
        self.db.add(record)
        self.db.flush()

        rs8_record: SafetyRecord | None = None
        if firefighters_called and rs8_record_number:
            rs8_record = SafetyRecord(
                entity_id=entity_id,
                building_id=building_id,
                rs_group=RSGroup.RS8,
                record_number=rs8_record_number,
                report_reference=None,
                installation_name=installation_name,
                title=f"Laudo dos bombeiros — {title}"[:200],
                description=(
                    f"Pendente anexar relatório de intervenção dos bombeiros referente à ocorrência: {title}."
                ),
                location_text=location_text,
                occurred_at=occurred_at,
                started_at=occurred_at,
                intervener_name=intervener_name,
                intervener_role="Bombeiros / Emergência",
                status=RecordStatus.OPEN,
                details={
                    "origin_occurrence_id": str(record.id),
                    "origin_occurrence_number": record.record_number,
                    "pending_firefighter_report": True,
                },
            )
            self.db.add(rs8_record)
            self.db.flush()

            self.db.add(
                SafetyRecordLink(
                    source_record_id=rs8_record.id,
                    target_record_id=record.id,
                    relation_type=RecordLinkType.ORIGINATED_FROM,
                    notes="Acionamento de bombeiros na ocorrência",
                )
            )
            self.db.add(
                Alert(
                    entity_id=entity_id,
                    building_id=building_id,
                    alert_type=AlertType.MISSING_INFO,
                    status=AlertStatus.ACTIVE,
                    message=f"Anexar relatório de intervenção dos bombeiros — {title}",
                    triggered_at=occurred_at,
                )
            )

        self.db.commit()
        self.db.refresh(record)
        if rs8_record:
            self.db.refresh(rs8_record)
        return record, rs8_record

    def list_pending_firefighter_tasks(self) -> list[SafetyRecord]:
        stmt = (
            select(SafetyRecord)
            .where(
                SafetyRecord.rs_group == RSGroup.RS8,
                SafetyRecord.status == RecordStatus.OPEN,
            )
            .order_by(SafetyRecord.occurred_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_record_by_id(self, record_id: uuid.UUID) -> SafetyRecord | None:
        return self.db.get(SafetyRecord, record_id)

    def complete_rs8_firefighter_task(
        self,
        record: SafetyRecord,
        *,
        document_id: uuid.UUID,
        report_reference: str | None,
        ended_at: datetime | None,
        observations: str | None,
    ) -> SafetyRecord:
        if report_reference:
            record.report_reference = report_reference
        if ended_at:
            record.ended_at = ended_at
        if observations:
            record.observations = observations
        record.status = RecordStatus.VALIDATED
        details = dict(record.details or {})
        details["pending_firefighter_report"] = False
        details["firefighter_report_document_id"] = str(document_id)
        record.details = details

        existing_link = self.db.scalar(
            select(SafetyRecordDocument).where(
                SafetyRecordDocument.safety_record_id == record.id,
                SafetyRecordDocument.document_id == document_id,
            )
        )
        if not existing_link:
            self.db.add(
                SafetyRecordDocument(
                    safety_record_id=record.id,
                    document_id=document_id,
                    role=DocumentRole.PRIMARY_REPORT,
                )
            )

        self.db.commit()
        self.db.refresh(record)
        return record
