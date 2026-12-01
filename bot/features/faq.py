"""Поиск по базе частых вопросов без LLM: ключевые стемы + нормализация."""
from __future__ import annotations

import re

from .. import storage

_CLEAN = re.compile(r"[^\w\s]+", re.UNICODE)


def normalize(text: str) -> str:
    text = (text or "").lower().replace("ё", "е")
    text = _CLEAN.sub(" ", text)
    return " ".join(text.split())


def _score(normalized_query: str, entry: dict) -> int:
    """Очки = сумма длин совпавших ключевых стемов (длинные важнее коротких)."""
    total = 0
    for keyword in entry.get("keywords", []):
        stem = normalize(keyword)
        if stem and stem in normalized_query:
            total += len(stem)
    return total


def search(query: str) -> dict | None:
    normalized = normalize(query)
    if not normalized:
        return None
    best: dict | None = None
    best_score = 0
    for entry in storage.load_faq():
        score = _score(normalized, entry)
        if score > best_score:
            best, best_score = entry, score
    return best


def by_id(entry_id: str) -> dict | None:
    for entry in storage.load_faq():
        if entry.get("id") == entry_id:
            return entry
    return None
