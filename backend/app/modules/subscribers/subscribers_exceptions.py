"""Исключения домена subscribers."""

from __future__ import annotations

from fastapi import status

from app.core.core_exceptions import AppException


class SubscriberNotFoundError(AppException):
    code = "subscribers.not_found"
    status = status.HTTP_404_NOT_FOUND
    message = "Подписчик не найден"


class TelegramNotConfiguredError(AppException):
    code = "subscribers.telegram_not_configured"
    status = status.HTTP_503_SERVICE_UNAVAILABLE
    message = "Bot token не настроен — рассылка недоступна"


class BroadcastEmptyAudienceError(AppException):
    code = "subscribers.broadcast_empty"
    status = status.HTTP_409_CONFLICT
    message = "Нет получателей для рассылки"
