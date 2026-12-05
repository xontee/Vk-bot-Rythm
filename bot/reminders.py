"""Фоновые напоминания клиентам о консультации.

Планировщик — обычный daemon-поток рядом с LongPoll: отдельный сервис и
внешний cron не нужны. Он раз в минуту смотрит активные записи и отправляет
напоминание за сутки и за час. Отметки об отправке хранятся в самой записи
(``reminders``), поэтому после перезапуска бот не пришлёт одно и то же дважды.
"""
from __future__ import annotations

import logging
import threading
from datetime import date, datetime, time, timedelta
from typing import Callable

from . import config, keyboards, storage, texts
from .features import booking

log = logging.getLogger(__name__)

Reminder = tuple[dict, str]
Sender = Callable[[dict, str, datetime], bool]

DAY = timedelta(hours=24)
HOUR = timedelta(hours=1)


def _start_at(record: dict) -> datetime | None:
    try:
        return datetime.combine(
            date.fromisoformat(record["date"]),
            time.fromisoformat(record["time"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def due_reminders(items: list[dict], now: datetime) -> list[Reminder]:
    """Какие напоминания пора отправить: список пар (запись, вид).

    Виды: ``24h`` — за сутки, ``1h`` — за час. Напоминание за час не уходит,
    если клиент уже нажал «Буду». Окна не пересекаются: за сутки отправляем
    только пока до встречи больше часа, иначе сразу часовое.
    """
    result: list[Reminder] = []
    for record in items:
        if record.get("status") != "active":
            continue

        start = _start_at(record)
        if start is None or start <= now:
            continue

        left = start - now
        sent = record.get("reminders") or {}

        if not sent.get("24h") and HOUR < left <= DAY:
            result.append((record, "24h"))
        elif (
            not sent.get("1h")
            and left <= HOUR
            and not booking.is_confirmed(record)
        ):
            result.append((record, "1h"))
    return result


def process_due(now: datetime, sender: Sender) -> int:
    """Отправляет всё, что пора. Возвращает число доставленных напоминаний.

    Отметка ставится только после успешной отправки: если VK не ответил,
    следующая проверка попробует снова.
    """
    items = storage.load_bookings().get("items", [])
    delivered = 0
    for record, kind in due_reminders(items, now):
        try:
            ok = bool(sender(record, kind, now))
        except Exception:
            log.exception("Не удалось отправить напоминание %s (%s)", record.get("id"), kind)
            ok = False
        if ok and booking.mark_reminder(record["id"], kind, "sent"):
            delivered += 1
            log.info("Напоминание %s отправлено по записи %s", kind, record["id"])
    return delivered


class ReminderWorker(threading.Thread):
    """Фоновый поток: раз в ``interval`` секунд проверяет расписание."""

    def __init__(self, client, interval: int = 60) -> None:
        super().__init__(name="rhythm-reminders", daemon=True)
        self.client = client
        self.interval = max(10, int(interval))
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        log.info("Планировщик напоминаний запущен (проверка каждые %s с)", self.interval)
        while not self._stop.is_set():
            try:
                self.check_once()
            except Exception:
                log.exception("Ошибка в планировщике напоминаний")
            self._stop.wait(self.interval)
        log.info("Планировщик напоминаний остановлен")

    def check_once(self, now: datetime | None = None) -> int:
        settings = config.get_settings()
        now = now or datetime.now(settings.tz).replace(tzinfo=None)
        return process_due(now, self._send)

    def _send(self, record: dict, kind: str, now: datetime) -> bool:
        return self.client.send(
            record["user_id"],
            texts.reminder(record, kind, now),
            keyboards.reminder(record["id"]),
        )
