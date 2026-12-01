"""Настройка логирования: файл с ротацией + консоль."""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from . import config

_FORMAT = "%(asctime)s %(levelname)-7s %(name)s | %(message)s"


def setup_logging(level: int = logging.INFO) -> None:
    config.ensure_dirs()
    root = logging.getLogger()
    if getattr(root, "_rhythm_configured", False):
        return

    root.setLevel(level)
    formatter = logging.Formatter(_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")

    file_handler = RotatingFileHandler(
        config.LOG_DIR / "bot.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    root.addHandler(console)

    root._rhythm_configured = True  # type: ignore[attr-defined]
