"""
Чтение и запись config.yaml бота.

Синхронизация: бэкенд считает YAML «истиной» для большинства полей, кроме
истории промпта (она в settings_ai_prompt_versions). При записи делаем
копию-бэкап рядом с файлом, чтобы можно было откатиться.

Все обращения сюда идут через settings_service — здесь только I/O.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from app.settings_app import get_settings


class YamlConfigStore:
    """Тонкая обёртка вокруг config.yaml."""

    def __init__(self, path: str | None = None) -> None:
        self._path = Path(path or get_settings().bot_config_yaml)

    @property
    def path(self) -> Path:
        return self._path

    def exists(self) -> bool:
        return self._path.is_file()

    def load(self) -> dict[str, Any]:
        if not self._path.is_file():
            return {}
        with self._path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not isinstance(data, dict):
            return {}
        return data

    def save(self, payload: dict[str, Any]) -> Path:
        """Сохраняет YAML, предварительно создавая бэкап."""
        if self._path.is_file():
            backup = self._path.with_suffix(
                f".bak.{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}.yaml"
            )
            shutil.copyfile(self._path, backup)
        # пишем атомарно через временный файл
        tmp = self._path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            yaml.safe_dump(
                payload,
                f,
                default_flow_style=False,
                sort_keys=False,
                allow_unicode=True,
            )
        tmp.replace(self._path)
        return self._path

    def update(self, mutator) -> dict[str, Any]:
        """
        Загружает YAML, применяет mutator(dict) -> dict, сохраняет.
        Возвращает новый словарь.
        """
        data = self.load()
        new_data = mutator(data) or data
        self.save(new_data)
        return new_data


# ───────────── Helpers по «глубоким» обновлениям ─────────────

def deep_set(dct: dict[str, Any], dotted_key: str, value: Any) -> None:
    """Устанавливает значение по пути 'a.b.c'. Создаёт промежуточные dict'ы."""
    parts = dotted_key.split(".")
    cursor = dct
    for p in parts[:-1]:
        nxt = cursor.get(p)
        if not isinstance(nxt, dict):
            nxt = {}
            cursor[p] = nxt
        cursor = nxt
    cursor[parts[-1]] = value


def merge_partial(base: dict[str, Any], partial: dict[str, Any]) -> dict[str, Any]:
    """Плавный merge: вложенные dict'ы рекурсивно, остальные — заменой."""
    for k, v in partial.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            merge_partial(base[k], v)
        else:
            base[k] = v
    return base
