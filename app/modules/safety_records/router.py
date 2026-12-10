"""Rotas HTTP da API v1 para criação de Registos de Segurança (RS 5 e RS 7)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.safety_records.schemas import (
    RS5MaintenanceCreate,
    RS5MaintenanceResponse,
    RS7OccurrenceCreate,
    RS7OccurrenceResponse,
)
from app.modules.safety_records.service import SafetyRecordService

router = APIRouter(prefix="/safety-records", tags=["Safety Records (RS 1-10)"])


def get_safety_record_service(db: Session = Depends(get_db)) -> SafetyRecordService:
    return SafetyRecordService(db)


@router.post(
    "/rs5",
    response_model=RS5MaintenanceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registar manutenção periódica ou corretiva (RS 5) com documentos obrigatórios",
)
def create_rs5_maintenance(
    payload: RS5MaintenanceCreate,
    service: SafetyRecordService = Depends(get_safety_record_service),
) -> RS5MaintenanceResponse:
    return service.create_rs5_maintenance(payload)


@router.post(
    "/rs7",
    response_model=RS7OccurrenceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registar ocorrência de segurança contra incêndio (RS 7) com equipamentos relacionados",
)
def create_rs7_occurrence(
    payload: RS7OccurrenceCreate,
    service: SafetyRecordService = Depends(get_safety_record_service),
) -> RS7OccurrenceResponse:
    return service.create_rs7_occurrence(payload)
