"""Ponto de entrada (entrypoint) da aplicação SOTER."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.modules.equipments.router import public_page_router
from app.modules.digital_twin.router import page_router as digital_twin_page_router

STATIC_DIR = Path(__file__).resolve().parent / "static"

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Executa rotinas de inicialização e encerramento da aplicação."""
    logger.info("Inicializando %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENVIRONMENT)
    try:
        init_db()
    except Exception:
        logger.exception("Falha ao inicializar tabelas no banco de dados durante o startup.")
    yield
    logger.info("Encerrando %s", settings.APP_NAME)


def create_app() -> FastAPI:
    """Factory function que monta e configura a instância do FastAPI."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    app.include_router(public_page_router)
    app.include_router(digital_twin_page_router)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(STATIC_DIR / "images/brand/logo.ico", media_type="image/x-icon")

    @app.get("/", tags=["Root"], summary="Dashboard principal da plataforma")
    def root() -> FileResponse:
        return FileResponse(STATIC_DIR / "dashboard/index.html")

    return app


app = create_app()
