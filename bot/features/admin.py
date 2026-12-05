"""Админ-сводка по записям и управление расписанием."""
from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime, timedelta

from .. import storage, texts
from . import booking

_MONTHS = {
    "январ": 1,
    "янв": 1,
    "феврал": 2,
    "фев": 2,
    "март": 3,
    "мар": 3,
    "апрел": 4,
    "апр": 4,
    "май": 5,
    "мая": 5,
    "июн": 6,
    "июл": 7,
    "август": 8,
    "авг": 8,
    "сентябр": 9,
    "сент": 9,
    "сен": 9,
    "октябр": 10,
    "окт": 10,
    "ноябр": 11,
    "ноя": 11,
    "декабр": 12,
    "дек": 12,
}
_RELATIVE = {"сегодня": 0, "завтра": 1, "послезавтра": 2}
_ISO_DATE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DOTTED_DATE = re.compile(r"^(\d{1,2})[.\-/](\d{1,2})(?:[.\-/](\d{2,4}))?$")


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _year(value: str | None, now: datetime) -> tuple[int, bool]:
    if value is None:
        return now.year, False
    year = int(value)
    if year < 100:
        year += 2000
    return year, True


def _month_number(token: str) -> int | None:
    token = token.strip(".,")
    for stem, number in _MONTHS.items():
        if token == stem or token.startswith(stem):
            return number
    return None


def parse_date_arg(raw: str, now: datetime) -> date | None:
    """Разбирает дату из команды: ``8 дек``, ``08.12``, ``2026-12-08``, ``завтра``."""
    value = (raw or "").strip().casefold().replace("ё", "е")
    if not value:
        return None
    if value in _RELATIVE:
        return now.date() + timedelta(days=_RELATIVE[value])

    match = _ISO_DATE.fullmatch(value)
    if match:
        return _safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    match = _DOTTED_DATE.fullmatch(value)
    if match:
        year, explicit = _year(match.group(3), now)
        result = _safe_date(year, int(match.group(2)), int(match.group(1)))
        if result and not explicit and result < now.date():
            result = _safe_date(year + 1, int(match.group(2)), int(match.group(1)))
        return result

    parts = value.replace(",", " ").split()
    if len(parts) not in (2, 3) or not parts[0].isdigit():
        return None
    month = _month_number(parts[1])
    if month is None:
        return None

    year, explicit = _year(parts[2] if len(parts) == 3 else None, now)
    result = _safe_date(year, month, int(parts[0]))
    if result and not explicit and result < now.date():
        result = _safe_date(year + 1, month, int(parts[0]))
    return result


def free_rows(day: date, now: datetime) -> list[tuple[dict, list[str]]]:
    """Свободные слоты на день для каждой услуги (длительность влияет на сетку)."""
    return [
        (service, booking.slots_for_day(day, int(service.get("minutes", 60)), now))
        for service in storage.load_services()
    ]


def blocked_dates() -> list[date]:
    result: list[date] = []
    for raw in storage.load_blocks():
        try:
            result.append(date.fromisoformat(raw))
        except ValueError:
            continue
    return sorted(result)


def block_day(day: date) -> tuple[bool, int]:
    """Закрывает день. Возвращает (добавлено_впервые, активных_записей_в_этот_день)."""
    added = storage.add_block(day.isoformat())
    active = sum(
        1
        for record in storage.load_bookings().get("items", [])
        if record.get("status") == "active" and record.get("date") == day.isoformat()
    )
    return added, active


def unblock_day(day: date) -> bool:
    return storage.remove_block(day.isoformat())


def stats_text(now: datetime) -> str:
    data = storage.load_bookings()
    items = data.get("items", [])
    users = storage.load_users()

    active = [
        record
        for record in items
        if record.get("status") == "active" and booking.is_upcoming(record, now)
    ]
    cancelled = [booking for booking in items if booking.get("status") == "cancelled"]
    week_ago = now - timedelta(days=7)
    recent = [
        booking
        for booking in items
        if booking.get("created_at") and booking["created_at"][:10] >= week_ago.date().isoformat()
    ]

    top = Counter(booking["service_name"] for booking in active).most_common(3)
    top_lines = "\n".join(f"{index}. {name} — {count}" for index, (name, count) in enumerate(top, 1))
    if not top_lines:
        top_lines = "пока нет записей"

    tomorrow = (now + timedelta(days=1)).date()
    tomorrow_count = sum(1 for booking in active if booking["date"] == tomorrow.isoformat())

    nearest = sorted(active, key=lambda booking: (booking["date"], booking["time"]))[:3]
    nearest_lines = "\n".join(
        f"• {booking['id']} · {texts.fmt_booking_short(booking)} · {booking.get('user_name', '')}"
        for booking in nearest
    ) or "нет"

    return (
        "📊 Статистика студии\n\n"
        f"Активных записей: {len(active)}\n"
        f"Отменено: {len(cancelled)}\n"
        f"Создано за 7 дней: {len(recent)}\n"
        f"Пользователей в базе: {len(users)}\n"
        f"Записей на завтра ({texts.fmt_day(tomorrow)}): {tomorrow_count}\n\n"
        "Топ услуг:\n"
        f"{top_lines}\n\n"
        "Ближайшие записи:\n"
        f"{nearest_lines}"
    )
