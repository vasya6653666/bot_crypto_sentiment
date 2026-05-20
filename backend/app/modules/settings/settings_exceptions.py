"""Исключения домена settings."""

from __future__ import annotations

from fastapi import status

from app.core.core_exceptions import AppException


class ConfigYamlNotFoundError(AppException):
    code = "settings.config_yaml_not_found"
    status = status.HTTP_404_NOT_FOUND
    message = "config.yaml не найден"


class PromptVersionNotFoundError(AppException):
    code = "settings.prompt_version_not_found"
    status = status.HTTP_404_NOT_FOUND
    message = "Версия промпта не найдена"


class InvalidSettingsValue(AppException):
    code = "settings.invalid_value"
    status = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = "Недопустимое значение настройки"
