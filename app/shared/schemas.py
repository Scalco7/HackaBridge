"""Schemas Pydantic reutilizáveis em toda a plataforma."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class MessageResponse(BaseModel):
    """Resposta padrão para mensagens simples de status."""

    message: str


class PaginatedResponse(BaseModel, Generic[T]):
    """Envelope padrão para endpoints que retornam listas paginadas."""

    items: list[T]
    total: int
    skip: int
    limit: int
