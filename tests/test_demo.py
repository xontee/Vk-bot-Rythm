"""Проверка разделения пользователей в демо-режиме."""
from __future__ import annotations

from bot import demo


def test_demo_ids_stable():
    assert demo.demo_user_id("Анна") == 100001
    assert demo.demo_user_id("Николай") == 100002
    assert demo.demo_user_id("Анна") == demo.demo_user_id("анна")


def test_different_names_are_different_users():
    assert demo.demo_user_id("Иван") != demo.demo_user_id("Мария")


def test_demo_admin_toggle_unlocks_admin_commands(monkeypatch, capsys, data_dir):
    answers = iter(["Анна", "/block завтра", "/admin", "/block завтра", "exit"])
    monkeypatch.setattr("builtins.input", lambda *args: next(answers))

    demo.run_demo()

    out = capsys.readouterr().out
    assert "только администратору" in out
    assert "Админ-режим включён" in out
    assert "закрыт для записи" in out
