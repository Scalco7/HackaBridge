"""Ponto de entrada (entrypoint) da aplicação HackaBridge."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.modules.dashboard.router import STATIC

from app.api.router import api_router
from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Executa rotinas de inicialização e encerramento da aplicação."""
    logger.info("Inicializando %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENVIRONMENT)
    init_db()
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
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", tags=["Root"], summary="Informações básicas da plataforma")
    def root() -> FileResponse:
        return FileResponse(STATIC / "dashboard/index.html")

    return app


app = create_app()
