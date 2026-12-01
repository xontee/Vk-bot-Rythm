"""Точка входа: python -m bot [--demo]."""
from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bot",
        description="VK-бот «Ритм»: запись на консультации в сообществе ВКонтакте.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="консольный режим без VK: тот же сценарий, токен не нужен",
    )
    args = parser.parse_args(argv)

    if args.demo:
        from .demo import run_demo

        run_demo()
        return 0

    from .app import run_bot

    return run_bot()


if __name__ == "__main__":
    sys.exit(main())
