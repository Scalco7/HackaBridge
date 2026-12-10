"""Camada de regras de negócio (Service) do módulo `equipments`."""

import hashlib
from pathlib import Path
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.modules.equipments.models import Equipment, EquipmentStatus
from app.modules.equipments.repository import EquipmentRepository
from app.modules.equipments.schemas import (
    BuildingOption,
    EquipmentCreate,
    EquipmentDetailResponse,
    EquipmentFormOptionsResponse,
    EquipmentResponse,
    EquipmentUpdate,
    FloorOption,
    ParentEquipmentOption,
    PublicAnomalyReportCreate,
    PublicAnomalyReportResponse,
    PublicEquipmentResponse,
    PublicMaintenanceEvent,
    PublicMaintenancePlanItem,
    SystemOption,
    ZoneOption,
)
from app.modules.safety_records.models import AnomalySeverity

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
MAX_PHOTO_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

STATUS_LABELS: dict[EquipmentStatus, str] = {
    EquipmentStatus.OK: "Em dia",
    EquipmentStatus.WARNING: "Manutenção próxima",
    EquipmentStatus.CRITICAL: "Atenção crítica",
    EquipmentStatus.INACTIVE: "Inativo",
}


class EquipmentService:
    """Regras de negócio de inventário e página pública de equipamentos."""

    def __init__(self, db: Session) -> None:
        self.repository = EquipmentRepository(db)

    def _to_detail_response(
        self, equipment: Equipment, building=None, system=None, floor=None, zone=None
    ) -> EquipmentDetailResponse:
        base = EquipmentResponse.model_validate(equipment).model_dump()
        public_key = equipment.qr_code or str(equipment.public_token)
        return EquipmentDetailResponse(
            **base,
            building_name=building.name if building else None,
            system_name=system.name if system else None,
            system_type=system.system_type if system else None,
            floor_name=floor.name if floor else None,
            zone_name=zone.name if zone else None,
            public_url=f"/p/equipment/{public_key}",
        )

    def list_equipments(
        self,
        *,
        building_id: uuid.UUID | None = None,
        floor_id: uuid.UUID | None = None,
        zone_id: uuid.UUID | None = None,
        status: EquipmentStatus | None = None,
        search: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[EquipmentDetailResponse], int]:
        rows, total = self.repository.list_all(
            building_id=building_id,
            floor_id=floor_id,
            zone_id=zone_id,
            status=status,
            search=search,
            skip=skip,
            limit=limit,
        )
        items = [
            self._to_detail_response(eq, building, system, floor, zone)
            for eq, building, system, floor, zone in rows
        ]
        return items, total

    def get_equipment_detail(self, equipment_id: uuid.UUID) -> EquipmentDetailResponse:
        equipment = self.repository.get_by_id(equipment_id)
        if not equipment:
            raise NotFoundError(f"Equipamento {equipment_id} não encontrado.")
        building, system, floor, zone = self.repository.get_context_names(equipment)
        return self._to_detail_response(equipment, building, system, floor, zone)

    def create_equipment(self, data: EquipmentCreate) -> EquipmentDetailResponse:
        if self.repository.get_by_building_and_asset_code(data.building_id, data.asset_code):
            raise ConflictError(
                f"Já existe um equipamento com o código '{data.asset_code}' neste edifício."
            )
        if data.qr_code and self.repository.get_by_qr_code(data.qr_code):
            raise ConflictError(f"O código QR '{data.qr_code}' já está em uso por outro equipamento.")

        equipment = self.repository.create(data)
        building, system, floor, zone = self.repository.get_context_names(equipment)
        return self._to_detail_response(equipment, building, system, floor, zone)

    def update_equipment(
        self, equipment_id: uuid.UUID, data: EquipmentUpdate
    ) -> EquipmentDetailResponse:
        equipment = self.repository.get_by_id(equipment_id)
        if not equipment:
            raise NotFoundError(f"Equipamento {equipment_id} não encontrado.")

        if data.parent_equipment_id and data.parent_equipment_id == equipment.id:
            raise AppException("Um equipamento não pode ser associado a si mesmo como central pai.")

        if data.asset_code and data.asset_code.strip().lower() != equipment.asset_code.lower():
            existing = self.repository.get_by_building_and_asset_code(
                equipment.building_id, data.asset_code
            )
            if existing and existing.id != equipment.id:
                raise ConflictError(
                    f"Já existe um equipamento com o código '{data.asset_code}' neste edifício."
                )

        if data.qr_code and data.qr_code != equipment.qr_code:
            existing_qr = self.repository.get_by_qr_code(data.qr_code)
            if existing_qr and existing_qr.id != equipment.id:
                raise ConflictError(
                    f"O código QR '{data.qr_code}' já está em uso por outro equipamento."
                )

        updated = self.repository.update(equipment, data)
        building, system, floor, zone = self.repository.get_context_names(updated)
        return self._to_detail_response(updated, building, system, floor, zone)

    def get_form_options(self) -> EquipmentFormOptionsResponse:
        buildings, systems, floors, zones, parents = self.repository.get_form_options()
        return EquipmentFormOptionsResponse(
            buildings=[BuildingOption(id=b.id, name=b.name, code=b.code) for b in buildings],
            systems=[
                SystemOption(
                    id=s.id, building_id=s.building_id, name=s.name, system_type=s.system_type
                )
                for s in systems
            ],
            floors=[
                FloorOption(
                    id=f.id, building_id=f.building_id, name=f.name, level_number=f.level_number
                )
                for f in floors
            ],
            zones=[
                ZoneOption(
                    id=z.id, building_id=z.building_id, floor_id=z.floor_id, name=z.name, code=z.code
                )
                for z in zones
            ],
            parent_equipments=[
                ParentEquipmentOption(
                    id=p.id,
                    building_id=p.building_id,
                    asset_code=p.asset_code,
                    equipment_type=p.equipment_type,
                )
                for p in parents
            ],
        )

    def _resolve_public_equipment(self, identifier: str) -> Equipment:
        """Resolve equipamento por UUID (`public_token`) ou string de `qr_code`."""
        equipment: Equipment | None = None
        try:
            token_uuid = uuid.UUID(identifier)
            equipment = self.repository.get_by_public_token(token_uuid)
        except ValueError:
            equipment = self.repository.get_by_qr_code(identifier)

        if not equipment or not equipment.is_public_visible:
            raise NotFoundError("Equipamento não encontrado ou indisponível para consulta pública.")
        return equipment

    def get_public_equipment(self, identifier: str) -> PublicEquipmentResponse:
        """Retorna apenas dados públicos (não sensíveis) para exibição na página pública/QR Code."""
        equipment = self._resolve_public_equipment(identifier)
        building, system, floor, zone = self.repository.get_context_names(equipment)
        if not building or not system:
            raise NotFoundError("Contexto do equipamento indisponível.")

        plans_rows = self.repository.list_maintenance_plans(equipment.id)
        maint_rows = self.repository.list_recent_validated_maintenances(equipment.id)
        open_anomalies = self.repository.count_open_anomalies(equipment.id)

        upcoming_plans = [
            PublicMaintenancePlanItem(
                operation_name=operation.name,
                technical_reference=operation.technical_reference,
                next_due_date=plan.next_due_date,
                status=plan.status,
            )
            for plan, operation in plans_rows
        ]

        recent_maintenances = [
            PublicMaintenanceEvent(
                occurred_at=record.occurred_at,
                title=record.title,
                operation_name=operation.name if operation else None,
                result=intervention.result,
                company_name=company.name if company else None,
            )
            for intervention, record, operation, company in maint_rows
        ]

        return PublicEquipmentResponse(
            public_token=equipment.public_token,
            asset_code=equipment.asset_code,
            serial_number=equipment.serial_number,
            equipment_type=equipment.equipment_type,
            system_type=system.system_type,
            system_name=system.name,
            brand=equipment.brand,
            model=equipment.model,
            specs=equipment.specs,
            building_name=building.name,
            floor_name=floor.name if floor else None,
            zone_name=zone.name if zone else None,
            location_description=equipment.location_description,
            status=equipment.status,
            status_label=STATUS_LABELS.get(equipment.status, equipment.status.value),
            manufacture_date=equipment.manufacture_date,
            installation_date=equipment.installation_date,
            last_maintenance_date=equipment.last_maintenance_date,
            next_maintenance_date=equipment.next_maintenance_date,
            open_anomalies_count=open_anomalies,
            upcoming_plans=upcoming_plans,
            recent_maintenances=recent_maintenances,
        )

    def report_public_anomaly(
        self, identifier: str, payload: PublicAnomalyReportCreate
    ) -> PublicAnomalyReportResponse:
        """Regista uma anomalia pública (RS 3) sem exigir autenticação."""
        equipment = self._resolve_public_equipment(identifier)
        building, _, _, _ = self.repository.get_context_names(equipment)
        if not building:
            raise NotFoundError("Edifício do equipamento não encontrado.")

        record = self.repository.create_public_rs3_anomaly(
            equipment=equipment,
            entity_id=building.entity_id,
            title=payload.title,
            description=payload.description,
            severity=payload.severity,
            reporter_name=payload.reporter_name,
            reporter_contact=payload.reporter_contact,
        )

        return PublicAnomalyReportResponse(
            record_number=record.record_number,
            status=record.status.value,
            message=(
                f"Ocorrência registada com o protocolo {record.record_number}. "
                "A equipa de segurança foi notificada."
            ),
        )

    def submit_field_anomaly_report(
        self,
        *,
        identifier: str,
        description: str,
        reporter_type: str = "guest",
        employee_email: str | None = None,
        photo_bytes: bytes | None = None,
        photo_filename: str | None = None,
        photo_content_type: str | None = None,
    ) -> PublicAnomalyReportResponse:
        """Fluxo simplificado de terreno (Visitante ou Funcionário) com descrição e foto opcional."""
        cleaned_desc = description.strip()
        if len(cleaned_desc) < 3:
            raise AppException("Por favor, descreva brevemente o problema encontrado.")

        equipment = self._resolve_public_equipment(identifier)
        building, _, _, _ = self.repository.get_context_names(equipment)
        if not building:
            raise NotFoundError("Edifício do equipamento não encontrado.")

        is_employee = reporter_type == "employee" and bool(employee_email and employee_email.strip())
        created_by_user_id = None
        reporter_name = "Visitante"
        reporter_contact = None

        if is_employee:
            normalized_email = employee_email.strip().lower()  # type: ignore[union-attr]
            reporter_contact = normalized_email
            user = self.repository.get_user_by_email(normalized_email)
            if user:
                created_by_user_id = user.id
                reporter_name = user.name
            else:
                reporter_name = normalized_email.split("@")[0]

        photo_meta: dict | None = None
        if photo_bytes:
            if len(photo_bytes) > MAX_PHOTO_SIZE_BYTES:
                raise AppException("A foto excede o limite de 10 MB.")

            mime_type = (photo_content_type or "image/jpeg").lower()
            if not mime_type.startswith("image/"):
                raise AppException("Envie apenas arquivos de imagem (JPG, PNG ou WebP).")

            ext = Path(photo_filename or "foto.jpg").suffix.lower()
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                ext = ".jpg"

            upload_dir = Path(settings.UPLOADS_DIR) / "anomalies"
            upload_dir.mkdir(parents=True, exist_ok=True)
            stored_name = f"{uuid.uuid4().hex}{ext}"
            stored_path = upload_dir / stored_name
            stored_path.write_bytes(photo_bytes)

            photo_meta = {
                "file_name": photo_filename or stored_name,
                "file_path": stored_path.as_posix(),
                "mime_type": mime_type,
                "file_size_bytes": len(photo_bytes),
                "sha256_hash": hashlib.sha256(photo_bytes).hexdigest(),
            }

        first_line = cleaned_desc.splitlines()[0].strip()
        title = first_line[:120] if len(first_line) <= 120 else f"{first_line[:117]}..."

        record = self.repository.create_public_rs3_anomaly(
            equipment=equipment,
            entity_id=building.entity_id,
            title=title,
            description=cleaned_desc,
            severity=AnomalySeverity.MEDIUM,
            is_guest_report=not is_employee,
            created_by_user_id=created_by_user_id,
            reporter_name=reporter_name,
            reporter_contact=reporter_contact,
            photo_meta=photo_meta,
        )

        return PublicAnomalyReportResponse(
            record_number=record.record_number,
            status=record.status.value,
            message=(
                f"Anomalia registada com o protocolo {record.record_number}. "
                "Obrigado por ajudar a manter o espaço seguro."
            ),
        )
