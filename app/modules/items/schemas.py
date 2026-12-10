"""Schemas Pydantic (validação de entrada e serialização de saída) do módulo `items`."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ItemBase(BaseModel):
    """Campos comuns de um item."""

    title: str = Field(..., min_length=2, max_length=120, examples=["Projeto HackaBridge"])
    description: str | None = Field(
        default=None,
        max_length=1000,
        examples=["Descrição detalhada do item."],
    )


class ItemCreate(ItemBase):
    """Payload esperado na criação de um item."""


class ItemUpdate(BaseModel):
    """Payload esperado na atualização parcial de um item."""

    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)


class ItemResponse(ItemBase):
    """Payload retornado pela API ao representar um item."""

    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
