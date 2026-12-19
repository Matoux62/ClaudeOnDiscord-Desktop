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

log = logging.getLogger(__name__)


class BotError(RuntimeError):
    pass


class BotController:
    def __init__(self, credentials: CredentialStore, hub: EventHub) -> None:
        self.credentials = credentials
        self.hub = hub
        self.client: discord.Client | None = None
        self._status: dict[str, Any] = {"state": "off", "text": "Offline", "bot": None}
        self._session: asyncio.Task | None = None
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
        return {"status": dict(self._status)}

    async def _connect(self) -> None:
        if not self.running:
            self._set_status("connecting", "Connecting…")
            self._session = asyncio.create_task(self._run_session())

    async def _disconnect(self) -> None:
        if self._session:
            self._session.cancel()
            await asyncio.gather(self._session, return_exceptions=True)
            self._session = None
        self._set_status("off", "Offline", bot=None)

    def _set_status(self, state: str, text: str, **extra: Any) -> None:
        self._status.update(state=state, text=text, **extra)
        self.hub.emit("status", **self._status)

    async def _run_session(self) -> None:
        try:
            await self._run_client(self.credentials.discord_token())
            error = "Discord closed the connection."
        except discord.LoginFailure:
            error = "Discord rejected the token. Replace it in the Keys page."
        except (OSError, aiohttp.ClientError):
            error = "Discord is unreachable. Check your internet connection."
        except Exception as exc:
            log.exception("Bot session failed")
            error = f"The bot stopped: {exc or type(exc).__name__}"
        self._set_status("error", error, bot=None)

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
            self._set_status("online", "Online", bot={
                "id": str(me.id), "name": me.display_name, "avatar": me.display_avatar.with_size(128).url})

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
