"""Сквозные сценарии через роутер (как в VK, только без сети)."""
from __future__ import annotations

from datetime import date, datetime

from bot import router, storage
from bot.features import booking

NOW = datetime(2026, 12, 1, 9, 0)  # вторник


def _text(replies) -> str:
    return "\n".join(reply.text for reply in replies)


def _buttons(replies) -> list[str]:
    keyboard = replies[-1].keyboard or {}
    return [button["action"]["label"] for row in keyboard.get("buttons", []) for button in row]


def test_start_is_personalized(data_dir):
    replies = router.handle(1, "/start", name="Анна", now=NOW)

    assert "Анна" in replies[0].text
    assert len(_buttons(replies)) == 5


def test_returning_user_greeting(data_dir):
    router.handle(1, "/start", name="Анна", now=NOW)
    replies = router.handle(1, "/start", name="Анна", now=NOW)

    assert "С возвращением" in replies[0].text


def test_booking_flow_end_to_end(data_dir):
    router.handle(1, "/start", name="Анна", now=NOW)

    router.handle(1, "", {"a": "menu:book"}, now=NOW)
    router.handle(1, "", {"a": "bk:svc", "id": "task"}, now=NOW)
    router.handle(1, "", {"a": "bk:day", "d": "2026-12-01"}, now=NOW)

    confirm = router.handle(1, "", {"a": "bk:time", "t": "10:00"}, now=NOW)
    assert "Проверьте запись" in confirm[0].text

    done = router.handle(1, "", {"a": "bk:ok"}, now=NOW)
    assert "вы записаны" in done[0].text
    assert "R-1042" in done[0].text

    items = storage.load_bookings()["items"]
    assert len(items) == 1
    assert items[0]["date"] == "2026-12-01"
    assert items[0]["time"] == "10:00"
    assert items[0]["status"] == "active"


def test_second_user_cannot_take_same_slot(data_dir):
    router.handle(1, "", {"a": "menu:book"}, now=NOW)
    router.handle(1, "", {"a": "bk:svc", "id": "task"}, now=NOW)
    router.handle(1, "", {"a": "bk:day", "d": "2026-12-01"}, now=NOW)
    router.handle(1, "", {"a": "bk:time", "t": "10:00"}, now=NOW)
    router.handle(1, "", {"a": "bk:ok"}, now=NOW)

    router.handle(2, "", {"a": "menu:book"}, now=NOW)
    router.handle(2, "", {"a": "bk:svc", "id": "task"}, now=NOW)
    router.handle(2, "", {"a": "bk:day", "d": "2026-12-01"}, now=NOW)

    busy = router.handle(2, "", {"a": "bk:time", "t": "10:00"}, now=NOW)
    assert "заняли" in busy[0].text
    assert len(storage.load_bookings()["items"]) == 1


def test_my_bookings_and_cancel(data_dir):
    user = {"user_id": 1, "first_name": "Анна"}
    service = booking.service_by_id("task")
    record, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )

    mine = router.handle(1, "/my", now=NOW)
    assert record["id"] in mine[0].text

    prompt = router.handle(1, "", {"a": "cancel", "id": record["id"]}, now=NOW)
    assert "Точно отменить" in prompt[0].text

    done = router.handle(1, "", {"a": "cancel:yes", "id": record["id"]}, now=NOW)
    assert "отменена" in done[0].text
    assert booking.upcoming_for_user(1) == []


def test_my_bookings_hides_past_records(data_dir):
    user = {"user_id": 1, "first_name": "Анна"}
    service = booking.service_by_id("task")
    past, _ = booking.create(
        user, booking.make_draft(service, date(2026, 11, 30), "10:00"), NOW
    )
    future, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 2), "10:00"), NOW
    )

    mine = router.handle(1, "/my", now=NOW)

    assert future["id"] in mine[0].text
    assert past["id"] not in mine[0].text


