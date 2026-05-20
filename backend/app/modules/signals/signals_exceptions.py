"""Исключения домена signals."""

from __future__ import annotations

from fastapi import status

from app.core.core_exceptions import AppException


class SignalNotFoundError(AppException):
    code = "signals.not_found"
    status = status.HTTP_404_NOT_FOUND
    message = "Сигнал не найден"


class SnapshotMissingError(AppException):
    code = "signals.snapshot_missing"
    status = status.HTTP_410_GONE
    message = "Снимок метрик токена для этого сигнала отсутствует"


class TestNotImplementedError(AppException):
    code = "signals.test_not_implemented"
    status = status.HTTP_501_NOT_IMPLEMENTED
    message = (
        "Тестовый прогон AI пока не реализован. "
        "Будет добавлен на этапе интеграции с анализатором бота."
    )
