"""Camada de acesso a dados (Repository) do módulo `equipments`."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.documents.models import Document, DocumentType, ExtractionStatus
from app.modules.equipments.models import Equipment, SafetySystem
from app.modules.equipments.schemas import EquipmentCreate
from app.modules.maintenance.models import EquipmentMaintenancePlan, MaintenanceOperation
from app.modules.organizations.models import Building, ExternalCompany, Floor, Zone
from app.modules.safety_records.models import (
    Anomaly,
    DocumentRole,
    EquipmentDocument,
    MaintenanceIntervention,
    RecordStatus,
    RSGroup,
    SafetyRecord,
    SafetyRecordDocument,
)
from app.modules.users.models import User


class EquipmentRepository:
    """Queries e persistência relacionadas a equipamentos e sua visão pública."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(
        self, building_id: uuid.UUID | None = None, skip: int = 0, limit: int = 20
    ) -> tuple[list[Equipment], int]:
        base_stmt = select(Equipment)
        count_stmt = select(func.count()).select_from(Equipment)
        if building_id:
            base_stmt = base_stmt.where(Equipment.building_id == building_id)
            count_stmt = count_stmt.where(Equipment.building_id == building_id)

        total = self.db.scalar(count_stmt) or 0
        items = list(
            self.db.scalars(base_stmt.order_by(Equipment.asset_code.asc()).offset(skip).limit(limit)).all()
        )
        return items, total

    def create(self, data: EquipmentCreate) -> Equipment:
        equipment = Equipment(**data.model_dump())
        self.db.add(equipment)
        self.db.commit()
        self.db.refresh(equipment)
        return equipment

    def get_by_public_token(self, public_token: uuid.UUID) -> Equipment | None:
        stmt = select(Equipment).where(Equipment.public_token == public_token)
        return self.db.scalar(stmt)

    def get_by_qr_code(self, qr_code: str) -> Equipment | None:
        stmt = select(Equipment).where(Equipment.qr_code == qr_code)
        return self.db.scalar(stmt)

    def get_context_names(
        self, equipment: Equipment
    ) -> tuple[Building | None, SafetySystem | None, Floor | None, Zone | None]:
        building = self.db.get(Building, equipment.building_id)
        system = self.db.get(SafetySystem, equipment.system_id)
        floor = self.db.get(Floor, equipment.floor_id) if equipment.floor_id else None
        zone = self.db.get(Zone, equipment.zone_id) if equipment.zone_id else None
        return building, system, floor, zone

    def list_maintenance_plans(self, equipment_id: uuid.UUID) -> list[tuple[EquipmentMaintenancePlan, MaintenanceOperation]]:
        stmt = (
            select(EquipmentMaintenancePlan, MaintenanceOperation)
            .join(MaintenanceOperation, EquipmentMaintenancePlan.operation_id == MaintenanceOperation.id)
            .where(EquipmentMaintenancePlan.equipment_id == equipment_id)
            .order_by(EquipmentMaintenancePlan.next_due_date.asc().nulls_last())
        )
        return list(self.db.execute(stmt).all())

    def list_recent_validated_maintenances(
        self, equipment_id: uuid.UUID, limit: int = 8
    ) -> list[tuple[MaintenanceIntervention, SafetyRecord, MaintenanceOperation | None, ExternalCompany | None]]:
        stmt = (
            select(MaintenanceIntervention, SafetyRecord, MaintenanceOperation, ExternalCompany)
            .join(SafetyRecord, MaintenanceIntervention.safety_record_id == SafetyRecord.id)
            .outerjoin(MaintenanceOperation, MaintenanceIntervention.operation_id == MaintenanceOperation.id)
            .outerjoin(ExternalCompany, SafetyRecord.external_company_id == ExternalCompany.id)
            .where(
                MaintenanceIntervention.equipment_id == equipment_id,
                SafetyRecord.rs_group == RSGroup.RS5,
                MaintenanceIntervention.is_validated.is_(True),
            )
            .order_by(SafetyRecord.occurred_at.desc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).all())

    def count_open_anomalies(self, equipment_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(Anomaly)
            .join(SafetyRecord, Anomaly.safety_record_id == SafetyRecord.id)
            .where(
                Anomaly.equipment_id == equipment_id,
                SafetyRecord.status.in_([RecordStatus.OPEN, RecordStatus.IN_PROGRESS]),
            )
        )
        return self.db.scalar(stmt) or 0

    def get_user_by_email(self, email: str) -> User | None:
        stmt = select(User).where(func.lower(User.email) == email.strip().lower())
        return self.db.scalar(stmt)

    def create_public_rs3_anomaly(
        self,
        *,
        equipment: Equipment,
        entity_id: uuid.UUID,
        title: str,
        description: str | None,
        severity,
        is_guest_report: bool = True,
        created_by_user_id: uuid.UUID | None = None,
        reporter_name: str | None = None,
        reporter_contact: str | None = None,
        photo_meta: dict | None = None,
    ) -> SafetyRecord:
        now = datetime.now(timezone.utc)
        short_suffix = uuid.uuid4().hex[:6].upper()
        record_number = f"RS3-{now.year}-{short_suffix}"

        record = SafetyRecord(
            entity_id=entity_id,
            building_id=equipment.building_id,
            floor_id=equipment.floor_id,
            zone_id=equipment.zone_id,
            rs_group=RSGroup.RS3,
            record_number=record_number,
            installation_name=equipment.asset_code,
            title=title,
            description=description,
            location_text=equipment.location_description,
            occurred_at=now,
            created_by_user_id=created_by_user_id,
            is_guest_report=is_guest_report,
            reporter_name=reporter_name or ("Visitante" if is_guest_report else "Funcionário"),
            reporter_contact=reporter_contact,
            status=RecordStatus.OPEN,
        )
        self.db.add(record)
        self.db.flush()

        anomaly = Anomaly(
            safety_record_id=record.id,
            equipment_id=equipment.id,
            severity=severity,
            detected_at=now,
        )
        self.db.add(anomaly)

        if photo_meta:
            doc = Document(
                entity_id=entity_id,
                building_id=equipment.building_id,
                document_type=DocumentType.PHOTO_EVIDENCE,
                title=f"Foto anomalia {record_number}",
                file_name=photo_meta["file_name"],
                file_path=photo_meta["file_path"],
                mime_type=photo_meta["mime_type"],
                file_size_bytes=photo_meta["file_size_bytes"],
                sha256_hash=photo_meta["sha256_hash"],
                extraction_status=ExtractionStatus.NOT_APPLICABLE,
                uploaded_by_user_id=created_by_user_id,
            )
            self.db.add(doc)
            self.db.flush()

            self.db.add(
                SafetyRecordDocument(
                    safety_record_id=record.id,
                    document_id=doc.id,
                    role=DocumentRole.EVIDENCE,
                )
            )
            self.db.add(
                EquipmentDocument(
                    equipment_id=equipment.id,
                    document_id=doc.id,
                )
            )

        self.db.commit()
        self.db.refresh(record)
        return record