def test_past_bookings_do_not_hit_limit(data_dir):
    user = {"user_id": 1, "first_name": "Анна"}
    service = booking.service_by_id("task")
    for slot in ("10:00", "11:00"):
        booking.create(
            user, booking.make_draft(service, date(2026, 11, 30), slot), NOW
        )

    router.handle(1, "", {"a": "menu:book"}, now=NOW)
    reply = router.handle(1, "", {"a": "bk:svc", "id": "task"}, now=NOW)

    assert "У вас уже" not in reply[0].text
    assert "Выберите удобный день" in reply[0].text


def test_typed_button_label_works(data_dir):
    replies = router.handle(1, "Записаться", now=NOW)
    assert "Услуги и цены" in replies[0].text


def test_unknown_text_does_not_break_bot(data_dir):
    replies = router.handle(1, "абракадабра", now=NOW)

    assert "Не понял" in replies[0].text
    assert replies[0].keyboard is not None


def test_faq_free_text(data_dir):
    replies = router.handle(1, "сколько стоит консультация", now=NOW)

    assert "1 500" in replies[0].text


def test_faq_miss(data_dir):
    router.handle(1, "", {"a": "menu:faq"}, now=NOW)
    router.handle(1, "", {"a": "faq:free"}, now=NOW)
    replies = router.handle(1, "абракадабра", now=NOW)

    assert "Не нашёл" in replies[0].text


def test_admin_command_is_protected(data_dir):
    denied = router.handle(1, "/stats", now=NOW, is_admin=False)
    assert "только администратору" in denied[0].text

    allowed = router.handle(1, "/stats", now=NOW, is_admin=True)
    assert "Статистика студии" in allowed[0].text


def test_back_from_time_keeps_service(data_dir):
    router.handle(1, "", {"a": "menu:book"}, now=NOW)
    router.handle(1, "", {"a": "bk:svc", "id": "project"}, now=NOW)
    router.handle(1, "", {"a": "bk:day", "d": "2026-12-01"}, now=NOW)

    back = router.handle(1, "", {"a": "back"}, now=NOW)
    assert "Выберите удобный день" in back[0].text


def _book_first_slot() -> list:
    router.handle(1, "/start", name="Анна", now=NOW)
    router.handle(1, "", {"a": "menu:book"}, now=NOW)
    router.handle(1, "", {"a": "bk:svc", "id": "task"}, now=NOW)
    router.handle(1, "", {"a": "bk:day", "d": "2026-12-01"}, now=NOW)
    router.handle(1, "", {"a": "bk:time", "t": "10:00"}, now=NOW)
    return router.handle(1, "", {"a": "bk:ok"}, now=NOW)


def test_admin_gets_new_booking_notification(data_dir, monkeypatch):
    monkeypatch.setenv("ADMIN_IDS", "777")

    replies = _book_first_slot()

    admin = [reply for reply in replies if reply.to_user_id == 777]
    assert len(admin) == 1
    assert "Новая запись" in admin[0].text
    assert "R-1042" in admin[0].text
    assert "Анна" in admin[0].text
    assert admin[0].keyboard is None


def test_admin_gets_cancel_notification(data_dir, monkeypatch):
    monkeypatch.setenv("ADMIN_IDS", "777")
    user = {"user_id": 1, "first_name": "Анна"}
    service = booking.service_by_id("task")
    record, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )

    replies = router.handle(1, "", {"a": "cancel:yes", "id": record["id"]}, now=NOW)

    admin = [reply for reply in replies if reply.to_user_id == 777]
    assert len(admin) == 1
    assert "отменена" in admin[0].text
    assert record["id"] in admin[0].text


def test_reminder_confirm_marks_visit(data_dir):
    user = {"user_id": 1, "first_name": "Анна"}
    service = booking.service_by_id("task")
    record, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )

    replies = router.handle(1, "", {"a": "rem:ok", "id": record["id"]}, now=NOW)

    assert "ждём вас" in replies[0].text
    assert booking.by_id(record["id"])["confirmed_at"]


def test_reminder_confirm_checks_owner(data_dir):
    user = {"user_id": 1, "first_name": "Анна"}
    service = booking.service_by_id("task")
    record, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )

    replies = router.handle(2, "", {"a": "rem:ok", "id": record["id"]}, now=NOW)

    assert "Не нашёл" in replies[0].text
    assert "confirmed_at" not in booking.by_id(record["id"])
