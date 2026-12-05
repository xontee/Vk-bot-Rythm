"""Диспетчер сообщений: команды, кнопки и состояние диалога (FSM).

Роутер не отправляет сообщения сам — он возвращает список объектов Reply
(текст + клавиатура). Отправкой занимается VK-клиент или демо-режим.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime

from . import config, keyboards, storage, texts
from .features import admin, booking, faq
from .features import profile as profiles

log = logging.getLogger(__name__)


@dataclass
class Reply:
    """Ответ бота. ``to_user_id`` задан только для уведомлений админу."""

    text: str
    keyboard: dict | None = None
    to_user_id: int | None = None


_GREETINGS = {
    "привет", "привет!", "здравствуйте", "здравствуй", "добрый день", "добрый вечер",
    "доброе утро", "хай", "hi", "hello", "салют", "start",
}
_TEXT_ACTIONS = {
    "записаться": "menu:book",
    "меню": "menu",
    "назад": "back",
    "отмена": "back",
    "помощь": "menu:help",
    "мои записи": "menu:my",
    "услуги": "menu:services",
    "услуги и цены": "menu:services",
    "частые вопросы": "menu:faq",
    "вопросы": "menu:faq",
    "в меню": "menu",
    "статистика": "menu:stats",
    "старт": "menu",
}
_JUNK_PREFIX = re.compile(r"^[^\w]+", re.UNICODE)
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


# --- публичная точка входа ------------------------------------------------

def handle(
    user_id: int,
    text: str = "",
    payload: dict | str | None = None,
    name: str | None = None,
    now: datetime | None = None,
    is_admin: bool | None = None,
) -> list[Reply]:
    """Обрабатывает сообщение и возвращает ответы бота.

    ``now`` и ``is_admin`` можно передать явно — это нужно тестам и демо.
    """
    settings = config.get_settings()
    now = now or datetime.now(settings.tz).replace(tzinfo=None)
    admin_flag = settings.is_admin(user_id) if is_admin is None else bool(is_admin)

    profile = profiles.get_or_create(user_id, first_name=name or "")
    profile["last_seen"] = datetime.now().isoformat(timespec="seconds")
    profile["requests"] = int(profile.get("requests", 0)) + 1

    text = (text or "").strip()
    if text:
        profiles.remember(profile, text)

    try:
        replies = _dispatch(profile, text, _as_dict(payload), now, admin_flag)
    except Exception:  # бот не должен падать из-за одного сообщения
        log.exception("Ошибка обработки сообщения от %s", user_id)
        replies = [Reply(texts.unknown(), keyboards.main_menu(admin_flag))]

    profiles.save(profile)
    return replies


def _as_dict(payload: dict | str | None) -> dict:
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str) and payload.strip():
        try:
            parsed = json.loads(payload)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            log.warning("Некорректный payload: %r", payload[:100])
    return {}


# --- маршрутизация --------------------------------------------------------

def _dispatch(profile, text, payload, now, admin_flag) -> list[Reply]:
    if text.startswith("/"):
        return _command(profile, text, now, admin_flag)

    action = payload.get("a")
    if action:
        return _action(profile, action, payload, now, admin_flag)

    plain = _plain(text)
    if plain in _GREETINGS:
        return _greet(profile, now, admin_flag, count_visit=False)
    if plain in _TEXT_ACTIONS:
        return _action(profile, _TEXT_ACTIONS[plain], {}, now, admin_flag)
    return _typed(profile, text, now, admin_flag)


def _command(profile, text: str, now, admin_flag: bool) -> list[Reply]:
    command, _, argument = text.partition(" ")
    command = command.split("@")[0].casefold()
    argument = argument.strip()

    if command in ("/start", "/menu"):
        return _greet(profile, now, admin_flag, count_visit=True)
    if command == "/help":
        profiles.reset_state(profile)
        return [
            Reply(
                texts.help_text(storage.load_schedule(), admin_flag),
                keyboards.help_kb(),
            )
        ]
    if command == "/my":
        return _my_bookings(profile, now, admin_flag)
    if command in ("/cancel", "/reset"):
        profiles.reset_state(profile)
        return [Reply(texts.reset_done(), keyboards.main_menu(admin_flag))]
    if command in ("/free", "/block", "/unblock"):
        if not admin_flag:
            return [Reply(texts.admin_denied(), keyboards.main_menu(False))]
        if command == "/free":
            return _admin_free(profile, argument, now, admin_flag)
        if command == "/block":
            return _admin_block(profile, argument, now, admin_flag)
        return _admin_unblock(profile, argument, now, admin_flag)
    if command == "/stats":
        if not admin_flag:
            return [Reply(texts.admin_denied(), keyboards.main_menu(False))]
        profiles.reset_state(profile)
        return [Reply(admin.stats_text(now), keyboards.main_menu(True))]
    if command == "/export":
        if not admin_flag:
            return [Reply(texts.admin_denied(), keyboards.main_menu(False))]
        return _export(admin_flag)

    return [Reply(texts.unknown(), keyboards.main_menu(admin_flag))]


def _action(profile, action: str, payload: dict, now, admin_flag: bool) -> list[Reply]:
    if action == "menu":
        return _show_menu(profile, texts.MENU_HINT, admin_flag)
    if action == "back":
        return _back(profile, now, admin_flag)
    if action in ("menu:book", "menu:services"):
        return _start_booking(profile, admin_flag)
    if action == "menu:my":
        return _my_bookings(profile, now, admin_flag)
    if action == "menu:faq":
        return _faq_list(profile, admin_flag)
    if action == "menu:help":
        profiles.reset_state(profile)
        return [
            Reply(
                texts.help_text(storage.load_schedule(), admin_flag),
                keyboards.help_kb(),
            )
        ]
    if action == "menu:stats":
        if not admin_flag:
            return [Reply(texts.admin_denied(), keyboards.main_menu(False))]
        profiles.reset_state(profile)
        return [Reply(admin.stats_text(now), keyboards.main_menu(True))]

    if action == "bk:svc":
        return _select_service(profile, payload.get("id", ""), now, admin_flag)
    if action == "bk:day":
        return _select_day(profile, payload.get("d", ""), now, admin_flag)
    if action == "bk:time":
        return _select_time(profile, payload.get("t", ""), now, admin_flag)
    if action == "bk:ok":
        return _confirm_booking(profile, now, admin_flag)
    if action == "bk:no":
        return _back(profile, now, admin_flag)

    if action == "cancel":
        return _cancel_prompt(profile, payload.get("id", ""), now, admin_flag)
    if action == "cancel:yes":
        return _cancel(profile, payload.get("id", ""), now, admin_flag)

    if action == "rem:ok":
        return _reminder_confirm(profile, payload.get("id", ""), admin_flag)

    if action == "faq":
        return _faq_answer(profile, payload.get("id", ""), admin_flag)
    if action == "faq:free":
        profiles.set_state(profile, "faq:free")
        return [Reply(texts.faq_prompt(), keyboards.faq_free())]

    log.warning("Неизвестное действие: %s", action)
    return _show_menu(profile, texts.unknown(), admin_flag)


# --- сценарии -------------------------------------------------------------

def _greet(profile, now, admin_flag: bool, count_visit: bool) -> list[Reply]:
    if count_visit:
        profile["visits"] = int(profile.get("visits", 0)) + 1
    profiles.reset_state(profile)
    upcoming = booking.upcoming_for_user(profile["user_id"], now)
    nearest = upcoming[0] if upcoming else None
    return [
        Reply(
            texts.greeting(profile.get("first_name") or "", int(profile.get("visits", 0)) > 1, nearest),
            keyboards.main_menu(admin_flag),
        )
    ]


def _show_menu(profile, text: str, admin_flag: bool, keyboard: dict | None = None) -> list[Reply]:
    profiles.reset_state(profile)
    return [Reply(text, keyboard or keyboards.main_menu(admin_flag))]


def _notify_admins(text: str) -> list[Reply]:
    """Уведомления в личные сообщения администраторам из ADMIN_IDS."""
    return [
        Reply(text, to_user_id=admin_id)
        for admin_id in sorted(config.get_settings().admin_ids)
    ]


def _admin_free(profile, argument: str, now, admin_flag: bool) -> list[Reply]:
    if not argument:
        return _show_menu(profile, texts.admin_free_usage(), admin_flag)
    day = admin.parse_date_arg(argument, now)
    if not day:
        return _show_menu(profile, texts.admin_free_usage(), admin_flag)
    if day < now.date():
        return _show_menu(profile, texts.admin_date_past(), admin_flag)
    if booking.is_blocked(day):
        return _show_menu(profile, texts.admin_day_blocked(day), admin_flag)
    return _show_menu(profile, texts.admin_free(day, admin.free_rows(day, now)), admin_flag)


def _admin_block(profile, argument: str, now, admin_flag: bool) -> list[Reply]:
    if not argument:
        return _show_menu(profile, texts.admin_block_usage(admin.blocked_dates()), admin_flag)
    day = admin.parse_date_arg(argument, now)
    if not day:
        return _show_menu(profile, texts.admin_block_usage(admin.blocked_dates()), admin_flag)
    if day < now.date():
        return _show_menu(profile, texts.admin_date_past(), admin_flag)
    added, active = admin.block_day(day)
    return _show_menu(profile, texts.admin_blocked(day, active, already=not added), admin_flag)


def _admin_unblock(profile, argument: str, now, admin_flag: bool) -> list[Reply]:
    if not argument:
        return _show_menu(profile, texts.admin_block_usage(admin.blocked_dates()), admin_flag)
    day = admin.parse_date_arg(argument, now)
    if not day:
        return _show_menu(profile, texts.admin_block_usage(admin.blocked_dates()), admin_flag)
    removed = admin.unblock_day(day)
    return _show_menu(profile, texts.admin_unblocked(day, removed), admin_flag)


def _start_booking(profile, admin_flag: bool) -> list[Reply]:
    services = storage.load_services()
    if not services:
        return _show_menu(profile, texts.no_slots(), admin_flag)
    profiles.set_state(profile, "book:svc")
    return [
        Reply(
            texts.services(services, storage.load_schedule()),
            keyboards.services(services),
        )
    ]


def _select_service(profile, service_id: str, now, admin_flag: bool) -> list[Reply]:
    service = booking.service_by_id(service_id)
    if not service:
        return _show_menu(profile, texts.unknown(), admin_flag)

    limit = int(storage.load_schedule().get("max_active_per_user", 2))
    if booking.active_count(profile["user_id"], now) >= limit:
        return _show_menu(profile, texts.limit_reached(limit), admin_flag)

    days = booking.available_days(service, now)
    if not days:
        return _show_menu(profile, texts.no_slots(), admin_flag)

    profiles.set_state(profile, "book:day", service_id=service["id"])
    return [Reply(texts.choose_day(service, days), keyboards.days(days))]


def _select_day(profile, day_iso: str, now, admin_flag: bool) -> list[Reply]:
    ctx = profile.get("ctx") or {}
    service = booking.service_by_id(ctx.get("service_id") or "")
    if not service:
        return _start_booking(profile, admin_flag)
    if booking.is_blocked(day_iso):
        return _show_menu(profile, texts.day_blocked(), admin_flag)

    days = booking.available_days(service, now)
    match = next(((day, slots) for day, slots in days if day.isoformat() == day_iso), None)
    if not match:
        if not days:
            return _show_menu(profile, texts.no_slots(), admin_flag)
        return [Reply("Этот день уже недоступен — вот актуальные варианты 👇", keyboards.days(days))]

    day, slots = match
    profiles.set_state(profile, "book:time", service_id=service["id"], date=day.isoformat())
    return [Reply(texts.choose_time(service, day, slots), keyboards.times(slots))]


def _select_time(profile, slot: str, now, admin_flag: bool) -> list[Reply]:
    ctx = profile.get("ctx") or {}
    service = booking.service_by_id(ctx.get("service_id") or "")
    if not service or not ctx.get("date"):
        return _start_booking(profile, admin_flag)
    if booking.is_blocked(ctx["date"]):
        return _show_menu(profile, texts.day_blocked(), admin_flag)

    day = date.fromisoformat(ctx["date"])
    slots = booking.slots_for_day(day, int(service.get("minutes", 60)), now)
    normalized = _normalize_time(slot)
    if normalized not in slots:
        return [Reply(texts.busy_slot(), keyboards.times(slots))]

    draft = booking.make_draft(service, day, normalized)
    profiles.set_state(profile, "book:confirm", **draft)
    return [Reply(texts.confirm(draft), keyboards.confirm())]


def _confirm_booking(profile, now, admin_flag: bool) -> list[Reply]:
    ctx = profile.get("ctx") or {}
    service = booking.service_by_id(ctx.get("service_id") or "")
    if not service or not ctx.get("date") or not ctx.get("time"):
        return _start_booking(profile, admin_flag)

    draft = booking.make_draft(service, date.fromisoformat(ctx["date"]), ctx["time"])
    created, error = booking.create(profile, draft, now)

    if error == "limit":
        limit = int(storage.load_schedule().get("max_active_per_user", 2))
        return _show_menu(profile, texts.limit_reached(limit), admin_flag)
    if error == "blocked":
        return _show_menu(profile, texts.day_blocked(), admin_flag)
    if error == "busy":
        slots = booking.slots_for_day(date.fromisoformat(draft["date"]), draft["minutes"], now)
        profiles.set_state(
            profile, "book:time", service_id=service["id"], date=draft["date"]
        )
        return [Reply(texts.busy_slot(), keyboards.times(slots))]

    profiles.reset_state(profile)
    replies = [Reply(texts.success(created), keyboards.main_menu(admin_flag))]
    replies.extend(_notify_admins(texts.admin_new_booking(created)))
    return replies


def _my_bookings(profile, now, admin_flag: bool) -> list[Reply]:
    items = booking.upcoming_for_user(profile["user_id"], now)
    profiles.reset_state(profile)
    return [Reply(texts.my_bookings(items), keyboards.my_bookings(items))]


def _cancel_prompt(profile, booking_id: str, now, admin_flag: bool) -> list[Reply]:
    target = booking.find_user_booking(booking_id, profile["user_id"], now)
    if not target:
        return _my_bookings(profile, now, admin_flag)
    return [Reply(texts.cancel_confirm(target), keyboards.cancel_confirm(booking_id))]


def _cancel(profile, booking_id: str, now, admin_flag: bool) -> list[Reply]:
    cancelled = booking.cancel(booking_id, profile["user_id"])
    if not cancelled:
        return _my_bookings(profile, now, admin_flag)
    profiles.reset_state(profile)
    replies = [Reply(texts.cancelled(cancelled), keyboards.main_menu(admin_flag))]
    replies.extend(_notify_admins(texts.admin_cancelled(cancelled)))
    return replies


def _reminder_confirm(profile, booking_id: str, admin_flag: bool) -> list[Reply]:
    """Клиент нажал «✅ Буду» в напоминании."""
    confirmed = booking.mark_confirmed(booking_id, profile["user_id"])
    profiles.reset_state(profile)
    if not confirmed:
        return [Reply(texts.reminder_missing(), keyboards.main_menu(admin_flag))]
    return [Reply(texts.reminder_confirmed(confirmed), keyboards.main_menu(admin_flag))]


def _faq_list(profile, admin_flag: bool) -> list[Reply]:
    entries = storage.load_faq()
    profiles.set_state(profile, "faq:list")
    if not entries:
        return _show_menu(profile, texts.faq_miss(), admin_flag)
    return [Reply(texts.faq_list(), keyboards.faq(entries))]


def _faq_answer(profile, entry_id: str, admin_flag: bool) -> list[Reply]:
    entry = faq.by_id(entry_id)
    if not entry:
        return _faq_list(profile, admin_flag)
    profiles.set_state(profile, "faq:list")
    return [Reply(texts.faq_answer(entry), keyboards.faq_answer())]


def _export(admin_flag: bool) -> list[Reply]:
    import csv

    config.ensure_dirs()
    items = storage.load_bookings().get("items", [])
    path = config.EXPORT_DIR / f"bookings_{datetime.now():%Y%m%d_%H%M%S}.csv"
    fields = [
        "id", "user_id", "user_name", "service_id", "service_name",
        "date", "time", "status", "price", "created_at",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(items)
    return [
        Reply(
            f"📎 Выгрузка готова: {path.name}\nЗаписей: {len(items)}.\n"
            "Файл сохранён в папке exports проекта.",
            keyboards.main_menu(admin_flag),
        )
    ]


def _back(profile, now, admin_flag: bool) -> list[Reply]:
    state = profile.get("state", "idle")
    ctx = profile.get("ctx") or {}
    service = booking.service_by_id(ctx.get("service_id") or "") if ctx else None

    if state in ("book:day", "book:time", "book:confirm") and service:
        days = booking.available_days(service, now)
        if not days:
            return _show_menu(profile, texts.no_slots(), admin_flag)
        profiles.set_state(profile, "book:day", service_id=service["id"])
        return [Reply(texts.choose_day(service, days), keyboards.days(days))]

    if state == "faq:free":
        return _faq_list(profile, admin_flag)

    return _show_menu(profile, texts.MENU_HINT, admin_flag)


# --- обработка свободного текста -----------------------------------------

def _typed(profile, text: str, now, admin_flag: bool) -> list[Reply]:
    state = profile.get("state", "idle")
    ctx = profile.get("ctx") or {}
    plain = _plain(text)

    if state == "book:svc":
        service = _match_service(text)
        if service:
            return _select_service(profile, service["id"], now, admin_flag)
        return [Reply("Выберите услугу кнопкой 👇", keyboards.services(storage.load_services()))]

    if state == "book:day":
        service = booking.service_by_id(ctx.get("service_id") or "")
        days = booking.available_days(service, now) if service else []
        day = _match_day(text, days)
        if day:
            return _select_day(profile, day.isoformat(), now, admin_flag)
        return [Reply("Выберите день кнопкой 👇", keyboards.days(days))]

    if state == "book:time":
        service = booking.service_by_id(ctx.get("service_id") or "")
        slots = (
            booking.slots_for_day(date.fromisoformat(ctx["date"]), int(service.get("minutes", 60)), now)
            if service and ctx.get("date")
            else []
        )
        normalized = _normalize_time(text)
        if normalized in slots:
            return _select_time(profile, normalized, now, admin_flag)
        return [Reply("Выберите время кнопкой 👇", keyboards.times(slots))]

    if state == "book:confirm":
        if plain in {"да", "ок", "окей", "верно", "подтверждаю", "yes"}:
            return _confirm_booking(profile, now, admin_flag)
        if plain in {"нет", "неверно", "no"}:
            return _back(profile, now, admin_flag)

    entry = faq.search(text)
    if entry:
        profiles.set_state(profile, "faq:list")
        return [Reply(texts.faq_answer(entry), keyboards.faq_answer())]

    if state == "faq:free":
        return [Reply(texts.faq_miss(), keyboards.faq(storage.load_faq()))]

    return _show_menu(profile, texts.unknown(), admin_flag)


# --- мелкие помощники -----------------------------------------------------

def _plain(text: str) -> str:
    """Убирает эмодзи-префикс и знаки по краям: «📅 Записаться!» → «записаться»."""
    value = _JUNK_PREFIX.sub("", (text or "").strip().casefold())
    return value.strip(" !?.,!").strip()


def _normalize_time(value: str) -> str:
    match = _TIME_RE.match(value.strip()) if value else None
    if not match:
        return ""
    hours, minutes = int(match.group(1)), int(match.group(2))
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        return ""
    return f"{hours:02d}:{minutes:02d}"


def _match_service(text: str) -> dict | None:
    needle = _plain(text)
    if not needle:
        return None
    for service in storage.load_services():
        name = service.get("name", "").casefold()
        if name and (needle in name or name in needle):
            return service
    return None


def _match_day(text: str, days: list[tuple[date, list[str]]]) -> date | None:
    needle = _plain(text)
    if not needle:
        return None
    for day, _slots in days:
        if needle == day.isoformat() or needle in texts.fmt_day(day).casefold():
            return day
    return None
