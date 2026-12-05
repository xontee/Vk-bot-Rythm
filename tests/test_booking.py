"""Логика слотов и записей."""
from __future__ import annotations

from datetime import date, datetime

from bot.features import booking
from bot.features import profile as profiles

NOW = datetime(2026, 12, 1, 9, 0)  # вторник, до открытия (10:00)


def _user(user_id: int = 1, name: str = "Анна") -> dict:
    return profiles.get_or_create(user_id, first_name=name)


def _service(service_id: str) -> dict:
    service = booking.service_by_id(service_id)
    assert service is not None
    return service


def test_service_lookup(data_dir):
    assert _service("task")["name"] == "Разбор задачи"


def test_available_days_and_lead_time(data_dir):
    service = _service("task")  # 45 минут
    days = booking.available_days(service, NOW)

    assert len(days) == 3
    first_day, slots = days[0]
    assert first_day == date(2026, 12, 1)
    assert slots == ["10:00", "11:00", "12:00", "13:00", "14:00",
                     "15:00", "16:00", "17:00", "18:00"]
    assert "09:00" not in slots  # раньше, чем now + час


def test_sunday_is_a_day_off(data_dir):
    service = _service("project")
    days = booking.available_days(service, NOW)
    assert all(day.weekday() != 6 for day, _ in days)


def test_booked_slot_disappears(data_dir):
    service = _service("task")
    user = _user()
    record, error = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )
    assert error is None
    assert record["id"] == "R-1042"
    assert record["minutes"] == 45

    slots = booking.available_days(service, NOW)[0][1]
    assert "10:00" not in slots


def test_double_booking_rejected(data_dir):
    service = _service("task")
    first = _user(1, "Анна")
    second = _user(2, "Борис")

    record, error = booking.create(
        first, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )
    assert error is None

    duplicate, error = booking.create(
        second, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )
    assert duplicate is None
    assert error == "busy"


def test_overlapping_long_service_blocks_slot(data_dir):
    project = _service("project")  # 60 минут
    trial = _service("trial")  # 30 минут
    user = _user()

    assert booking.create(
        user, booking.make_draft(project, date(2026, 12, 1), "10:00"), NOW
    )[1] is None

    # в 10:00 уже идёт часовая консультация — получасовое занятие не влезает
    assert booking.create(
        user, booking.make_draft(trial, date(2026, 12, 1), "10:00"), NOW
    )[1] == "busy"


def test_cancel_frees_slot(data_dir):
    service = _service("task")
    user = _user()
    record, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )

    cancelled = booking.cancel(record["id"], user["user_id"])
    assert cancelled is not None
    assert booking.upcoming_for_user(user["user_id"]) == []

    slots = booking.available_days(service, NOW)[0][1]
    assert "10:00" in slots


def test_active_limit(data_dir):
    service = _service("trial")  # 30 минут
    user = _user()

    day = date(2026, 12, 1)
    assert booking.create(user, booking.make_draft(service, day, "10:00"), NOW)[1] is None
    assert booking.create(user, booking.make_draft(service, day, "11:00"), NOW)[1] is None

    record, error = booking.create(user, booking.make_draft(service, day, "12:00"), NOW)
    assert record is None
    assert error == "limit"


def test_past_bookings_are_not_upcoming(data_dir):
    service = _service("trial")
    user = _user()
    past, _ = booking.create(
        user, booking.make_draft(service, date(2026, 11, 30), "10:00"), NOW
    )
    future, _ = booking.create(
        user, booking.make_draft(service, date(2026, 12, 2), "10:00"), NOW
    )

    ids = [item["id"] for item in booking.upcoming_for_user(user["user_id"], NOW)]

    assert past["id"] not in ids
    assert ids == [future["id"]]


def test_started_booking_is_not_upcoming(data_dir):
    service = _service("trial")
    user = _user()
    booking.create(user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW)

    later = datetime(2026, 12, 1, 10, 1)
    assert booking.upcoming_for_user(user["user_id"], later) == []


def test_past_bookings_do_not_count_towards_limit(data_dir):
    service = _service("trial")
    user = _user()
    for day, slot in ((date(2026, 11, 29), "10:00"), (date(2026, 11, 30), "11:00")):
        assert booking.create(user, booking.make_draft(service, day, slot), NOW)[1] is None

    record, error = booking.create(
        user, booking.make_draft(service, date(2026, 12, 1), "10:00"), NOW
    )

    assert error is None
    assert record is not None
    assert booking.active_count(user["user_id"], NOW) == 1
