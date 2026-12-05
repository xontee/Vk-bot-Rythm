"""Бизнес-логика записи: свободные слоты, создание и отмена.

Модуль не знает про ВКонтакте: работает с чистыми данными и возвращает
словари/строки. Поэтому его легко тестировать и запускать в демо-режиме.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from .. import storage


def _parse_hm(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def service_by_id(service_id: str) -> dict | None:
    for service in storage.load_services():
        if service.get("id") == service_id:
            return service
    return None


def is_blocked(day: date | str) -> bool:
    """День закрыт администратором для записи."""
    value = day.isoformat() if isinstance(day, date) else str(day)
    return value in storage.load_blocks()


def starts_at(record: dict) -> datetime | None:
    """Дата и время начала записи или None, если данные повреждены."""
    try:
        return datetime.combine(
            date.fromisoformat(record["date"]),
            _parse_hm(record["time"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def is_upcoming(record: dict, now: datetime) -> bool:
    """Запись ещё не началась — такие показываем в «Моих записях» и считаем в лимите."""
    start = starts_at(record)
    return start is not None and start > now


def _intervals(items: list[dict], day: date) -> list[tuple[datetime, datetime]]:
    """Занятые интервалы на конкретный день (учитываем длительность услуг)."""
    intervals: list[tuple[datetime, datetime]] = []
    for booking in items:
        if booking.get("status") != "active" or booking.get("date") != day.isoformat():
            continue
        start = datetime.combine(day, _parse_hm(booking["time"]))
        minutes = int(booking.get("minutes", 60))
        intervals.append((start, start + timedelta(minutes=minutes)))
    return intervals


def _is_free(start: datetime, minutes: int, busy: list[tuple[datetime, datetime]]) -> bool:
    end = start + timedelta(minutes=minutes)
    return not any(start < busy_end and busy_start < end for busy_start, busy_end in busy)


def slots_for_day(
    day: date,
    minutes: int,
    now: datetime,
    schedule: dict | None = None,
    items: list[dict] | None = None,
) -> list[str]:
    """Свободные слоты дня в формате «ЧЧ:ММ» с учётом графика и загруженности."""
    if is_blocked(day):
        return []

    schedule = schedule or storage.load_schedule()
    items = items if items is not None else storage.load_bookings()["items"]

    work_start = datetime.combine(day, _parse_hm(schedule.get("work_start", "10:00")))
    work_end = datetime.combine(day, _parse_hm(schedule.get("work_end", "19:00")))
    step = timedelta(minutes=int(schedule.get("slot_minutes", 60)))
    lead = timedelta(minutes=int(schedule.get("lead_time_minutes", 0)))
    earliest = now + lead
    busy = _intervals(items, day)

    slots: list[str] = []
    current = work_start
    while current + timedelta(minutes=minutes) <= work_end:
        if current >= earliest and _is_free(current, minutes, busy):
            slots.append(current.strftime("%H:%M"))
        current += step
    return slots


def available_days(
    service: dict,
    now: datetime,
    schedule: dict | None = None,
    items: list[dict] | None = None,
    limit: int | None = None,
) -> list[tuple[date, list[str]]]:
    """Ближайшие дни, где есть свободные слоты для услуги."""
    schedule = schedule or storage.load_schedule()
    items = items if items is not None else storage.load_bookings()["items"]
    workdays = set(schedule.get("workdays", [1, 2, 3, 4, 5, 6]))
    horizon = int(schedule.get("horizon_days", 7))
    limit = int(limit or schedule.get("days_offered", 3))
    minutes = int(service.get("minutes", 60))

    result: list[tuple[date, list[str]]] = []
    for offset in range(horizon + 1):
        day = now.date() + timedelta(days=offset)
        if day.isoweekday() not in workdays:
            continue
        slots = slots_for_day(day, minutes, now, schedule, items)
        if slots:
            result.append((day, slots))
        if len(result) >= limit:
            break
    return result


def upcoming_for_user(user_id: int, now: datetime | None = None) -> list[dict]:
    """Активные записи пользователя, которые ещё не начались, ближайшие первыми."""
    now = now or datetime.now()
    items = storage.load_bookings()["items"]
    active = [
        booking
        for booking in items
        if booking.get("status") == "active"
        and booking.get("user_id") == user_id
        and is_upcoming(booking, now)
    ]
    return sorted(active, key=lambda booking: (booking["date"], booking["time"]))


def active_count(user_id: int, now: datetime | None = None) -> int:
    """Сколько у пользователя ещё не начавшихся записей (для лимита)."""
    return len(upcoming_for_user(user_id, now))


def make_draft(service: dict, day: date, slot: str) -> dict:
    return {
        "service_id": service["id"],
        "service_name": service["name"],
        "minutes": int(service.get("minutes", 60)),
        "price": int(service.get("price", 0)),
        "date": day.isoformat(),
        "time": slot,
    }


def create(user: dict, draft: dict, now: datetime) -> tuple[dict | None, str | None]:
    """Создаёт запись. Возвращает (запись, код_ошибки).

    Коды ошибок: ``busy`` — слот заняли, ``limit`` — слишком много записей.
    Проверки выполняются под замком в момент записи, поэтому двое
    одновременно не займут одно время.
    """
    schedule = storage.load_schedule()
    limit = int(schedule.get("max_active_per_user", 2))
    day = date.fromisoformat(draft["date"])
    minutes = int(draft["minutes"])

    def mutate(data: dict) -> tuple[dict | None, str | None]:
        items = data.setdefault("items", [])
        if draft["date"] in storage.load_blocks():
            return None, "blocked"
        mine = [
            booking
            for booking in items
            if booking.get("status") == "active"
            and booking.get("user_id") == user["user_id"]
            and is_upcoming(booking, now)
        ]
        if len(mine) >= limit:
            return None, "limit"

        start = datetime.combine(day, _parse_hm(draft["time"]))
        if not _is_free(start, minutes, _intervals(items, day)):
            return None, "busy"

        data["seq"] = int(data.get("seq", 1041)) + 1
        booking = {
            "id": f"R-{data['seq']}",
            "user_id": user["user_id"],
            "user_name": user.get("first_name") or "Клиент",
            "service_id": draft["service_id"],
            "service_name": draft["service_name"],
            "minutes": minutes,
            "price": int(draft["price"]),
            "date": draft["date"],
            "time": draft["time"],
            "status": "active",
            "created_at": now.isoformat(timespec="seconds"),
            "reminders": {},
        }
        items.append(booking)
        return booking, None

    return storage.modify_bookings(mutate)


def cancel(booking_id: str, user_id: int) -> dict | None:
    """Отменяет активную запись пользователя. Возвращает запись или None."""
    def mutate(data: dict) -> dict | None:
        for booking in data.get("items", []):
            if (
                booking.get("id") == booking_id
                and booking.get("user_id") == user_id
                and booking.get("status") == "active"
            ):
                booking["status"] = "cancelled"
                booking["cancelled_at"] = datetime.now().isoformat(timespec="seconds")
                return booking
        return None

    return storage.modify_bookings(mutate)


def find_user_booking(booking_id: str, user_id: int, now: datetime | None = None) -> dict | None:
    for booking in upcoming_for_user(user_id, now):
        if booking["id"] == booking_id:
            return booking
    return None


def by_id(booking_id: str, user_id: int | None = None) -> dict | None:
    """Ищет запись по номеру; при user_id проверяет владельца."""
    for booking in storage.load_bookings().get("items", []):
        if booking.get("id") != booking_id:
            continue
        if user_id is not None and booking.get("user_id") != user_id:
            continue
        return booking
    return None


def mark_confirmed(booking_id: str, user_id: int) -> dict | None:
    """Клиент нажал «Буду» в напоминании."""
    def mutate(data: dict) -> dict | None:
        for booking in data.get("items", []):
            if (
                booking.get("id") == booking_id
                and booking.get("user_id") == user_id
                and booking.get("status") == "active"
            ):
                booking["confirmed_at"] = datetime.now().isoformat(timespec="seconds")
                return booking
        return None

    return storage.modify_bookings(mutate)


def mark_reminder(booking_id: str, kind: str, status: str) -> bool:
    """Фиксирует, что напоминание отправлено или пропущено."""
    def mutate(data: dict) -> bool:
        for booking in data.get("items", []):
            if booking.get("id") == booking_id and booking.get("status") == "active":
                booking.setdefault("reminders", {})[kind] = status
                return True
        return False

    return storage.modify_bookings(mutate)


def is_confirmed(booking: dict) -> bool:
    """Клиент уже подтвердил визит кнопкой «Буду»."""
    return bool(booking.get("confirmed_at"))
