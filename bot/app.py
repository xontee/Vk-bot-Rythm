"""Боевой запуск: LongPoll сообщества ВКонтакте."""
from __future__ import annotations

import logging
import sys

from . import config, router
from .logging_setup import setup_logging

log = logging.getLogger(__name__)


def run_bot() -> int:
    settings = config.get_settings()
    setup_logging()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if not settings.token or not settings.group_id:
        message = (
            "Не хватает настроек: заполните VK_TOKEN и GROUP_ID в файле .env "
            "(образец — .env.example).\n"
            "Без сообщества можно посмотреть бота в демо-режиме: python -m bot --demo"
        )
        print(message)
        log.error("Не заданы VK_TOKEN или GROUP_ID")
        return 1

    # импорт здесь, чтобы --demo не требовал vk_api
    from .reminders import ReminderWorker
    from .vk_client import VkClient

    client = VkClient(settings.token, settings.group_id)
    reminders = ReminderWorker(client, settings.reminder_check_seconds)
    reminders.start()
    log.info("Бот запущен: группа %s, часовой пояс %s", settings.group_id, settings.tz_name)
    print(f"Бот запущен. Группа {settings.group_id}. Остановка — Ctrl+C.")

    try:
        for peer_id, user_id, text, raw_payload in client.listen():
            log.info("Входящее от %s: %s", user_id, (text or "[кнопка]")[:100])
            replies = router.handle(user_id, text, raw_payload, name=client.user_name(user_id))
            for reply in replies:
                target = reply.to_user_id or peer_id
                client.send(target, reply.text, reply.keyboard)
    except KeyboardInterrupt:
        print("\nБот остановлен.")
    except Exception:
        log.exception("Критическая ошибка в цикле LongPoll")
        return 1
    finally:
        reminders.stop()
    return 0
