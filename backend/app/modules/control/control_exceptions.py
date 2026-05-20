"""Исключения домена control."""

from __future__ import annotations

from fastapi import status

from app.core.core_exceptions import AppException


class ServiceCommandFailedError(AppException):
    code = "control.command_failed"
    status = status.HTTP_502_BAD_GATEWAY
    message = "Команда управления сервисом завершилась с ошибкой"


class ServiceLockedError(AppException):
    code = "control.locked"
    status = status.HTTP_409_CONFLICT
    message = "Действие уже выполняется. Подождите несколько секунд."
