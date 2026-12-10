"""Upload, consulta e download do arquivo documental da demonstração."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.modules.documents.extraction_service import suggest_fields
from app.modules.documents.schemas import DocumentCreate, DocumentResponse
from app.modules.documents.service import MAX_BYTES, DocumentService

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/extract", response_model=dict[str, str])
def extract_document(file: UploadFile = File(...)) -> dict[str, str]:
    """Sugere campos sem persistir o documento; executa fora do event loop."""
    try:
        return suggest_fields(file.file.read(MAX_BYTES + 1))
    finally:
        file.file.close()


@router.get("", response_model=list[DocumentResponse])
def list_documents(db: Session = Depends(get_db)) -> list[DocumentResponse]:
    return DocumentService(db).list_all()


@router.post("", response_model=DocumentResponse, status_code=201)
async def upload_document(
    metadata: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    try:
        payload = DocumentCreate.model_validate_json(metadata)
    except ValidationError as exc:
        raise AppException(
            "Preencha título, tipo, emissão, emissor e resumo válidos.", 422
        ) from exc
    try:
        content = await file.read(MAX_BYTES + 1)
        return DocumentService(db).create(payload, file.filename or "documento", content)
    finally:
        await file.close()


@router.get("/{document_id}/download")
def download_document(
    document_id: UUID,
    inline: bool = False,
    db: Session = Depends(get_db),
) -> FileResponse:
    doc, file_path = DocumentService(db).get_download_target(document_id)
    return FileResponse(
        file_path,
        filename=doc.file_name,
        media_type=doc.mime_type,
        content_disposition_type="inline" if inline else "attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )
