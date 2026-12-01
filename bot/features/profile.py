"""Профили пользователей: имя, состояние диалога, история обращений."""
from __future__ import annotations

import logging
from datetime import datetime

from .. import storage

log = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_or_create(user_id: int, first_name: str = "", last_name: str = "") -> dict:
    first_name = (first_name or "").strip().strip("\ufeff")
    last_name = (last_name or "").strip().strip("\ufeff")
    users = storage.load_users()
    key = str(user_id)
    profile = users.get(key)
    if profile is None:
        profile = {
            "user_id": int(user_id),
            "first_name": first_name or "",
            "last_name": last_name or "",
            "visits": 0,
            "requests": 0,
            "state": "idle",
            "ctx": {},
            "created_at": _now_iso(),
            "last_seen": _now_iso(),
            "history": [],
        }
        log.info("Новый пользователь %s", user_id)
    else:
        if first_name and not profile.get("first_name"):
            profile["first_name"] = first_name
        if last_name and not profile.get("last_name"):
            profile["last_name"] = last_name
    users[key] = profile
    storage.save_users(users)
    return profile


def save(profile: dict) -> None:
    users = storage.load_users()
    users[str(profile["user_id"])] = profile
    storage.save_users(users)


def remember(profile: dict, text: str, limit: int = 20) -> None:
    """Короткая история обращений — для персонализации и отладки."""
    history = profile.setdefault("history", [])
    history.append({"text": text[:200], "at": _now_iso()})
    del history[:-limit]


def set_state(profile: dict, state: str, **ctx) -> None:
    profile["state"] = state
    profile["ctx"] = ctx


def reset_state(profile: dict) -> None:
    set_state(profile, "idle")
