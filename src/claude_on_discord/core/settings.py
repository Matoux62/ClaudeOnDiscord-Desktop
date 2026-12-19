from __future__ import annotations

import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import config
from . import jsonfile

DEFAULTS: dict[str, Any] = {
    "theme": "midnight",
    "accent": "",
    "bot_name": "Claude",
    "claude_model": "claude-haiku-5-5",
    "auto_channels": [],
    "reply_on_name": True,
    "effort": "medium",
    "history_limit": 15,
    "intercept_replies": False,
    "memory_reset_at": None,
    "timeout_enabled": True,
    "monthly_budget": 0.0,
    "close_to_tray": True,
    "autoconnect": True,
    "autostart": True,
    "last_guild": "",
    "last_channel": "",
}


def _bool(v: Any) -> bool:
    if not isinstance(v, bool):
        raise ValueError("This setting is either on or off.")
    return v


def _theme(v: Any) -> str:
    if not isinstance(v, str) or v not in config.THEMES:
        raise ValueError("This theme does not exist.")
    return v


def _accent(v: Any) -> str:
    if v == "" or (isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)):
        return v
    raise ValueError("The accent color must look like #1a2b3c.")


def _bot_name(v: Any) -> str:
    v = " ".join(str(v).split())
    if not 1 <= len(v) <= 32:
        raise ValueError("The bot name must be 1 to 32 characters long.")
    return v


def _model(v: Any) -> str:
    if v not in [m["id"] for m in config.CLAUDE_MODELS]:
        raise ValueError("This model is not available.")
    return v


def _id(v: Any) -> str:
    return str(int(v)) if v else ""


def _ids(v: Any) -> list[str]:
    return list(dict.fromkeys(_id(x) for x in v if x))


def _effort(v: Any) -> str:
    if v not in ("low", "medium", "high"):
        raise ValueError("Thinking is low, medium or high.")
    return v


def _history(v: Any) -> int:
    return max(1, min(int(v), 100))


def _timestamp(v: Any) -> float | None:
    return None if v is None else float(v)


def _budget(v: Any) -> float:
    v = float(v)
    if not 0 <= v <= 100_000:
        raise ValueError("The limit must be between 0 and 100,000 dollars.")
    return round(v, 2)


_VALIDATORS: dict[str, Callable[[Any], Any]] = {
    "theme": _theme,
    "accent": _accent,
    "bot_name": _bot_name,
    "claude_model": _model,
    "auto_channels": _ids,
    "reply_on_name": _bool,
    "effort": _effort,
    "history_limit": _history,
    "intercept_replies": _bool,
    "memory_reset_at": _timestamp,
    "timeout_enabled": _bool,
    "monthly_budget": _budget,
    "close_to_tray": _bool,
    "autoconnect": _bool,
    "autostart": _bool,
    "last_guild": _id,
    "last_channel": _id,
}


class Settings:
    def __init__(self, path: Path = config.SETTINGS_FILE) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._values = dict(DEFAULTS)
        for key, value in jsonfile.read(path).items():
            try:
                self._values[key] = _VALIDATORS[key](value)
            except (KeyError, TypeError, ValueError):
                continue

    def get(self, key: str) -> Any:
        with self._lock:
            return self._values[key]

    def all(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._values)

    def update(self, changes: dict[str, Any]) -> dict[str, Any]:
        clean = {}
        for key, value in changes.items():
            if key not in _VALIDATORS:
                raise ValueError(f"Unknown setting: {key}")
            clean[key] = _VALIDATORS[key](value)
        with self._lock:
            values = {**self._values, **clean}
            jsonfile.write(self._path, values)
            self._values = values
            return dict(values)
