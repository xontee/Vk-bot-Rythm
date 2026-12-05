"""Атомарное хранение данных в JSON-файлах.

Единственное место, где код трогает файлы данных. Запись идёт через
временный файл и ``os.replace``, поэтому при сбое не остаётся «полуфайла».
"""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Callable, TypeVar

from . import config

log = logging.getLogger(__name__)

_LOCK = threading.RLock()
T = TypeVar("T")


def read_json(path: Path | str, default: Any) -> Any:
    """Читает JSON; при отсутствии или повреждении возвращает копию default."""
    path = Path(path)
    with _LOCK:
        if not path.exists():
            return copy.deepcopy(default)
        try:
            raw = path.read_text(encoding="utf-8")
            return json.loads(raw) if raw.strip() else copy.deepcopy(default)
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("Не удалось прочитать %s: %s", path.name, exc)
            return copy.deepcopy(default)


def write_json(path: Path | str, data: Any) -> None:
    path = Path(path)
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        text = json.dumps(data, ensure_ascii=False, indent=2)
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)


def modify_json(path: Path | str, default: Any, mutate: Callable[[T], Any]) -> T:
    """Читает, изменяет и сохраняет файл под одним замком. Возвращает mutate(data)."""
    with _LOCK:
        data = read_json(path, default)
        result = mutate(data)
        write_json(path, data)
        return result


# --- предметные хранилища -------------------------------------------------

def load_users() -> dict[str, dict]:
    return read_json(config.data_path("users.json"), {})


def save_users(users: dict[str, dict]) -> None:
    write_json(config.data_path("users.json"), users)


def load_bookings() -> dict:
    return read_json(config.data_path("bookings.json"), {"seq": 1041, "items": []})


def save_bookings(bookings: dict) -> None:
    write_json(config.data_path("bookings.json"), bookings)


def modify_bookings(mutate: Callable[[dict], T]) -> T:
    return modify_json(config.data_path("bookings.json"), {"seq": 1041, "items": []}, mutate)


def load_services() -> list[dict]:
    return read_json(config.data_path("services.json"), [])


def load_schedule() -> dict:
    return read_json(config.data_path("schedule.json"), {})


def load_faq() -> list[dict]:
    return read_json(config.data_path("faq.json"), [])


# --- закрытые для записи дни ---------------------------------------------

def load_blocks() -> list[str]:
    """Даты в формате ISO, закрытые администратором."""
    raw = read_json(config.data_path("blocks.json"), [])
    if isinstance(raw, dict):
        raw = raw.get("dates", [])
    if not isinstance(raw, list):
        return []
    return sorted({item for item in raw if isinstance(item, str)})


def add_block(day_iso: str) -> bool:
    """Добавляет дату; возвращает False, если она уже была закрыта."""
    def mutate(data: list) -> bool:
        if day_iso in data:
            return False
        data.append(day_iso)
        return True

    return modify_json(config.data_path("blocks.json"), [], mutate)


def remove_block(day_iso: str) -> bool:
    """Открывает дату; возвращает False, если она не была закрыта."""
    def mutate(data: list) -> bool:
        if day_iso not in data:
            return False
        data.remove(day_iso)
        return True

    return modify_json(config.data_path("blocks.json"), [], mutate)
