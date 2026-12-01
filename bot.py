"""Удобная точка входа: python bot.py [--demo].

Основная логика лежит в пакете bot/ (см. bot/__main__.py).
"""
from __future__ import annotations

from bot.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
