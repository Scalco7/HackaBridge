"""Configuração padronizada de logging da aplicação."""

import logging
import sys

from app.core.config import settings


def setup_logging() -> None:
    """Configura o formato e nível global de logs."""
    level = logging.DEBUG if settings.DEBUG else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
