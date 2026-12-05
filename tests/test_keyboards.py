"""Проверки клавиатур на лимиты ВКонтакте.

VK молча обрежет «неправильную» клавиатуру, поэтому проверяем заранее:
до 5 кнопок в ряду, до 10 рядов, подпись до 40 символов, payload до 255 байт.
"""
from __future__ import annotations

from datetime import datetime

import pytest

from bot import keyboards, storage
from bot.features import booking


def _assert_valid(keyboard: dict) -> None:
    assert keyboard["inline"] is False
    assert len(keyboard["buttons"]) <= 10
    for row in keyboard["buttons"]:
        assert 1 <= len(row) <= 5
        for button in row:
            action = button["action"]
            assert action["type"] == "text"
            assert 0 < len(action["label"]) <= 40
            assert len(action.get("payload", "").encode("utf-8")) <= 255
            if action.get("payload"):
                assert action["payload"].startswith("{")


def _all_keyboards() -> list[dict]:
    services = storage.load_services()
    faq_entries = storage.load_faq()
    day = booking.available_days(services[0], datetime(2026, 12, 1, 9, 0))[0][0]
    draft = booking.make_draft(services[0], day, "10:00")
    fake_booking = {"id": "R-1042", **draft}
    return [
        keyboards.main_menu(),
        keyboards.main_menu(True),
        keyboards.services(services),
        keyboards.days([(day, ["10:00", "11:00"])]),
        keyboards.times(["10:00", "11:00", "12:00", "13:00", "14:00"]),
        keyboards.confirm(),
        keyboards.my_bookings([fake_booking]),
        keyboards.cancel_confirm("R-1042"),
        keyboards.reminder("R-1042"),
        keyboards.faq(faq_entries),
        keyboards.faq_answer(),
        keyboards.faq_free(),
        keyboards.help_kb(),
        keyboards.back_only(),
    ]


@pytest.mark.parametrize("index", range(14))
def test_keyboard_limits(data_dir, index):
    _assert_valid(_all_keyboards()[index])


def test_faq_keyboard_has_free_question(data_dir):
    labels = [
        button["action"]["label"]
        for row in keyboards.faq(storage.load_faq())["buttons"]
        for button in row
    ]
    assert "✍️ Свой вопрос" in labels
