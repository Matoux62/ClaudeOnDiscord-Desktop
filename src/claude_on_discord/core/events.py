from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

log = logging.getLogger("claude_on_discord")
_LEVELS = {"error": logging.ERROR, "warn": logging.WARNING}


class EventHub:
    def __init__(self, size: int = 1000) -> None:
        self._lock = threading.Lock()
        self._events: deque[dict] = deque(maxlen=size)
        self._seq = 0
        self._logs: deque[dict] = deque(maxlen=400)
        self._calls: dict[int, dict] = {}
        self._listeners: list[Callable[[str, dict], None]] = []

    def snapshot(self) -> dict:
        with self._lock:
            return {"seq": self._seq, "logs": list(self._logs), "calls": list(self._calls.values())}

    def listen(self, callback: Callable[[str, dict], None]) -> None:
        self._listeners.append(callback)

    def emit(self, kind: str, **data: Any) -> None:
        with self._lock:
            self._seq += 1
            self._events.append({"seq": self._seq, "kind": kind, "data": data})
            if kind == "log":
                self._logs.append(data)
            elif kind == "call":
                self._calls[data["id"]] = {**self._calls.get(data["id"], {}), **data}
                while len(self._calls) > 100:
                    del self._calls[next(iter(self._calls))]
        for callback in self._listeners:
            callback(kind, data)

    def log(self, level: str, text: str) -> None:
        log.log(_LEVELS.get(level, logging.INFO), text)
        self.emit("log", level=level, text=text, ts=time.time())

    def poll(self, after: int) -> dict:
        with self._lock:
            oldest = self._events[0]["seq"] if self._events else self._seq + 1
            if after > self._seq or after < oldest - 1:
                return {"seq": self._seq, "reset": True, "events": []}
            return {"seq": self._seq, "reset": False, "events": [e for e in self._events if e["seq"] > after]}
