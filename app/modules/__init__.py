"""Registro dos módulos de domínio da plataforma.

IMPORTANTE: Sempre que criar um novo módulo com modelos SQLAlchemy (`models.py`),
importe o modelo aqui para que `init_db()` (e futuras migrations com Alembic)
consigam enxergar a tabela automaticamente.
"""

from app.modules.items.models import Item  # noqa: F401
