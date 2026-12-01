"""Общие фикстуры: изолированный каталог данных на каждый тест."""
from __future__ import annotations

import shutil

import pytest

from bot import config


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    source = config.BASE_DIR / "data"
    target = tmp_path / "data"
    target.mkdir()
    for name in ("services.json", "schedule.json", "faq.json"):
        shutil.copy(source / name, target / name)
    monkeypatch.setattr(config, "DATA_DIR", target)
    return target
