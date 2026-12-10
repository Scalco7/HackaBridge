"""Camada HTTP (Rotas/Endpoints) do módulo `items`.

Regra: mantenha as rotas enxutas — apenas receba a requisição, chame o Service e retorne o Schema.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.items.schemas import ItemCreate, ItemResponse, ItemUpdate
from app.modules.items.service import ItemService
from app.shared.dependencies import PaginationParams, get_pagination
from app.shared.schemas import MessageResponse, PaginatedResponse

router = APIRouter(prefix="/items", tags=["Items (Exemplo)"])


def get_item_service(db: Session = Depends(get_db)) -> ItemService:
    """Fábrica de dependência para injetar o ItemService nas rotas."""
    return ItemService(db)


@router.get("", response_model=PaginatedResponse[ItemResponse], summary="Listar itens")
def list_items(
    pagination: PaginationParams = Depends(get_pagination),
    service: ItemService = Depends(get_item_service),
) -> PaginatedResponse[ItemResponse]:
    items, total = service.list_items(skip=pagination.skip, limit=pagination.limit)
    return PaginatedResponse[ItemResponse](
        items=[ItemResponse.model_validate(item) for item in items],
        total=total,
        skip=pagination.skip,
        limit=pagination.limit,
    )


@router.get("/{item_id}", response_model=ItemResponse, summary="Buscar item por ID")
def get_item(
    item_id: int,
    service: ItemService = Depends(get_item_service),
) -> ItemResponse:
    item = service.get_item(item_id)
    return ItemResponse.model_validate(item)


@router.post(
    "",
    response_model=ItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar novo item",
)
def create_item(
    payload: ItemCreate,
    service: ItemService = Depends(get_item_service),
) -> ItemResponse:
    item = service.create_item(payload)
    return ItemResponse.model_validate(item)


@router.patch("/{item_id}", response_model=ItemResponse, summary="Atualizar item")
def update_item(
    item_id: int,
    payload: ItemUpdate,
    service: ItemService = Depends(get_item_service),
) -> ItemResponse:
    item = service.update_item(item_id, payload)
    return ItemResponse.model_validate(item)


@router.delete("/{item_id}", response_model=MessageResponse, summary="Remover item")
def delete_item(
    item_id: int,
    service: ItemService = Depends(get_item_service),
) -> MessageResponse:
    service.delete_item(item_id)
    return MessageResponse(message=f"Item {item_id} removido com sucesso.")
