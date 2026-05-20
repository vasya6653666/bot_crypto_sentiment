"""Исключения домена trades."""

from __future__ import annotations

from fastapi import status

from app.core.core_exceptions import AppException


class TradeNotFoundError(AppException):
    code = "trades.not_found"
    status = status.HTTP_404_NOT_FOUND
    message = "Сделка не найдена"


class TradeAlreadyClosedError(AppException):
    code = "trades.already_closed"
    status = status.HTTP_409_CONFLICT
    message = "Позиция уже закрыта"
