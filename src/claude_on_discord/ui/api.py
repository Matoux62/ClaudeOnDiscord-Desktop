from __future__ import annotations

import functools
import logging
from collections.abc import Callable

from ..core.settings import Settings

log = logging.getLogger(__name__)


def endpoint(method: Callable) -> Callable:
    @functools.wraps(method)
    def wrapper(self: Api, *args):
        try:
            return {"ok": True, "data": method(self, *args)}
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            log.exception("%s failed", method.__name__)
            return {"ok": False, "error": f"Unexpected error: {exc}"}
    return wrapper


class Api:
    def __init__(self, settings: Settings, paint_title_bar: Callable[[str, str, bool], None]) -> None:
        self._settings = settings
        self._paint_title_bar = paint_title_bar

    @endpoint
    def snapshot(self) -> dict:
        return {"settings": self._settings.all()}

    @endpoint
    def update_settings(self, changes: dict) -> dict:
        return self._settings.update(changes)

    @endpoint
    def paint_title_bar(self, background: str, text: str, dark: bool) -> None:
        self._paint_title_bar(background, text, dark)
