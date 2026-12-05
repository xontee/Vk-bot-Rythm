"""Напоминания: окна отправки, повторы и подтверждение визита."""
from __future__ import annotations

from datetime import date, datetime

from bot import reminders, storage
from bot.features import booking
from bot.features import profile as profiles

NOW = datetime(2026, 12, 1, 9, 0)  # вторник, до открытия


def _make(user_id: int = 1, name: str = "Анна", day: date = date(2026, 12, 2)) -> dict:
    user = profiles.get_or_create(user_id, first_name=name)
    service = booking.service_by_id("task")
    record, error = booking.create(user, booking.make_draft(service, day, "10:00"), NOW)
    assert error is None
    return record


def _items() -> list[dict]:
    return storage.load_bookings()["items"]


def test_24h_reminder_due(data_dir):
    record = _make()
    due = reminders.due_reminders(_items(), datetime(2026, 12, 1, 10, 0))

    assert [(item["id"], kind) for item, kind in due] == [(record["id"], "24h")]


def test_nothing_before_window(data_dir):
    _make()
    # до встречи больше суток — напоминать рано
    assert reminders.due_reminders(_items(), datetime(2026, 12, 1, 9, 0)) == []


def test_hour_reminder_due(data_dir):
    record = _make()
    due = reminders.due_reminders(_items(), datetime(2026, 12, 2, 9, 0))

    assert [(item["id"], kind) for item, kind in due] == [(record["id"], "1h")]


def test_sent_reminder_is_not_repeated(data_dir):
    record = _make()
    now = datetime(2026, 12, 1, 10, 0)

    assert reminders.due_reminders(_items(), now)
    assert booking.mark_reminder(record["id"], "24h", "sent")
    assert reminders.due_reminders(storage.load_bookings()["items"], now) == []


def test_confirmed_skips_hour_reminder(data_dir):
    record = _make()

    booking.mark_confirmed(record["id"], 1)

    assert reminders.due_reminders(_items(), datetime(2026, 12, 2, 9, 0)) == []


def test_cancelled_booking_is_skipped(data_dir):
    record = _make()

    booking.cancel(record["id"], 1)

    assert reminders.due_reminders(_items(), datetime(2026, 12, 1, 10, 0)) == []


def test_process_due_sends_once_and_marks(data_dir):
    record = _make()
    sent: list[tuple[str, str]] = []

    def sender(item: dict, kind: str, now: datetime) -> bool:
        sent.append((item["id"], kind))
        return True

    now = datetime(2026, 12, 1, 10, 0)
    assert reminders.process_due(now, sender) == 1
    assert reminders.process_due(now, sender) == 0
    assert sent == [(record["id"], "24h")]
    assert booking.by_id(record["id"])["reminders"]["24h"] == "sent"


def test_failed_send_is_retried(data_dir):
    _make()
    now = datetime(2026, 12, 1, 10, 0)

    assert reminders.process_due(now, lambda *args: False) == 0
    # доставка не удалась — отметки нет, следующая попытка отправит снова
    assert reminders.process_due(now, lambda *args: True) == 1


def test_worker_sends_text_with_buttons(data_dir):
    record = _make()

    class FakeClient:
        def __init__(self) -> None:
            self.calls: list[tuple[int, str, dict | None]] = []

        def send(self, peer_id: int, text: str, keyboard: dict | None = None) -> bool:
            self.calls.append((peer_id, text, keyboard))
            return True

    client = FakeClient()
    worker = reminders.ReminderWorker(client, interval=10)

    assert worker.check_once(datetime(2026, 12, 1, 10, 0)) == 1

    peer_id, text, keyboard = client.calls[0]
    assert peer_id == record["user_id"]
    assert "Напоминание" in text
    labels = [
        button["action"]["label"]
        for row in keyboard["buttons"]
        for button in row
    ]
    assert "✅ Буду" in labels
    assert "❌ Не смогу" in labels
