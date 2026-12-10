"""Contratos do arquivo documental do edifício de demonstração."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.documents.models import DocumentType


class DocumentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    document_type: DocumentType
    issued_at: date
    issuer: str = Field(min_length=1, max_length=150)
    reference: str = Field(default="", max_length=120)
    equipment_codes: str = Field(default="", max_length=1000)
    summary: str = Field(min_length=1, max_length=10000)


class DocumentResponse(BaseModel):
    id: UUID
    title: str
    document_type: DocumentType
    issued_at: date | None
    issuer: str
    reference: str
    equipment_codes: list[str]
    summary: str
    file_name: str
    file_size_bytes: int
    sha256_hash: str
    created_at: datetime
    retain_until: date
