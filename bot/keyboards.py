"""Сборка reply-клавиатур ВКонтакте.

Ограничения VK: до 5 кнопок в ряду, до 10 рядов, подпись до 40 символов,
payload — JSON-строка не длиннее 255 байт.
"""
from __future__ import annotations

import json
from datetime import date

from . import texts

MAX_PER_ROW = 5
MAX_ROWS = 10
MAX_LABEL = 40

COLORS = {"primary", "secondary", "positive", "negative"}


def button(label: str, action: str | None = None, color: str = "secondary", **fields) -> dict:
    action_data = {"type": "text", "label": label[:MAX_LABEL]}
    if action:
        action_data["payload"] = json.dumps({"a": action, **fields}, ensure_ascii=False)
    return {
        "action": action_data,
        "color": color if color in COLORS else "secondary",
    }


def keyboard(rows: list[list[dict]], one_time: bool = False) -> dict:
    rows = [row[:MAX_PER_ROW] for row in rows if row][:MAX_ROWS]
    return {"one_time": one_time, "inline": False, "buttons": rows}


def _back_to_menu() -> list[dict]:
    return [button("⬅️ В меню", "menu")]


def main_menu(is_admin: bool = False) -> dict:
    rows = [
        [button("📅 Записаться", "menu:book", "primary"), button("💳 Услуги и цены", "menu:services")],
        [button("📋 Мои записи", "menu:my"), button("❓ Частые вопросы", "menu:faq")],
        [button("ℹ️ Помощь", "menu:help")],
    ]
    if is_admin:
        rows.append([button("📊 Статистика", "menu:stats")])
    return keyboard(rows)


def services(service_list: list[dict]) -> dict:
    rows = [
        [button(texts.fmt_service_short(service), "bk:svc", "primary", id=service["id"])]
        for service in service_list
    ]
    rows.append(_back_to_menu())
    return keyboard(rows)


def days(days: list[tuple[date, list[str]]]) -> dict:
    rows: list[list[dict]] = []
    current: list[dict] = []
    for day, _slots in days:
        current.append(button(texts.fmt_day(day), "bk:day", "primary", d=day.isoformat()))
        if len(current) == 3:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([button("⬅️ Назад", "back")])
    return keyboard(rows)


def times(slots: list[str]) -> dict:
    rows: list[list[dict]] = []
    current: list[dict] = []
    for slot in slots:
        current.append(button(slot, "bk:time", "primary", t=slot))
        if len(current) == 4:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    rows.append([button("⬅️ Другой день", "back")])
    return keyboard(rows)


def confirm() -> dict:
    return keyboard([
        [button("✅ Подтвердить", "bk:ok", "positive"), button("❌ Отмена", "bk:no", "negative")],
    ])


def my_bookings(bookings: list[dict]) -> dict:
    rows = [
        [button(f"❌ Отменить {booking['id']}", "cancel", "negative", id=booking["id"])]
        for booking in bookings
    ]
    rows.append([button("📅 Записаться", "menu:book", "primary")])
    rows.append(_back_to_menu())
    return keyboard(rows)


def cancel_confirm(booking_id: str) -> dict:
    return keyboard([
        [button("✅ Да, отменить", "cancel:yes", "negative", id=booking_id)],
        [button("⬅️ Назад", "menu:my")],
    ])


def faq(entries: list[dict]) -> dict:
    rows = [
        [button(f"❓ {entry['question']}", "faq", "secondary", id=entry["id"])]
        for entry in entries[:6]
    ]
    rows.append([button("✍️ Свой вопрос", "faq:free", "primary")])
    rows.append(_back_to_menu())
    return keyboard(rows)


def faq_answer() -> dict:
    return keyboard([
        [button("📅 Записаться", "menu:book", "primary")],
        [button("⬅️ К вопросам", "menu:faq"), button("⬅️ В меню", "menu")],
    ])


def faq_free() -> dict:
    return keyboard([
        [button("⬅️ К вопросам", "menu:faq")],
    ])


def reminder(booking_id: str) -> dict:
    return keyboard([
        [
            button("✅ Буду", "rem:ok", "positive", id=booking_id),
            button("❌ Не смогу", "cancel", "negative", id=booking_id),
        ],
        [button("📋 Мои записи", "menu:my")],
    ])


def help_kb() -> dict:
    return keyboard([
        [button("📅 Записаться", "menu:book", "primary")],
        _back_to_menu(),
    ])


def back_only(action: str = "menu") -> dict:
    return keyboard([_back_to_menu()])
