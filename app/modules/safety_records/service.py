"""Camada de regras de negócio (Service) do módulo `safety_records`."""

from datetime import datetime, time, timezone
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import AppException, NotFoundError
from app.modules.equipments.models import Equipment
from app.modules.safety_records.models import RSGroup
from app.modules.safety_records.repository import SafetyRecordRepository
from app.modules.safety_records.schemas import (
    FirefighterTaskItem,
    RS5MaintenanceCreate,
    RS5MaintenanceResponse,
    RS7EquipmentItemResponse,
    RS7OccurrenceCreate,
    RS7OccurrenceResponse,
    RS8FirefighterComplete,
    RS8FirefighterCompleteResponse,
)


class SafetyRecordService:
    """Regras de negócio para criação de registos RS 5 e RS 7."""

    def __init__(self, db: Session) -> None:
        self.repository = SafetyRecordRepository(db)

    def create_rs5_maintenance(self, payload: RS5MaintenanceCreate) -> RS5MaintenanceResponse:
        if not payload.equipment_ids and not payload.equipment_codes:
            raise AppException("Selecione pelo menos um equipamento para registar a manutenção.")

        tech_doc = self.repository.get_document_by_id(payload.technical_report_document_id)
        if not tech_doc:
            raise NotFoundError("Laudo técnico obrigatório não encontrado no arquivo documental.")

        term_doc = self.repository.get_document_by_id(payload.responsibility_term_document_id)
        if not term_doc:
            raise NotFoundError("Termo de responsabilidade obrigatório não encontrado no arquivo documental.")

        equipments_by_id = self.repository.get_equipments_by_ids(payload.equipment_ids)
        equipments_by_code = self.repository.get_equipments_by_codes(payload.equipment_codes)

        unique_equipments: dict[str, Equipment] = {}
        for eq in [*equipments_by_id, *equipments_by_code]:
            unique_equipments[str(eq.id)] = eq
        equipments = list(unique_equipments.values())

        if equipments:
            building = self.repository.get_building_by_id(equipments[0].building_id)
            if not building:
                raise NotFoundError("Edifício do equipamento não encontrado.")
            building_id = building.id
            entity_id = building.entity_id
            codes = [eq.asset_code for eq in equipments]
        else:
            default_building = self.repository.get_default_building()
            if not default_building:
                raise NotFoundError("Nenhum edifício encontrado para associar o registo RS 5.")
            building_id = default_building.id
            entity_id = default_building.entity_id
            codes = [c.strip() for c in payload.equipment_codes if c.strip()]

        record_number = self.repository.next_record_number(building_id, RSGroup.RS5)
        kind_label = (
            "Manutenção periódica" if payload.maintenance_kind == "periodic" else "Manutenção corretiva"
        )
        codes_str = ", ".join(codes)
        title = f"{kind_label} — {codes_str}" if codes_str else kind_label

        obs_parts = [
            f"Materiais substituídos: {payload.materials.strip()}" if payload.materials and payload.materials.strip() else None,
            payload.observations.strip() if payload.observations and payload.observations.strip() else None,
        ]
        observations = "\n".join(p for p in obs_parts if p) or None

        occurred_dt = datetime.combine(payload.performed_at, time(12, 0), tzinfo=timezone.utc)
        record = self.repository.create_rs5_record(
            entity_id=entity_id,
            building_id=building_id,
            record_number=record_number,
            title=title[:200],
            description=payload.work_description.strip(),
            installation_name=codes_str[:150] or "Equipamentos SCIE",
            occurred_at=occurred_dt,
            intervener_name=payload.provider_name.strip(),
            report_reference=payload.report_reference.strip() if payload.report_reference else None,
            observations=observations,
            details={
                "maintenance_kind": payload.maintenance_kind,
                "equipment_codes": codes,
                "materials": payload.materials.strip() if payload.materials else None,
                "technical_report_document_id": str(tech_doc.id),
                "responsibility_term_document_id": str(term_doc.id),
            },
            equipments=equipments,
            tech_doc_id=tech_doc.id,
            term_doc_id=term_doc.id,
        )

        return RS5MaintenanceResponse(
            id=record.id,
            record_number=record.record_number,
            rs_group=record.rs_group.value,
            equipment_codes=codes,
            performed_at=payload.performed_at,
            provider_name=payload.provider_name.strip(),
            message=f"Manutenção registada com o protocolo {record.record_number}.",
        )

    def create_rs7_occurrence(self, payload: RS7OccurrenceCreate) -> RS7OccurrenceResponse:
        if not payload.equipments:
            raise AppException("Associe pelo menos um equipamento à ocorrência.")

        eq_ids = [item.equipment_id for item in payload.equipments]
        found_equipments = self.repository.get_equipments_by_ids(eq_ids)
        by_id = {eq.id: eq for eq in found_equipments}

        missing = [str(eid) for eid in eq_ids if eid not in by_id]
        if missing:
            raise NotFoundError(f"Equipamento(s) não encontrado(s): {', '.join(missing)}.")

        first_eq = by_id[eq_ids[0]]
        building = self.repository.get_building_by_id(first_eq.building_id)
        if not building:
            raise NotFoundError("Edifício do equipamento não encontrado.")
        building_id = building.id
        entity_id = building.entity_id

        record_number = self.repository.next_record_number(building_id, RSGroup.RS7)
        occurred_at = payload.occurred_at or datetime.now(timezone.utc)

        equipment_entries: list[RS7EquipmentItemResponse] = []
        details_equipments: list[dict[str, str]] = []
        codes: list[str] = []

        for item in payload.equipments:
            eq = by_id[item.equipment_id]
            clean_desc = item.description.strip()
            codes.append(eq.asset_code)
            equipment_entries.append(
                RS7EquipmentItemResponse(
                    equipment_id=eq.id,
                    asset_code=eq.asset_code,
                    equipment_type=eq.equipment_type,
                    description=clean_desc,
                )
            )
            details_equipments.append(
                {
                    "equipment_id": str(eq.id),
                    "asset_code": eq.asset_code,
                    "equipment_type": eq.equipment_type,
                    "description": clean_desc,
                }
            )

        codes_str = ", ".join(dict.fromkeys(codes))
        rs8_number = (
            self.repository.next_record_number(building_id, RSGroup.RS8)
            if payload.firefighters_called
            else None
        )
        record, rs8_record = self.repository.create_rs7_record(
            entity_id=entity_id,
            building_id=building_id,
            record_number=record_number,
            title=payload.title.strip(),
            description=payload.description.strip(),
            installation_name=codes_str[:150],
            location_text=payload.location_text.strip() if payload.location_text else None,
            occurred_at=occurred_at,
            intervener_name=payload.intervener_name.strip() if payload.intervener_name else None,
            observations=payload.observations.strip() if payload.observations else None,
            details={
                "equipments": details_equipments,
                "firefighters_called": payload.firefighters_called,
            },
            firefighters_called=payload.firefighters_called,
            rs8_record_number=rs8_number,
        )

        msg = f"Ocorrência registada ({record.record_number})."
        if rs8_record:
            msg = (
                f"Ocorrência registada ({record.record_number}). "
                "Tarefa criada para anexar o relatório de intervenção dos bombeiros."
            )

        return RS7OccurrenceResponse(
            id=record.id,
            record_number=record.record_number,
            rs_group=record.rs_group.value,
            title=record.title,
            occurred_at=record.occurred_at,
            firefighters_called=payload.firefighters_called,
            firefighter_task_id=rs8_record.id if rs8_record else None,
            firefighter_task_record_number=rs8_record.record_number if rs8_record else None,
            equipments=equipment_entries,
            message=msg,
        )

    def list_firefighter_tasks(self) -> list[FirefighterTaskItem]:
        rows = self.repository.list_pending_firefighter_tasks()
        return [
            FirefighterTaskItem(
                id=rec.id,
                record_number=rec.record_number,
                title=rec.title,
                description=rec.description,
                location=rec.location_text or rec.installation_name or "Edifício",
                occurred_at=rec.occurred_at,
                origin_occurrence_number=(rec.details or {}).get("origin_occurrence_number"),
                status=rec.status.value,
            )
            for rec in rows
        ]

    def complete_firefighter_task(
        self, record_id: uuid.UUID, payload: RS8FirefighterComplete
    ) -> RS8FirefighterCompleteResponse:
        record = self.repository.get_record_by_id(record_id)
        if not record or record.rs_group != RSGroup.RS8:
            raise NotFoundError("Tarefa de relatório dos bombeiros não encontrada.")

        doc = self.repository.get_document_by_id(payload.firefighter_report_document_id)
        if not doc:
            raise NotFoundError("Relatório de intervenção dos bombeiros não encontrado no arquivo documental.")

        updated = self.repository.complete_rs8_firefighter_task(
            record,
            document_id=doc.id,
            report_reference=payload.report_reference.strip() if payload.report_reference else doc.document_reference,
            ended_at=payload.ended_at,
            observations=payload.observations.strip() if payload.observations else None,
        )

        return RS8FirefighterCompleteResponse(
            id=updated.id,
            record_number=updated.record_number,
            rs_group=updated.rs_group.value,
            status=updated.status.value,
            document_id=doc.id,
            message="Relatório de intervenção dos bombeiros registado com sucesso.",
        )
