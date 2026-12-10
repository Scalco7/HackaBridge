"""Camada de regras de negócio (Service) do módulo `equipments`."""

import hashlib
from pathlib import Path
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException, NotFoundError
from app.modules.equipments.models import Equipment, EquipmentStatus
from app.modules.equipments.repository import EquipmentRepository
from app.modules.equipments.schemas import (
    EquipmentCreate,
    PublicAnomalyReportCreate,
    PublicAnomalyReportResponse,
    PublicEquipmentResponse,
    PublicMaintenanceEvent,
    PublicMaintenancePlanItem,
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

    def list_equipments(
        self, building_id: uuid.UUID | None = None, skip: int = 0, limit: int = 20
    ) -> tuple[list[Equipment], int]:
        return self.repository.list_all(building_id=building_id, skip=skip, limit=limit)

    def create_equipment(self, data: EquipmentCreate) -> Equipment:
        return self.repository.create(data)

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
