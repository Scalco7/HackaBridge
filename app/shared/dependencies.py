"""Dependências FastAPI compartilhadas (paginação, sessão de banco, etc.)."""

from dataclasses import dataclass

from fastapi import Query


@dataclass
class PaginationParams:
    """Parâmetros padrão de paginação reutilizáveis via `Depends(get_pagination)`."""

    skip: int = 0
    limit: int = 20


def get_pagination(
    skip: int = Query(default=0, ge=0, description="Quantidade de registros para pular"),
    limit: int = Query(default=20, ge=1, le=100, description="Máximo de registros retornados"),
) -> PaginationParams:
    """Dependência para padronizar paginação nas rotas de listagem."""
    return PaginationParams(skip=skip, limit=limit)
