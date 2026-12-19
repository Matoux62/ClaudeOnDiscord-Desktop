from __future__ import annotations

import functools
import logging
import webbrowser
from collections.abc import Callable

from ..core.credentials import CredentialStore
from ..core.settings import Settings

log = logging.getLogger(__name__)

_LINKS = {
    "discord_portal": "https://discord.com/developers/applications",
}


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
    def __init__(self, settings: Settings, credentials: CredentialStore,
                 paint_title_bar: Callable[[str, str, bool], None]) -> None:
        self._settings = settings
        self._credentials = credentials
        self._paint_title_bar = paint_title_bar

    @endpoint
    def snapshot(self) -> dict:
        return {"settings": self._settings.all(), "credentials": self._credentials.public()}

    @endpoint
    def update_settings(self, changes: dict) -> dict:
        return self._settings.update(changes)

    @endpoint
    def paint_title_bar(self, background: str, text: str, dark: bool) -> None:
        self._paint_title_bar(background, text, dark)

    @endpoint
    def open_link(self, name: str) -> None:
        webbrowser.open(_LINKS[name])

    @endpoint
    def set_discord_token(self, token: str) -> dict:
        self._credentials.set_discord_token(token)
        return self._credentials.public()

    @endpoint
    def delete_discord_token(self) -> dict:
        self._credentials.delete_discord_token()
        return self._credentials.public()
