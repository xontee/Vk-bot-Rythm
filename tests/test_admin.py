"""Админ-команды: разбор дат, /free, /block и /unblock."""
from __future__ import annotations

from datetime import date, datetime

from bot import router, storage
from bot.features import admin, booking
from bot.features import profile as profiles

NOW = datetime(2026, 12, 5, 9, 0)  # суббота


def _text(replies) -> str:
    return "\n".join(reply.text for reply in replies)


def test_parse_iso_date():
    assert admin.parse_date_arg("2026-12-08", NOW) == date(2026, 12, 8)


def test_parse_russian_date():
    assert admin.parse_date_arg("8 дек", NOW) == date(2026, 12, 8)
    assert admin.parse_date_arg("8 декабря 2027", NOW) == date(2027, 12, 8)


def test_parse_dotted_date():
    assert admin.parse_date_arg("08.12", NOW) == date(2026, 12, 8)
    assert admin.parse_date_arg("08.12.2027", NOW) == date(2027, 12, 8)


def test_parse_relative_dates():
    assert admin.parse_date_arg("сегодня", NOW) == date(2026, 12, 5)
    assert admin.parse_date_arg("завтра", NOW) == date(2026, 12, 6)
    assert admin.parse_date_arg("послезавтра", NOW) == date(2026, 12, 7)


def test_parse_next_year_for_past_month():
    assert admin.parse_date_arg("8 фев", NOW) == date(2027, 2, 8)


def test_parse_invalid_date():
    assert admin.parse_date_arg("абракадабра", NOW) is None
    assert admin.parse_date_arg("32 дек", NOW) is None
    assert admin.parse_date_arg("", NOW) is None


def test_block_hides_slots_and_rejects_booking(data_dir):
    day = date(2026, 12, 8)

    added, active = admin.block_day(day)

    assert added is True
    assert active == 0
    assert "2026-12-08" in storage.load_blocks()
    service = booking.service_by_id("task")
    assert booking.slots_for_day(day, 45, NOW) == []

    user = profiles.get_or_create(1, first_name="Анна")
    record, error = booking.create(user, booking.make_draft(service, day, "10:00"), NOW)
    assert record is None
    assert error == "blocked"


def test_block_counts_existing_bookings(data_dir):
    day = date(2026, 12, 8)
    user = profiles.get_or_create(1, first_name="Анна")
    service = booking.service_by_id("task")
    assert booking.create(user, booking.make_draft(service, day, "10:00"), NOW)[1] is None

    added, active = admin.block_day(day)

    assert added is True
    assert active == 1


def test_unblock_restores_slots(data_dir):
    day = date(2026, 12, 8)
    admin.block_day(day)

    assert admin.unblock_day(day) is True

    service = booking.service_by_id("task")
    assert booking.slots_for_day(day, 45, NOW)
    assert admin.unblock_day(day) is False


def test_admin_commands_are_protected(data_dir):
    for command in ("/free 8 дек", "/block 8 дек", "/unblock 8 дек"):
        replies = router.handle(1, command, now=NOW, is_admin=False)
        assert "только администратору" in replies[0].text


def test_free_lists_slots_by_service(data_dir):
    replies = router.handle(1, "/free 8 дек", now=NOW, is_admin=True)
    text = replies[0].text

    assert "Свободное время" in text
    assert "8 дек" in text
    assert "Разбор задачи" in text
    assert "10:00" in text
    assert "/block" in text


def test_free_says_day_is_blocked(data_dir):
    admin.block_day(date(2026, 12, 8))

    replies = router.handle(1, "/free 8 дек", now=NOW, is_admin=True)

    assert "закрыт для записи" in replies[0].text
    assert "/unblock" in replies[0].text


def test_block_and_unblock_commands(data_dir):
    blocked = router.handle(1, "/block 8 дек", now=NOW, is_admin=True)
    assert "закрыт для записи" in blocked[0].text
    assert "2026-12-08" in storage.load_blocks()

    again = router.handle(1, "/block 8 дек", now=NOW, is_admin=True)
    assert "уже закрыт" in again[0].text

    opened = router.handle(1, "/unblock 8 дек", now=NOW, is_admin=True)
    assert "снова открыт" in opened[0].text
    assert storage.load_blocks() == []


def test_block_without_date_lists_closed_days(data_dir):
    admin.block_day(date(2026, 12, 8))

    replies = router.handle(1, "/block", now=NOW, is_admin=True)

    assert "Закрытые дни" in replies[0].text
    assert "8 дек" in replies[0].text
    assert "Закрыть день: /block" in replies[0].text


def test_block_with_invalid_date_shows_usage(data_dir):
    replies = router.handle(1, "/block абракадабра", now=NOW, is_admin=True)

    assert "Закрыть день: /block" in replies[0].text


def test_client_cannot_pick_blocked_day(data_dir):
    admin.block_day(date(2026, 12, 8))
    router.handle(1, "/start", name="Анна", now=NOW)
    router.handle(1, "", {"a": "menu:book"}, now=NOW)
    router.handle(1, "", {"a": "bk:svc", "id": "task"}, now=NOW)

    replies = router.handle(1, "", {"a": "bk:day", "d": "2026-12-08"}, now=NOW)

    assert "закрыт" in replies[0].text
    assert storage.load_bookings()["items"] == []
