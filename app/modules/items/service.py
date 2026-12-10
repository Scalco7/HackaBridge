"""Camada de regras de negócio (Service) do módulo `items`.

Regra: validações de domínio, orquestração e lançamento de exceções de aplicação ficam aqui.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.items.models import Item
from app.modules.items.repository import ItemRepository
from app.modules.items.schemas import ItemCreate, ItemUpdate


class ItemService:
    """Regras de negócio relacionadas a Items."""

    def __init__(self, db: Session) -> None:
        self.repository = ItemRepository(db)

    def list_items(self, skip: int = 0, limit: int = 20) -> tuple[list[Item], int]:
        return self.repository.list(skip=skip, limit=limit)

    def get_item(self, item_id: int) -> Item:
        item = self.repository.get_by_id(item_id)
        if not item:
            raise NotFoundError(f"Item com id={item_id} não encontrado.")
        return item

    def create_item(self, data: ItemCreate) -> Item:
        return self.repository.create(data)

    def update_item(self, item_id: int, data: ItemUpdate) -> Item:
        item = self.get_item(item_id)
        return self.repository.update(item, data)

    def delete_item(self, item_id: int) -> None:
        item = self.get_item(item_id)
        self.repository.delete(item)
