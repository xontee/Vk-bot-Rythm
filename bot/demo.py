"""Консольный демо-режим: тот же роутер, но без VK, токена и интернета.

Удобно для защиты проекта: весь сценарий проходится прямо в терминале.
Кнопки можно выбирать номером, а можно писать текст вручную.
Разные имена — разные пользователи, как и в настоящем ВКонтакте.
"""
from __future__ import annotations

import hashlib
import json
import sys

from . import router

# чтобы старые демо-данные Анны не пропали, закрепляем её и Николая за ID
KNOWN_USERS = {"анна": 100001, "николай": 100002}


def demo_user_id(name: str) -> int:
    """Стабильный «VK ID» по имени: одинаковое имя — одинаковый пользователь."""
    key = name.strip().casefold()
    if key in KNOWN_USERS:
        return KNOWN_USERS[key]
    digest = hashlib.blake2s(key.encode("utf-8"), digest_size=4).digest()
    return 1_000_000 + int.from_bytes(digest, "big")


def _flatten(keyboard: dict | None) -> list[dict]:
    if not keyboard:
        return []
    return [button for row in keyboard.get("buttons", []) for button in row]


def _render(reply: router.Reply, buttons: list[dict]) -> None:
    if reply.to_user_id:
        print(f"\n📣 Администратору (ID {reply.to_user_id}): {reply.text}\n")
        return
    print(f"\n🤖 {reply.text}")
    if reply.keyboard:
        buttons[:] = _flatten(reply.keyboard)
        print("\n   Кнопки:")
        for index, button in enumerate(buttons, 1):
            print(f"   {index:>2}. {button['action']['label']}")
    else:
        buttons.clear()
    print()


def _show(replies: list[router.Reply], buttons: list[dict]) -> None:
    for reply in replies:
        _render(reply, buttons)


def run_demo() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # при перенаправлении ввода (тесты, пайпы) PowerShell отдаёт UTF-8 с BOM
    if not sys.stdin.isatty() and hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")

    print("=" * 64)
    print("  VK-бот «Ритм» — демо-режим без ВКонтакте")
    print("  Кнопки — номером или текстом. Сменить пользователя: /user Имя")
    print("  Админ-команды в демо: /admin (включить или выключить)")
    print("  Выход: exit")
    print("=" * 64)

    name = input("\nКак вас зовут? (Enter — Анна): ").strip().strip("\ufeff") or "Анна"
    user_id = demo_user_id(name)
    admin = False
    print(f"Вы вошли как {name} (ID {user_id}).")
    buttons: list[dict] = []
    _show(router.handle(user_id, "/start", name=name, is_admin=admin), buttons)

    while True:
        try:
            prompt = f"{name} (админ): " if admin else f"{name}: "
            raw = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print("\nДо встречи!")
            break
        if not raw:
            continue
        if raw.casefold() in {"exit", "quit", "выход", "q"}:
            print("До встречи!")
            break

        if raw.casefold() in {"/admin", "админ"}:
            admin = not admin
            state = "включён" if admin else "выключен"
            print(f"→ Админ-режим {state}. Команды: /stats, /free, /block, /unblock.")
            _show(router.handle(user_id, "/start", name=name, is_admin=admin), buttons)
            continue

        if raw.casefold().startswith("/user "):
            new_name = raw[6:].strip().strip("\ufeff")
            if new_name:
                name = new_name
                user_id = demo_user_id(name)
                admin = False
                print(f"→ Теперь вы {name} (ID {user_id}), админ-режим выключен.")
                _show(router.handle(user_id, "/start", name=name, is_admin=admin), buttons)
            continue

        payload = None
        if raw.isdigit() and 1 <= int(raw) <= len(buttons):
            chosen = buttons[int(raw) - 1]["action"]
            raw = chosen["label"]
            raw_payload = chosen.get("payload")
            payload = json.loads(raw_payload) if raw_payload else None

        replies = router.handle(user_id, raw, payload, name=name, is_admin=admin)
        if not replies:
            print("(бот промолчал)")
        else:
            _show(replies, buttons)
