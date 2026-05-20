"""
Иерархия исключений приложения и обработчики FastAPI.

Каждое наше исключение имеет:
    code   — стабильный machine-readable идентификатор (например auth.invalid_credentials)
    status — HTTP-код, который вернёт обработчик
    message — человеко-читаемое описание
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.core_logging import get_logger

log = get_logger("exceptions")


class AppException(Exception):
    """Базовый класс ошибок приложения."""

    code: str = "app.error"
    status: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    message: str = "Внутренняя ошибка"

    def __init__(self, message: str | None = None, **details: Any):
        super().__init__(message or self.message)
        if message:
            self.message = message
        self.details = details or None


class NotFoundError(AppException):
    code = "app.not_found"
    status = status.HTTP_404_NOT_FOUND
    message = "Ресурс не найден"


class ValidationFailed(AppException):
    code = "app.validation_failed"
    status = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = "Ошибка валидации"


class ConflictError(AppException):
    code = "app.conflict"
    status = status.HTTP_409_CONFLICT
    message = "Конфликт состояния"


class ForbiddenError(AppException):
    code = "app.forbidden"
    status = status.HTTP_403_FORBIDDEN
    message = "Доступ запрещён"


def _payload(code: str, message: str, details: Any | None = None) -> dict:
    body: dict = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return body


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрирует все наши обработчики на инстансе FastAPI."""

    @app.exception_handler(AppException)
    async def _handle_app(request: Request, exc: AppException) -> JSONResponse:  # noqa: ARG001
        return JSONResponse(
            status_code=exc.status,
            content=_payload(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(  # noqa: ARG001
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_payload(
                "app.validation_failed",
                "Ошибка валидации запроса",
                {"errors": exc.errors()},
            ),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
        log.exception("unexpected_error", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_payload("app.error", "Внутренняя ошибка"),
        )
