"""Originais imutáveis, verificação de integridade e retenção de dez anos."""

import hashlib
from calendar import monthrange
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.core.exceptions import AppException, NotFoundError
from app.integrations.storage import StorageBackend, get_storage_backend
from app.modules.documents.models import Document, ExtractionStatus
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import DocumentCreate, DocumentResponse

MAX_BYTES = 15 * 1024 * 1024
MAX_ANOMALY_PHOTO_BYTES = 10 * 1024 * 1024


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


def validate_image_file(content: bytes, content_type: str | None = None) -> tuple[str, str]:
    """Valida fotos de evidência (JPEG, PNG, WebP ou HEIC/HEIF) por magic bytes."""
    if not content:
        raise AppException("A foto enviada está vazia.")
    if len(content) > MAX_ANOMALY_PHOTO_BYTES:
        raise AppException("A foto excede o limite de 10 MB.")
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp", "image/webp"
    if len(content) >= 12 and content[4:8] == b"ftyp" and content[8:12] in {
        b"heic",
        b"heix",
        b"hevc",
        b"hevx",
        b"mif1",
        b"msf1",
    }:
        mime = (content_type or "image/heic").lower()
        return ".heic", mime if mime.startswith("image/") else "image/heic"
    raise AppException("Envie apenas arquivos de imagem válidos (JPG, PNG, WebP ou HEIC).")


class DocumentService:
    def __init__(self, db: Session, storage: StorageBackend | None = None) -> None:
        self.repository = DocumentRepository(db)
        self.storage: StorageBackend = storage or get_storage_backend()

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
        doc_id = uuid4()
        stored = self.storage.put(f"documents/{doc_id}{extension}", content, exclusive=True)
        # Nenhuma operação de exclusão/substituição é exposta para documentos arquivados.
        doc = Document(
            id=doc_id,
            title=payload.title,
            document_type=payload.document_type,
            document_reference=payload.reference,
            issued_at=payload.issued_at,
            file_name=Path(filename.replace("\\", "/")).name[:255] or f"documento{extension}",
            file_path=stored.key,
            mime_type=mime,
            file_size_bytes=stored.size_bytes,
            sha256_hash=stored.sha256_hash,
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

    def store_anomaly_photo(
        self,
        *,
        content: bytes,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> dict:
        """Valida e armazena uma fotografia de evidência de anomalia usando o storage unificado."""
        extension, mime = validate_image_file(content, content_type=content_type)
        stored_key = f"anomalies/{uuid4().hex}{extension}"
        stored = self.storage.put(stored_key, content, exclusive=True)
        safe_name = (
            Path((filename or f"foto{extension}").replace("\\", "/")).name[:255]
            or f"foto{extension}"
        )
        return {
            "file_name": safe_name,
            "file_path": stored.key,
            "mime_type": mime,
            "file_size_bytes": stored.size_bytes,
            "sha256_hash": stored.sha256_hash,
        }

    def get_download_target(self, document_id: UUID) -> tuple[Document, Path]:
        """Localiza o documento, verifica existência no storage e valida integridade SHA-256."""
        doc = self.repository.get(document_id)
        if not doc:
            raise NotFoundError("Documento não encontrado.")
        try:
            path = self.storage.resolve_path(doc.file_path)
        except FileNotFoundError as exc:
            raise NotFoundError("Original indisponível. Solicite recuperação do arquivo.") from exc
        if doc.sha256_hash and hashlib.sha256(path.read_bytes()).hexdigest() != doc.sha256_hash:
            raise AppException("Falha na verificação de integridade do original.", status_code=409)
        return doc, path

    def download(self, document_id: UUID) -> Document:
        doc, _ = self.get_download_target(document_id)
        return doc
