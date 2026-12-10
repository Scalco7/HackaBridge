"""Rotas de verificação de saúde (healthcheck) da aplicação."""

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="Verifica se a API está online")
def health_check() -> dict[str, str]:
    """Endpoint simples para monitoramento e verificação de disponibilidade."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }
