"""Обёртка над VK API: отправка сообщений, имена пользователей, LongPoll."""
from __future__ import annotations

import json
import logging
import random
import threading
import time
from typing import Iterator

log = logging.getLogger(__name__)


class VkClient:
    def __init__(self, token: str, group_id: int) -> None:
        # импорт внутри, чтобы демо-режим и тесты работали без vk_api
        import vk_api
        from vk_api.bot_longpoll import VkBotLongPoll

        self._session = vk_api.VkApi(token=token)
        self.api = self._session.get_api()
        self.longpoll = VkBotLongPoll(self._session, group_id)
        self._names: dict[int, str] = {}
        # send и users.get вызываются и из LongPoll, и из потока напоминаний
        self._api_lock = threading.Lock()

    def user_name(self, user_id: int) -> str:
        if user_id in self._names:
            return self._names[user_id]
        name = ""
        try:
            with self._api_lock:
                info = self.api.users.get(user_ids=str(user_id), fields="first_name")[0]
            name = (info.get("first_name") or "").strip()
        except Exception as exc:  # имя не критично для работы бота
            log.warning("Не удалось получить имя %s: %s", user_id, exc)
        self._names[user_id] = name
        return name

    def send(self, peer_id: int, text: str, keyboard: dict | None = None) -> bool:
        params = {
            "peer_id": peer_id,
            "message": text,
            "random_id": random.getrandbits(31),
        }
        if keyboard:
            params["keyboard"] = json.dumps(keyboard, ensure_ascii=False)
        with self._api_lock:
            try:
                self.api.messages.send(**params)
                return True
            except Exception as exc:
                log.error("Отправка не удалась (%s), повтор через секунду", exc)
                time.sleep(1)
                try:
                    self.api.messages.send(**params)
                    return True
                except Exception:
                    log.exception("Не удалось отправить сообщение %s", peer_id)
                    return False

    def listen(self) -> Iterator[tuple[int, int, str, str | None]]:
        """Отдаёт (peer_id, user_id, text, payload) входящих сообщений."""
        from vk_api.bot_longpoll import VkBotEventType

        for event in self.longpoll.listen():
            if event.type != VkBotEventType.MESSAGE_NEW:
                continue
            obj = event.object
            message = obj.get("message", obj) if isinstance(obj, dict) else getattr(obj, "message", obj)
            if not isinstance(message, dict):
                continue
            if message.get("out"):
                continue  # сообщения самого сообщества
            peer_id = message.get("peer_id") or message.get("from_id")
            user_id = message.get("from_id") or peer_id
            if not peer_id or not user_id:
                continue
            yield int(peer_id), int(user_id), message.get("text") or "", message.get("payload")
