"""Все тексты бота в одном месте: проще править и проверять.

Сообщения ВКонтакте не поддерживают markdown, поэтому форматируем
обычными переносами строк, «•» и эмодзи.
"""
from __future__ import annotations

from datetime import date

WEEKDAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
MONTHS = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]

MENU_HINT = "Выберите пункт меню 👇"


def fmt_day(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]}, {day.day} {MONTHS[day.month - 1]}"


def fmt_price(price: int) -> str:
    return "бесплатно" if not price else f"{price:,}".replace(",", " ") + " ₽"


def workdays_note(schedule: dict) -> str:
    days = set(schedule.get("workdays", [1, 2, 3, 4, 5, 6]))
    if days == {1, 2, 3, 4, 5, 6, 7}:
        return "ежедневно"
    if days == {1, 2, 3, 4, 5, 6}:
        return "ежедневно, кроме воскресенья"
    if days == {1, 2, 3, 4, 5}:
        return "по будням"
    return ", ".join(WEEKDAYS[day - 1] for day in sorted(days))


def fmt_service_short(service: dict) -> str:
    return f"{service.get('emoji', '•')} {service['name']}"


def fmt_service_full(service: dict) -> str:
    minutes = service.get("minutes", 60)
    return f"{fmt_service_short(service)} · {minutes} мин · {fmt_price(service.get('price', 0))}"


def fmt_booking_short(booking: dict) -> str:
    day = date.fromisoformat(booking["date"])
    return f"{fmt_day(day)}, {booking['time']} · {booking['service_name']}"


def fmt_booking_card(booking: dict) -> str:
    return f"• {booking['id']} · {fmt_booking_short(booking)}"


def greeting(name: str, returning: bool, nearest: dict | None = None) -> str:
    hello = "С возвращением" if returning else "Здравствуйте"
    address = f"{hello}, {name}! 👋" if name else f"{hello}! 👋"
    lines = [
        address,
        "",
        "Я бот студии «Ритм»: записываю на консультации и отвечаю на частые вопросы.",
    ]
    if nearest:
        lines += ["", f"📌 Ваша ближайшая запись: {fmt_booking_short(nearest)}."]
    lines += ["", MENU_HINT]
    return "\n".join(lines)


def services(service_list: list[dict], schedule: dict) -> str:
    lines = ["💳 Услуги и цены", ""]
    lines += [f"• {fmt_service_full(service)}" for service in service_list]
    lines += [
        "",
        f"Работаем {workdays_note(schedule)}, "
        f"{schedule.get('work_start', '10:00')}–{schedule.get('work_end', '19:00')}.",
        "",
        "Выберите услугу, чтобы записаться 👇",
    ]
    return "\n".join(lines)


def choose_day(service: dict, days: list[tuple[date, list[str]]]) -> str:
    return (
        f"📅 Запись: {fmt_service_full(service)}\n\n"
        "Выберите удобный день — показываю только те, где есть свободное время:"
    )


def choose_time(service: dict, day: date, slots: list[str]) -> str:
    return (
        f"🕒 {fmt_day(day)} · {service['name']}\n\n"
        f"Свободное время ({len(slots)}):\n"
        "Выберите слот 👇"
    )


def confirm(draft: dict) -> str:
    day = date.fromisoformat(draft["date"])
    return (
        "Проверьте запись:\n\n"
        f"• Услуга: {draft['service_name']}\n"
        f"• Дата: {fmt_day(day)}\n"
        f"• Время: {draft['time']}\n"
        f"• Длительность: {draft['minutes']} мин\n"
        f"• Стоимость: {fmt_price(draft['price'])}\n\n"
        "Всё верно?"
    )


def success(booking: dict) -> str:
    day = date.fromisoformat(booking["date"])
    return (
        "✅ Готово, вы записаны!\n\n"
        f"Номер записи: {booking['id']}\n"
        f"Услуга: {booking['service_name']}\n"
        f"Когда: {fmt_day(day)} в {booking['time']}\n"
        f"Стоимость: {fmt_price(booking['price'])}\n\n"
        "Напомним за сутки до встречи. Если планы изменятся — "
        "«Мои записи» в меню, слот освободится."
    )


def my_bookings(bookings: list[dict]) -> str:
    if not bookings:
        return (
            "📋 У вас пока нет активных записей.\n\n"
            "Хотите выбрать время? Нажмите «Записаться»."
        )
    lines = ["📋 Ваши активные записи:", ""]
    lines += [fmt_booking_card(booking) for booking in bookings]
    lines += ["", "Можно отменить запись кнопкой ниже 👇"]
    return "\n".join(lines)


def busy_slot() -> str:
    return "😔 Увы, это время только что заняли. Выберите другой слот — список обновлён."


def limit_reached(limit: int) -> str:
    return (
        f"У вас уже {limit} активные записи — больше не записываю, чтобы слоты "
        "не простаивали.\n\nОтмените одну в «Мои записи» и возвращайтесь."
    )


def no_slots() -> str:
    return (
        "На ближайшие дни свободных слотов нет 😔\n\n"
        "Попробуйте позже или напишите администратору — подберём время вручную."
    )


def cancelled(booking: dict) -> str:
    return f"✅ Запись {booking['id']} отменена. Слот снова свободен."


def cancel_confirm(booking: dict) -> str:
    return (
        "Точно отменить запись?\n\n"
        f"{fmt_booking_card(booking)}\n\n"
        "Время освободится для других."
    )


def faq_list() -> str:
    return (
        "❓ Частые вопросы\n\n"
        "Выберите вопрос кнопкой ниже или просто напишите свой — постараюсь найти ответ."
    )


def faq_answer(entry: dict) -> str:
    return f"❓ {entry['question']}\n\n{entry['answer']}"


def faq_miss() -> str:
    return (
        "Не нашёл ответа на этот вопрос 🤔\n\n"
        "Можно записаться на консультацию — там ответит преподаватель. "
        "Или выберите вопрос из списка."
    )


def faq_prompt() -> str:
    return "Напишите вопрос одним сообщением — поищу ответ в базе знаний."


def help_text(schedule: dict) -> str:
    start = schedule.get("work_start", "10:00")
    end = schedule.get("work_end", "19:00")
    return (
        "ℹ️ Помощь\n\n"
        "Что я умею:\n"
        "• 📅 записывать на консультацию;\n"
        "• 📋 показывать и отменять ваши записи;\n"
        "• ❓ отвечать на частые вопросы;\n"
        "• 💳 рассказывать про услуги и цены.\n\n"
        "Команды:\n"
        "/start — меню\n"
        "/my — мои записи\n"
        "/cancel — передумал\n"
        "/help — эта справка\n\n"
        f"Студия работает {workdays_note(schedule)}, {start}–{end} (МСК).\n"
        "По сложным вопросам пишите администратору: @rhythm_admin"
    )


def unknown() -> str:
    return (
        "Не понял сообщение 🙃\n\n"
        "Я лучше всего понимаю кнопки и команды. "
        "Нажмите «Помощь», чтобы увидеть, что я умею."
    )


def admin_denied() -> str:
    return "🔒 Эта команда доступна только администратору студии."


def reset_done() -> str:
    return "Хорошо, вернулись в меню. Чем помочь?"
