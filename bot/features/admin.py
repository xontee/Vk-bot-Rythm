"""Админ-сводка по записям."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta

from .. import storage, texts
from . import booking


def stats_text(now: datetime) -> str:
    data = storage.load_bookings()
    items = data.get("items", [])
    users = storage.load_users()

    active = [booking for booking in items if booking.get("status") == "active"]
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
