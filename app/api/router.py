"""Agregador central de rotas da API v1.

Para adicionar um novo módulo de rotas na plataforma:
1. Crie seu módulo em `app/modules/<nome_do_modulo>/router.py`.
2. Importe o `router` abaixo e registre-o com `api_router.include_router(...)`.
"""

from fastapi import APIRouter

from app.modules.alerts.router import router as alerts_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.digital_twin.router import router as digital_twin_router
from app.modules.documents.router import router as documents_router
from app.modules.equipments.router import router as equipments_router
from app.modules.health.router import router as health_router
from app.modules.items.router import router as items_router
from app.modules.organizations.router import router as organizations_router
from app.modules.safety_records.router import router as safety_records_router

api_router = APIRouter()

# --- Registre aqui os routers de cada módulo ---
api_router.include_router(health_router)
api_router.include_router(dashboard_router)
api_router.include_router(digital_twin_router)
api_router.include_router(documents_router)
api_router.include_router(equipments_router)
api_router.include_router(alerts_router)
api_router.include_router(organizations_router)
api_router.include_router(safety_records_router)
api_router.include_router(items_router)
