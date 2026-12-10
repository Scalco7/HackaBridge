"""Camada de acesso a dados (Repository) do módulo `safety_records`."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.documents.models import Document
from app.modules.equipments.models import Equipment
from app.modules.organizations.models import Building
from app.modules.safety_records.models import (
    DocumentRole,
    EquipmentDocument,
    InterventionResult,
    MaintenanceIntervention,
    RSGroup,
    RecordStatus,
    SafetyRecord,
    SafetyRecordDocument,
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

        for eq in equipments:
            self.db.add(
                MaintenanceIntervention(
                    safety_record_id=record.id,
                    equipment_id=eq.id,
                    result=InterventionResult.APPROVED,
                    is_validated=True,
                    validated_at=datetime.now(timezone.utc),
                    notes=description,
                )
            )
            eq.last_maintenance_date = occurred_at.date()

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
    ) -> SafetyRecord:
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
        self.db.commit()
        self.db.refresh(record)
        return record
