"""Проверка разделения пользователей в демо-режиме."""
from __future__ import annotations

from bot import demo


def test_demo_ids_stable():
    assert demo.demo_user_id("Анна") == 100001
    assert demo.demo_user_id("Николай") == 100002
    assert demo.demo_user_id("Анна") == demo.demo_user_id("анна")


def test_different_names_are_different_users():
    assert demo.demo_user_id("Иван") != demo.demo_user_id("Мария")
