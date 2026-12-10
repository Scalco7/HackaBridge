"""Exceções de domínio e manipuladores globais de erro da API."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Exceção base da aplicação com código HTTP e detalhe padronizado."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "APP_ERROR",
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class NotFoundError(AppException):
    """Recurso não encontrado (HTTP 404)."""

    def __init__(self, message: str = "Recurso não encontrado.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
        )


class ConflictError(AppException):
    """Conflito de estado ou dado duplicado (HTTP 409)."""

    def __init__(self, message: str = "Conflito com recurso existente.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
        )


class UnauthorizedError(AppException):
    """Falha de autenticação (HTTP 401)."""

    def __init__(self, message: str = "Não autenticado.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
        )


class ForbiddenError(AppException):
    """Acesso negado (HTTP 403)."""

    def __init__(self, message: str = "Sem permissão para esta operação.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Registra os handlers globais na instância do FastAPI."""

    @app.exception_handler(AppException)
    async def app_exception_handler(_request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                }
            },
        )
