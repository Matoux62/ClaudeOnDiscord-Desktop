from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
from typing import Any

import aiohttp
import discord

from ..core.credentials import CredentialStore
from ..core.events import EventHub
from . import brain

log = logging.getLogger(__name__)

_RETRY_MIN, _RETRY_MAX = 5.0, 60.0


class BotError(RuntimeError):
    pass


class BotController:
    def __init__(self, credentials: CredentialStore, hub: EventHub) -> None:
        self.credentials = credentials
        self.hub = hub
        self.client: discord.Client | None = None
        self._status: dict[str, Any] = {"state": "off", "text": "Offline", "bot": None}
        self._session: asyncio.Task | None = None
        self._retry_in = _RETRY_MIN
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self._run_loop, name="bot", daemon=True).start()

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def _call(self, coro, timeout: float = 30.0) -> Any:
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        try:
            return future.result(timeout)
        except TimeoutError:
            future.cancel()
            raise BotError("Discord is taking too long to respond.") from None

    def connect(self) -> None:
        if not self.credentials.discord_token():
            raise BotError("Add the Discord bot token first.")
        self._call(self._connect())

    def disconnect(self) -> None:
        self._call(self._disconnect())

    def restart(self) -> None:
        if self.running:
            self.disconnect()
            self.connect()

    def shutdown(self) -> None:
        with contextlib.suppress(Exception):
            self._call(self._disconnect(), timeout=5.0)

    @property
    def running(self) -> bool:
        return self._session is not None and not self._session.done()

    def state(self) -> dict:
        return {"status": dict(self._status), "guilds": self._guilds()}

    async def _connect(self) -> None:
        if not self.running:
            self._session = asyncio.create_task(self._run_session())

    async def _disconnect(self) -> None:
        if self._session:
            self._session.cancel()
            await asyncio.gather(self._session, return_exceptions=True)
            self._session = None
        self._set_status("off", "Offline", bot=None)
        self.hub.emit("guilds", guilds=[])

    def _set_status(self, state: str, text: str, **extra: Any) -> None:
        self._status.update(state=state, text=text, **extra)
        self.hub.emit("status", **self._status)

    async def _run_session(self) -> None:
        token = self.credentials.discord_token()
        self._retry_in = _RETRY_MIN
        while True:
            self._set_status("connecting", "Connecting…")
            try:
                await self._run_client(token)
            except discord.LoginFailure:
                self._set_status("error", "Discord rejected the token. Replace it in the Keys page.", bot=None)
                return
            except (OSError, aiohttp.ClientError) as exc:
                log.warning("Discord is unreachable: %s", exc)
            except Exception:
                log.exception("Bot session failed")
            wait, self._retry_in = self._retry_in, min(self._retry_in * 2, _RETRY_MAX)
            self._set_status("retrying", f"Offline, retrying in {wait:.0f} s")
            await asyncio.sleep(wait)

    async def _run_client(self, token: str) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        self.client = client = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self._register_handlers(client)
        try:
            await client.start(token)
        finally:
            self.client = None
            with contextlib.suppress(Exception):
                await client.close()

    def _register_handlers(self, client: discord.Client) -> None:
        def online() -> None:
            me = client.user
            self._retry_in = _RETRY_MIN
            self._set_status("online", "Online", bot={
                "id": str(me.id), "name": me.display_name, "avatar": me.display_avatar.with_size(128).url})
            self.hub.emit("guilds", guilds=self._guilds())

        async def guilds_changed(*_: Any) -> None:
            self.hub.emit("guilds", guilds=self._guilds())

        @client.event
        async def on_ready() -> None:
            online()

        @client.event
        async def on_resumed() -> None:
            online()

        @client.event
        async def on_disconnect() -> None:
            if self.client is client and self._status["state"] == "online":
                self._set_status("retrying", "Reconnecting…")

        for name in ("on_guild_join", "on_guild_remove", "on_guild_channel_create", "on_guild_channel_delete",
                     "on_guild_channel_update"):
            setattr(client, name, guilds_changed)

    def _guilds(self) -> list[dict]:
        client = self.client
        if client is None or not client.is_ready():
            return []
        result = []
        for guild in sorted(client.guilds, key=lambda g: g.name.lower()):
            channels = []
            for ch in sorted(guild.text_channels,
                             key=lambda c: (c.category.position if c.category else -1, c.position)):
                perms = ch.permissions_for(guild.me)
                if perms.view_channel:
                    channels.append({"id": str(ch.id), "name": ch.name, "topic": ch.topic or "",
                                     "category": ch.category.name if ch.category else "",
                                     "writable": perms.send_messages and perms.read_message_history})
            result.append({"id": str(guild.id), "name": guild.name, "channels": channels})
        return result

    def check_key(self, secret: str) -> None:
        self._call(brain.check_key(secret), timeout=45.0)
