"""Конфигурация проекта: пути, переменные окружения, часовой пояс.

Все модули обращаются к путям через этот модуль (``config.DATA_DIR``),
а не импортируют константы напрямую — так тесты могут подменить каталог данных.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta, timezone, tzinfo
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
EXPORT_DIR = BASE_DIR / "exports"

_env_loaded = False


def load_env() -> None:
    """Читает .env один раз. Без python-dotenv работает ручной разбор."""
    global _env_loaded
    if _env_loaded:
        return

    env_file = BASE_DIR / ".env"
    if env_file.exists():
        try:
            from dotenv import load_dotenv

            load_dotenv(env_file)
        except ImportError:  # пакет ещё не установлен — обходимся своими силами
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
    _env_loaded = True


def _parse_admin_ids(raw: str) -> frozenset[int]:
    ids: list[int] = []
    for chunk in raw.replace(";", ",").split(","):
        chunk = chunk.strip()
        if chunk.isdigit():
            ids.append(int(chunk))
    return frozenset(ids)


def make_timezone(name: str) -> tzinfo:
    """ZoneInfo с запасным вариантом: на Windows без пакета tzdata его нет."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:
        # Москва — UTC+3 круглый год, для демо этого достаточно
        return timezone(timedelta(hours=3), name=name)


@dataclass(frozen=True)
class Settings:
    token: str
    group_id: int
    admin_ids: frozenset[int]
    tz: tzinfo
    tz_name: str
    reminder_check_seconds: int = 60

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.admin_ids


def get_settings() -> Settings:
    load_env()
    tz_name = os.getenv("TZ", "Europe/Moscow").strip() or "Europe/Moscow"
    raw_group = os.getenv("GROUP_ID", "0").strip()
    raw_interval = os.getenv("REMINDER_CHECK_SECONDS", "60").strip()
    return Settings(
        token=os.getenv("VK_TOKEN", "").strip(),
        group_id=int(raw_group) if raw_group.isdigit() else 0,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        tz=make_timezone(tz_name),
        tz_name=tz_name,
        reminder_check_seconds=max(10, int(raw_interval)) if raw_interval.isdigit() else 60,
    )


def data_path(name: str) -> Path:
    return DATA_DIR / name


def ensure_dirs() -> None:
    for directory in (DATA_DIR, LOG_DIR, EXPORT_DIR):
        directory.mkdir(parents=True, exist_ok=True)
