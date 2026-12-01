"""Поиск по частым вопросам."""
from __future__ import annotations

import pytest

from bot.features import faq


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Сколько стоит консультация?", "price"),
        ("а цены какие?", "price"),
        ("Как отменить запись?", "cancel"),
        ("можно перенести на другой день", "cancel"),
        ("где вы находитесь", "place"),
        ("как оплатить картой", "payment"),
        ("что такое пробное занятие", "trial"),
        ("абракадабра", None),
    ],
)
def test_search(data_dir, query, expected):
    entry = faq.search(query)
    assert (entry or {}).get("id") == expected


def test_by_id(data_dir):
    assert faq.by_id("price")["question"].startswith("Сколько стоит")
    assert faq.by_id("nope") is None
