"""Все тексты бота в одном месте: проще править и проверять.

Сообщения ВКонтакте не поддерживают markdown, поэтому форматируем
обычными переносами строк, «•» и эмодзи.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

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
        "Напомним перед встречей. Если планы изменятся — "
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


def help_text(schedule: dict, is_admin: bool = False) -> str:
    start = schedule.get("work_start", "10:00")
    end = schedule.get("work_end", "19:00")
    lines = [
        "ℹ️ Помощь",
        "",
        "Что я умею:",
        "• 📅 записывать на консультацию;",
        "• 📋 показывать и отменять ваши записи;",
        "• ⏰ напоминать о встрече за сутки и за час;",
        "• ❓ отвечать на частые вопросы;",
        "• 💳 рассказывать про услуги и цены.",
        "",
        "Команды:",
        "/start — меню",
        "/my — мои записи",
        "/cancel — передумал",
        "/help — эта справка",
    ]
    if is_admin:
        lines += [
            "",
            "Администратор:",
            "/stats — статистика",
            "/export — выгрузка CSV",
            "/free 8 дек — свободное время на день",
            "/block 8 дек — закрыть день",
            "/unblock 8 дек — снова открыть день",
        ]
    lines += [
        "",
        f"Студия работает {workdays_note(schedule)}, {start}–{end} (МСК).",
        "По сложным вопросам пишите администратору: @rhythm_admin",
    ]
    return "\n".join(lines)


def unknown() -> str:
    return (
        "Не понял сообщение 🙃\n\n"
        "Я лучше всего понимаю кнопки и команды. "
        "Нажмите «Помощь», чтобы увидеть, что я умею."
    )


def reminder(booking: dict, kind: str, now: datetime) -> str:
    """Текст напоминания за сутки (``24h``) или за час (``1h``)."""
    day = date.fromisoformat(booking["date"])
    start = datetime.combine(day, time.fromisoformat(booking["time"]))
    minutes_left = int((start - now).total_seconds() // 60)

    if kind == "1h":
        title = "⏰ Консультация через час" if minutes_left > 45 else "⏰ Консультация совсем скоро"
        when = f"сегодня в {booking['time']}"
    else:
        title = "⏰ Напоминание о консультации"
        if day == now.date() + timedelta(days=1):
            when = f"завтра в {booking['time']}"
        elif day == now.date():
            when = f"сегодня в {booking['time']}"
        else:
            when = f"{fmt_day(day)} в {booking['time']}"

    return (
        f"{title}\n\n"
        f"Когда: {when}\n"
        f"Услуга: {booking['service_name']}\n"
        f"Номер записи: {booking['id']}\n\n"
        "Всё в силе? Если не сможете — отмените запись, время достанется другому."
    )


def reminder_confirmed(booking: dict) -> str:
    return (
        "✅ Отлично, ждём вас!\n\n"
        f"{fmt_booking_short(booking)}\n"
        f"Номер записи: {booking['id']}"
    )


def reminder_missing() -> str:
    return (
        "Не нашёл активную запись — возможно, она уже отменена.\n\n"
        "Откройте «Мои записи», чтобы проверить актуальные."
    )


def _admin_booking_lines(booking: dict) -> str:
    return (
        f"Номер: {booking['id']}\n"
        f"Услуга: {booking['service_name']}\n"
        f"Когда: {fmt_booking_short(booking)}\n"
        f"Стоимость: {fmt_price(booking.get('price', 0))}"
    )


def admin_new_booking(booking: dict) -> str:
    return (
        "🔔 Новая запись\n\n"
        f"{_admin_booking_lines(booking)}\n"
        f"Клиент: {booking.get('user_name') or 'Клиент'} "
        f"(vk.com/id{booking['user_id']})"
    )


def admin_cancelled(booking: dict) -> str:
    return (
        "🔕 Запись отменена\n\n"
        f"{_admin_booking_lines(booking)}\n"
        f"Клиент: {booking.get('user_name') or 'Клиент'} "
        f"(vk.com/id{booking['user_id']})\n\n"
        "Слот снова свободен."
    )


def _count_ru(value: int, one: str, few: str, many: str) -> str:
    last_two = value % 100
    last = value % 10
    if 11 <= last_two <= 14:
        word = many
    elif last == 1:
        word = one
    elif 2 <= last <= 4:
        word = few
    else:
        word = many
    return f"{value} {word}"


def _admin_date_hint(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]}"


def admin_free_usage() -> str:
    return (
        "🕒 Свободное время\n\n"
        "Напишите дату после команды:\n"
        "/free 8 дек\n"
        "/free 2026-12-08\n"
        "/free 08.12\n"
        "/free завтра"
    )


def admin_date_past() -> str:
    return "⛔ Эта дата уже прошла. Укажите сегодняшнюю или будущую."


def admin_day_blocked(day: date) -> str:
    return (
        f"🔒 {fmt_day(day)} закрыт для записи.\n\n"
        f"Открыть день: /unblock {_admin_date_hint(day)}"
    )


def admin_free(day: date, rows: list[tuple[dict, list[str]]]) -> str:
    lines = [f"🕒 Свободное время: {fmt_day(day)}", ""]
    for service, slots in rows:
        title = (
            f"{service.get('emoji', '•')} {service['name']} · "
            f"{service.get('minutes', 60)} мин"
        )
        if slots:
            lines.append(f"{title}\n{', '.join(slots)}")
        else:
            lines.append(f"{title}\n— нет свободных окон")
        lines.append("")
    lines.append(f"Закрыть день: /block {_admin_date_hint(day)}")
    return "\n".join(lines).rstrip()


def admin_block_usage(dates: list[date]) -> str:
    lines = ["🔒 Закрытые дни", ""]
    if dates:
        for day in dates[:20]:
            lines.append(f"• {fmt_day(day)} — /unblock {_admin_date_hint(day)}")
        if len(dates) > 20:
            lines.append(f"…и ещё {len(dates) - 20}")
    else:
        lines.append("Пока нет закрытых дней.")
    lines += ["", "Закрыть день: /block 8 дек"]
    return "\n".join(lines)


def admin_blocked(day: date, active: int, already: bool) -> str:
    head = (
        f"🔒 {fmt_day(day)} уже закрыт."
        if already
        else f"🔒 {fmt_day(day)} закрыт для записи."
    )
    lines = [head, ""]
    if active:
        lines.append(
            f"⚠️ На этот день уже {_count_ru(active, 'активная запись', 'активные записи', 'активных записей')}. "
            "Они сохранятся — отменить их можно у клиента в «Мои записи»."
        )
    else:
        lines.append("Новых записей на этот день не будет.")
    lines += ["", f"Открыть снова: /unblock {_admin_date_hint(day)}"]
    return "\n".join(lines)


def admin_unblocked(day: date, removed: bool) -> str:
    if not removed:
        return f"🔓 {fmt_day(day)} и так открыт — в списке закрытых его нет."
    return f"🔓 {fmt_day(day)} снова открыт для записи."


def day_blocked() -> str:
    return (
        "🔒 Этот день закрыт администратором для записи.\n\n"
        "Выберите другой день в «Записаться»."
    )


def admin_denied() -> str:
    return "🔒 Эта команда доступна только администратору студии."


def reset_done() -> str:
    return "Хорошо, вернулись в меню. Чем помочь?"
