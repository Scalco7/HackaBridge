"""Camada de acesso a dados (Repository) do módulo `equipments`."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.alerts.models import Alert, AlertStatus, AlertType
from app.modules.documents.models import Document, DocumentType, ExtractionStatus
from app.modules.equipments.models import Equipment, EquipmentStatus, SafetySystem, SystemType
from app.modules.equipments.schemas import EquipmentCreate, EquipmentUpdate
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
        self,
        *,
        building_id: uuid.UUID | None = None,
        floor_id: uuid.UUID | None = None,
        zone_id: uuid.UUID | None = None,
        status: EquipmentStatus | None = None,
        search: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[tuple[Equipment, Building | None, SafetySystem | None, Floor | None, Zone | None]], int]:
        filters = []
        if building_id:
            filters.append(Equipment.building_id == building_id)
        if floor_id:
            filters.append(Equipment.floor_id == floor_id)
        if zone_id:
            filters.append(Equipment.zone_id == zone_id)
        if status:
            filters.append(Equipment.status == status)
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Equipment.asset_code.ilike(term),
                    Equipment.equipment_type.ilike(term),
                    Equipment.serial_number.ilike(term),
                    Equipment.location_description.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(Equipment).where(*filters)
        total = self.db.scalar(count_stmt) or 0

        stmt = (
            select(Equipment, Building, SafetySystem, Floor, Zone)
            .outerjoin(Building, Equipment.building_id == Building.id)
            .outerjoin(SafetySystem, Equipment.system_id == SafetySystem.id)
            .outerjoin(Floor, Equipment.floor_id == Floor.id)
            .outerjoin(Zone, Equipment.zone_id == Zone.id)
            .where(*filters)
            .order_by(Equipment.asset_code.asc())
            .offset(skip)
            .limit(limit)
        )
        rows = list(self.db.execute(stmt).all())
        return rows, total

    def get_by_id(self, equipment_id: uuid.UUID) -> Equipment | None:
        return self.db.get(Equipment, equipment_id)

    def get_by_building_and_asset_code(
        self, building_id: uuid.UUID, asset_code: str
    ) -> Equipment | None:
        stmt = select(Equipment).where(
            Equipment.building_id == building_id,
            func.lower(Equipment.asset_code) == asset_code.strip().lower(),
        )
        return self.db.scalar(stmt)

    def create(self, data: EquipmentCreate) -> Equipment:
        equipment = Equipment(**data.model_dump())
        self.db.add(equipment)
        self.db.commit()
        self.db.refresh(equipment)
        return equipment

    def update(self, equipment: Equipment, data: EquipmentUpdate) -> Equipment:
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(equipment, field, value)
        self.db.commit()
        self.db.refresh(equipment)
        return equipment

    def get_form_options(
        self,
    ) -> tuple[list[Building], list[SafetySystem], list[Floor], list[Zone], list[Equipment]]:
        buildings = list(self.db.scalars(select(Building).order_by(Building.name.asc())).all())
        systems = list(self.db.scalars(select(SafetySystem).order_by(SafetySystem.name.asc())).all())

        # Garante que todo edifício (incluindo o edifício padrão criado via arquivo documental)
        # possua sistemas de segurança base para seleção no formulário de equipamentos.
        buildings_with_systems = {s.building_id for s in systems}
        default_system_defs = [
            (SystemType.EXTINGUISHER, "Extintores Portáteis"),
            (SystemType.HOSE_REEL_RIA, "Redes de Incêndio Armadas (Carretéis)"),
            (SystemType.SADI, "Deteção de Incêndio (SADI)"),
            (SystemType.TECHNICAL_INSTALLATION, "Portas Corta-Fogo e Instalações Técnicas"),
            (SystemType.OTHER, "Outros Equipamentos de Segurança"),
        ]
        created_any = False
        for building in buildings:
            if building.id not in buildings_with_systems:
                for sys_type, sys_name in default_system_defs:
                    self.db.add(
                        SafetySystem(
                            building_id=building.id,
                            system_type=sys_type,
                            name=sys_name,
                        )
                    )
                created_any = True

        if created_any:
            self.db.commit()
            systems = list(self.db.scalars(select(SafetySystem).order_by(SafetySystem.name.asc())).all())

        floors = list(self.db.scalars(select(Floor).order_by(Floor.level_number.asc())).all())
        zones = list(self.db.scalars(select(Zone).order_by(Zone.name.asc())).all())
        parent_equipments = list(
            self.db.scalars(
                select(Equipment).order_by(Equipment.asset_code.asc())
            ).all()
        )
        return buildings, systems, floors, zones, parent_equipments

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
        self.db.flush()

        # Gera automaticamente um alerta no header do gestor para a nova anomalia RS 3
        self.db.add(
            Alert(
                entity_id=entity_id,
                building_id=equipment.building_id,
                equipment_id=equipment.id,
                anomaly_id=anomaly.id,
                alert_type=AlertType.CRITICAL_ANOMALY,
                status=AlertStatus.ACTIVE,
                message=f"[{equipment.asset_code}] Nova anomalia ({record_number}): {title}",
                triggered_at=now,
            )
        )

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
