"""Originais imutáveis, verificação de integridade e retenção de dez anos."""

import hashlib
from calendar import monthrange
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException, NotFoundError
from app.modules.documents.models import Document, ExtractionStatus
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import DocumentCreate, DocumentResponse

MAX_BYTES = 15 * 1024 * 1024


def retention_date(uploaded: date) -> date:
    year = uploaded.year + 10
    return date(year, uploaded.month, min(uploaded.day, monthrange(year, uploaded.month)[1]))


def validate_file(content: bytes) -> tuple[str, str]:
    if not content or len(content) > MAX_BYTES:
        raise AppException("Envie um ficheiro não vazio de até 15 MB.")
    if content.startswith(b"%PDF-"):
        extension, mime = ".pdf", "application/pdf"
    elif content.startswith(b"\xff\xd8\xff"):
        extension, mime = ".jpg", "image/jpeg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        extension, mime = ".png", "image/png"
    elif content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        extension, mime = ".webp", "image/webp"
    else:
        raise AppException("Formato não suportado. Envie PDF, JPEG, PNG ou WebP.")
    return extension, mime


class DocumentService:
    def __init__(self, db: Session) -> None:
        self.repository = DocumentRepository(db)

    def response(self, doc: Document) -> DocumentResponse:
        metadata = doc.extracted_data or {}
        return DocumentResponse(
            id=doc.id,
            title=doc.title or doc.file_name,
            document_type=doc.document_type,
            issued_at=doc.issued_at,
            issuer=metadata.get("issuer", ""),
            reference=doc.document_reference or "",
            equipment_codes=metadata.get("equipment_codes", []),
            summary=metadata.get("summary", ""),
            file_name=doc.file_name,
            file_size_bytes=doc.file_size_bytes or 0,
            sha256_hash=doc.sha256_hash or "",
            created_at=doc.created_at,
            retain_until=retention_date(doc.created_at.date()),
        )

    def list_all(self) -> list[DocumentResponse]:
        return [self.response(doc) for doc in self.repository.list_all()]

    def create(self, payload: DocumentCreate, filename: str, content: bytes) -> DocumentResponse:
        extension, mime = validate_file(content)
        if payload.issued_at > datetime.now(UTC).date():
            raise AppException("A data de emissão não pode estar no futuro.")
        root = Path(settings.UPLOADS_DIR).resolve() / "documents"
        root.mkdir(parents=True, exist_ok=True)
        doc_id = uuid4()
        path = root / f"{doc_id}{extension}"
        with path.open("xb") as file:
            file.write(content)
        # Nenhuma operação de exclusão/substituição é exposta para documentos arquivados.
        doc = Document(
            id=doc_id,
            title=payload.title,
            document_type=payload.document_type,
            document_reference=payload.reference,
            issued_at=payload.issued_at,
            file_name=Path(filename.replace("\\", "/")).name[:255] or f"documento{extension}",
            file_path=str(path),
            mime_type=mime,
            file_size_bytes=len(content),
            sha256_hash=hashlib.sha256(content).hexdigest(),
            extraction_status=ExtractionStatus.NOT_APPLICABLE,
            extracted_data={
                "source": "manual",
                "issuer": payload.issuer,
                "summary": payload.summary,
                "equipment_codes": list(
                    dict.fromkeys(
                        code.strip() for code in payload.equipment_codes.split(",") if code.strip()
                    )
                ),
            },
        )
        # Em falha de banco, preserva-se o original para recuperação (não confirmado à UI).
        return self.response(self.repository.save(doc))

    def download(self, document_id: UUID) -> Document:
        doc = self.repository.get(document_id)
        if not doc:
            raise NotFoundError("Documento não encontrado.")
        path = Path(doc.file_path).resolve()
        uploads_root = Path(settings.UPLOADS_DIR).resolve()
        if not path.is_relative_to(uploads_root) or not path.is_file():
            raise NotFoundError("Original indisponível. Solicite recuperação do arquivo.")
        if doc.sha256_hash and hashlib.sha256(path.read_bytes()).hexdigest() != doc.sha256_hash:
            raise AppException("Falha na verificação de integridade do original.", status_code=409)
        return doc
