"""Camada de acesso a dados (Repository) do módulo `items`.

Regra: apenas queries e persistência no banco ficam aqui; regras de negócio ficam em `service.py`.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.items.models import Item
from app.modules.items.schemas import ItemCreate, ItemUpdate


class ItemRepository:
    """Encapsula operações de banco de dados para a entidade Item."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self, skip: int = 0, limit: int = 20) -> tuple[list[Item], int]:
        total = self.db.scalar(select(func.count()).select_from(Item)) or 0
        stmt = select(Item).order_by(Item.id.desc()).offset(skip).limit(limit)
        items = list(self.db.scalars(stmt).all())
        return items, total

    def get_by_id(self, item_id: int) -> Item | None:
        return self.db.get(Item, item_id)

    def create(self, data: ItemCreate) -> Item:
        item = Item(**data.model_dump())
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def update(self, item: Item, data: ItemUpdate) -> Item:
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(item, field, value)
        self.db.commit()
        self.db.refresh(item)
        return item

    def delete(self, item: Item) -> None:
        self.db.delete(item)
        self.db.commit()
