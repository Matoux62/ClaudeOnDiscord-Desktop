from __future__ import annotations

import functools
import logging
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

from .. import __version__, config
from ..bot.brain import BrainError
from ..bot.controller import BotController, BotError
from ..core import jsonfile
from ..core.credentials import CredentialError, CredentialStore
from ..core.events import EventHub
from ..core.names import NameStore
from ..core.prompts import PromptStore
from ..core.settings import Settings
from ..core.usage import UsageStore
from ..system import windows

log = logging.getLogger(__name__)

_LINKS = {
    "claude_keys": "https://platform.claude.com/settings/keys",
    "claude_usage": "https://platform.claude.com/usage",
    "discord_portal": "https://discord.com/developers/applications",
}


def endpoint(method: Callable) -> Callable:
    @functools.wraps(method)
    def wrapper(self: Api, *args):
        try:
            return {"ok": True, "data": method(self, *args)}
        except (BotError, BrainError, ValueError) as exc:
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            log.exception("%s failed", method.__name__)
            return {"ok": False, "error": f"Unexpected error: {exc}"}
    return wrapper


class Api:
    def __init__(self, settings: Settings, credentials: CredentialStore, names: NameStore,
                 prompts: PromptStore, usage: UsageStore, hub: EventHub, bot: BotController,
                 paint_title_bar: Callable[[str, str, bool], None], pick_folder: Callable[[], str | None]) -> None:
        self._settings = settings
        self._credentials = credentials
        self._names = names
        self._prompts = prompts
        self._usage = usage
        self._hub = hub
        self._bot = bot
        self._paint_title_bar = paint_title_bar
        self._pick_folder = pick_folder

    @endpoint
    def snapshot(self) -> dict:
        return {
            **self._hub.snapshot(),
            **self._bot.state(),
            "settings": self._settings.all(),
            "models": config.CLAUDE_MODELS,
            "credentials": self._credentials.public(),
            "prompts": self._prompts.public(),
            "version": __version__,
            "data_dir": str(config.DATA_DIR),
            "installed": config.INSTALLED,
            "autostart_blocked": windows.autostart_blocked(),
        }

    @endpoint
    def poll(self, after: int) -> dict:
        return self._hub.poll(int(after))

    @endpoint
    def connect(self) -> None:
        self._bot.connect()

    @endpoint
    def disconnect(self) -> None:
        self._bot.disconnect()

    @endpoint
    def update_settings(self, changes: dict) -> dict:
        settings = self._settings.update(changes)
        if "autostart" in changes:
            windows.set_autostart(settings["autostart"])
        return settings

    @endpoint
    def paint_title_bar(self, background: str, text: str, dark: bool) -> None:
        self._paint_title_bar(background, text, dark)

    @endpoint
    def open_link(self, name: str) -> None:
        webbrowser.open(_LINKS[name])

    @endpoint
    def set_discord_token(self, token: str) -> dict:
        self._credentials.set_discord_token(token)
        self._bot.restart()
        return self._credentials.public()

    @endpoint
    def delete_discord_token(self) -> dict:
        self._bot.disconnect()
        self._credentials.delete_discord_token()
        return self._credentials.public()

    @endpoint
    def add_key(self, label: str, secret: str) -> dict:
        self._credentials.add_key(label, secret)
        return self._credentials.public()

    @endpoint
    def rename_key(self, key_id: str, label: str) -> dict:
        self._credentials.rename_key(key_id, label)
        return self._credentials.public()

    @endpoint
    def delete_key(self, key_id: str) -> dict:
        self._credentials.delete_key(key_id)
        return self._credentials.public()

    @endpoint
    def activate_key(self, key_id: str) -> dict:
        self._credentials.activate_key(key_id)
        return self._credentials.public()

    @endpoint
    def check_key(self, key_id: str) -> None:
        secret = self._credentials.key_secret(key_id)
        if not secret:
            raise CredentialError("This key is missing from Windows Credential Manager. Delete it and add it again.")
        self._bot.check_key(secret)

    @endpoint
    def open_channel(self, guild_id: str, channel_id: str) -> list[dict]:
        messages = self._bot.open_channel(channel_id)
        self._settings.update({"last_guild": guild_id, "last_channel": channel_id})
        return messages

    @endpoint
    def send(self, channel_id: str, text: str, reply_to: str = "") -> None:
        self._bot.send(channel_id, text, reply_to)

    @endpoint
    def delete_message(self, channel_id: str, message_id: str) -> None:
        self._bot.delete_message(channel_id, message_id)

    @endpoint
    def invite(self) -> None:
        webbrowser.open(self._bot.invite_url())

    @endpoint
    def react(self, channel_id: str) -> None:
        self._bot.react(channel_id)

    @endpoint
    def set_name(self, user_id: str, name: str) -> None:
        self._names.set(int(user_id), name)

    @endpoint
    def resolve_intercept(self, intercept_id: int, text: str | None, keep_timeout: bool = True) -> None:
        self._bot.resolve_intercept(int(intercept_id), text, bool(keep_timeout))

    @endpoint
    def reset_memory(self) -> dict:
        return self._settings.update({"memory_reset_at": time.time()})

    @endpoint
    def save_prompt(self, kind: str, name: str, text: str) -> dict:
        self._prompts.update(kind, name, text)
        return self._prompts.public()

    @endpoint
    def create_prompt(self, kind: str, name: str, text: str) -> dict:
        return {"name": self._prompts.create(kind, name, text), "prompts": self._prompts.public()}

    @endpoint
    def rename_prompt(self, kind: str, old: str, new: str) -> dict:
        return {"name": self._prompts.rename(kind, old, new), "prompts": self._prompts.public()}

    @endpoint
    def delete_prompt(self, kind: str, name: str) -> dict:
        self._prompts.delete(kind, name)
        return self._prompts.public()

    @endpoint
    def activate_prompt(self, kind: str, name: str) -> dict:
        self._prompts.select(kind, name)
        return self._prompts.public()

    @endpoint
    def try_prompt(self, text: str, sample: str) -> str:
        return self._bot.try_prompt(text, sample)

    @endpoint
    def usage(self, days: int, key_id: str = "") -> dict:
        return self._usage.report(int(days), key_id)

    @endpoint
    def clear_usage(self) -> None:
        self._usage.clear()

    @endpoint
    def open_data_folder(self) -> None:
        webbrowser.open(config.DATA_DIR.as_uri())

    @endpoint
    def import_credentials(self) -> dict:
        self._credentials.import_legacy()
        return self._credentials.public()

    @endpoint
    def import_folder(self) -> dict | None:
        folder = self._pick_folder()
        if not folder:
            return None
        base = Path(folder)
        base = base / "data" if (base / "data").is_dir() else base
        prompts, names = jsonfile.read(base / "prompts.json"), jsonfile.read(base / "names.json")
        if not prompts and not names:
            raise ValueError("This folder has no prompts.json or names.json file.")
        return {"added_prompts": self._prompts.import_presets(prompts), "added_names": self._names.merge(names),
                "prompts": self._prompts.public()}
