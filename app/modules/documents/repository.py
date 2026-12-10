"""Persistência do arquivo; contexto fixo apenas para o dashboard demonstrativo."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.documents.models import Document
from app.modules.organizations.models import Building, Entity

DEMO_ENTITY = UUID("aa3dd667-d108-4f69-b921-168786c08464")
DEMO_BUILDING = UUID("0a61ec94-900c-40ea-92f7-070bd08a010a")


class DocumentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_all(self) -> list[Document]:
        return list(
            self.db.scalars(
                select(Document)
                .where(Document.building_id == DEMO_BUILDING)
                .order_by(Document.created_at.desc())
            )
        )

    def get(self, document_id: UUID) -> Document | None:
        return self.db.scalar(
            select(Document).where(
                Document.id == document_id, Document.building_id == DEMO_BUILDING
            )
        )

    def save(self, document: Document) -> Document:
        try:
            if not self.db.get(Entity, DEMO_ENTITY):
                self.db.add(Entity(id=DEMO_ENTITY, name="Demonstração modellame"))
                self.db.flush()
            if not self.db.get(Building, DEMO_BUILDING):
                self.db.add(
                    Building(
                        id=DEMO_BUILDING,
                        entity_id=DEMO_ENTITY,
                        name="Edifício Atlântico",
                        code="DEMO",
                    )
                )
                self.db.flush()
            document.entity_id = DEMO_ENTITY
            document.building_id = DEMO_BUILDING
            self.db.add(document)
            self.db.commit()
            self.db.refresh(document)
            return document
        except Exception:
            self.db.rollback()
            raise
