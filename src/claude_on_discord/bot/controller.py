from __future__ import annotations

import asyncio
import contextlib
import itertools
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any

import aiohttp
import discord

from ..core.credentials import CredentialStore
from ..core.events import EventHub
from ..core.names import NameStore
from ..core.settings import Settings
from .brain import BrainError, ClaudeBrain, Context, TimeoutRequest, check_key
from .text import contains_name, message_view, now_sentence, readable, transcript_line

log = logging.getLogger(__name__)

_RETRY_MIN, _RETRY_MAX = 5.0, 60.0
# Looking further back than the messages Claude reads finds its older replies, so it does not repeat itself.
_OWN_LOOKBACK = 60
_OWN_OLDER_MAX = 8
_AUTO_PAUSE = 3.0
_TYPING_AFTER_REVIEW = 2.0
_TIMEOUT_COOLDOWN = 15.0


class BotError(RuntimeError):
    pass


class BotController:
    def __init__(self, settings: Settings, credentials: CredentialStore, names: NameStore,
                 brain: ClaudeBrain, hub: EventHub) -> None:
        self.settings = settings
        self.credentials = credentials
        self.names = names
        self.brain = brain
        self.hub = hub
        self.client: discord.Client | None = None
        self._status: dict[str, Any] = {"state": "off", "text": "Offline", "bot": None}
        self._session: asyncio.Task | None = None
        self._retry_in = _RETRY_MIN
        self._watched = 0
        self._reacting: set[int] = set()
        self._tasks: set[asyncio.Task] = set()
        self._auto_pending: dict[int, discord.Message] = {}
        self._auto_channels: set[int] = set()
        self._intercepts: dict[int, tuple[dict, asyncio.Future]] = {}
        self._intercept_ids = itertools.count(1)
        self._last_timeout = -_TIMEOUT_COOLDOWN
        self._warned_guilds: set[int] = set()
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
        return {"status": dict(self._status), "guilds": self._guilds(),
                "intercepts": [dict(data) for data, _ in list(self._intercepts.values())]}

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
        content = members = True
        self._retry_in = _RETRY_MIN
        while True:
            self._set_status("connecting", "Connecting…")
            try:
                await self._run_client(token, content, members)
            except discord.LoginFailure:
                self._fail("Discord rejected the token. Replace it in the Keys page.")
                return
            except discord.PrivilegedIntentsRequired:
                if members:
                    members = False
                    self.hub.log("warn", "Turn on Server Members Intent and Message Content Intent in the Discord "
                                         "Developer Portal (Bot tab), then reconnect the bot.")
                elif content:
                    content = False
                else:
                    self._fail("Discord refused the connection (intents).")
                    return
                continue
            except (OSError, aiohttp.ClientError) as exc:
                reason = str(exc) or type(exc).__name__
            except Exception as exc:
                log.exception("Bot session failed")
                reason = str(exc) or type(exc).__name__
            else:
                reason = "connection closed"
            wait, self._retry_in = self._retry_in, min(self._retry_in * 2, _RETRY_MAX)
            self._set_status("retrying", f"Offline, retrying in {wait:.0f} s")
            self.hub.log("warn", f"Discord is unreachable ({reason}). Retrying in {wait:.0f} s.")
            await asyncio.sleep(wait)

    def _fail(self, text: str) -> None:
        self._set_status("error", text, bot=None)
        self.hub.log("error", text)

    async def _run_client(self, token: str, content: bool, members: bool) -> None:
        intents = discord.Intents.none()
        intents.guilds = intents.guild_messages = True
        intents.message_content = content
        intents.members = members
        self.client = client = discord.Client(intents=intents, allowed_mentions=discord.AllowedMentions.none())
        self._register_handlers(client)
        try:
            await client.start(token)
        finally:
            self._auto_pending.clear()
            for task in self._tasks:
                task.cancel()
            self.client = None
            with contextlib.suppress(Exception):
                await client.close()

    def _register_handlers(self, client: discord.Client) -> None:
        def online() -> None:
            me = client.user
            self._retry_in = _RETRY_MIN
            came_online = self._status["state"] != "online"
            self._set_status("online", "Online", bot={
                "id": str(me.id), "name": me.display_name, "avatar": me.display_avatar.with_size(128).url,
                "content_intent": client.intents.message_content})
            self.hub.emit("guilds", guilds=self._guilds())
            if came_online:
                self.hub.log("info", f"{me.display_name} is online.")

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

        @client.event
        async def on_message(message: discord.Message) -> None:
            if message.channel.id == self._watched:
                self.hub.emit("message", message=self._view(message))
            self._maybe_auto_reply(message)

        @client.event
        async def on_message_edit(_: discord.Message, after: discord.Message) -> None:
            if after.channel.id == self._watched:
                self.hub.emit("message_edit", message=self._view(after))

        @client.event
        async def on_raw_message_delete(event: discord.RawMessageDeleteEvent) -> None:
            if event.channel_id == self._watched:
                self.hub.emit("message_delete", id=str(event.message_id))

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

    def _name_of(self, user: discord.abc.User) -> str:
        if self.client and self.client.user and user.id == self.client.user.id:
            return self.settings.get("bot_name")
        return self.names.get(user.id, user.display_name)

    def _view(self, message: discord.Message) -> dict:
        return message_view(message, self.client.user.id, self._name_of)

    def _channel(self, channel_id: int | str) -> discord.TextChannel:
        if self.client is None or not self.client.is_ready():
            raise BotError("The bot is offline.")
        channel = self.client.get_channel(int(channel_id))
        if not isinstance(channel, discord.TextChannel):
            raise BotError("This channel was not found.")
        perms = channel.permissions_for(channel.guild.me)
        if not perms.view_channel or not perms.read_message_history:
            raise BotError(f"The bot is not allowed to read #{channel.name}.")
        return channel

    def _discord(self, coro) -> Any:
        try:
            return self._call(coro)
        except discord.Forbidden as exc:
            raise BotError("Discord refused: the bot is missing a permission.") from exc
        except discord.NotFound as exc:
            raise BotError("This message or channel no longer exists.") from exc
        except discord.HTTPException as exc:
            raise BotError(f"Discord refused the request: {exc.text or exc}") from exc

    def open_channel(self, channel_id: str, limit: int = 60) -> list[dict]:
        async def run() -> list[dict]:
            channel = self._channel(channel_id)
            self._watched = channel.id
            messages = [self._view(m) async for m in channel.history(limit=limit)]
            return messages[::-1]
        return self._discord(run())

    def send(self, channel_id: str, text: str, reply_to: str = "") -> None:
        text = text.strip()
        if not text:
            raise BotError("The message is empty.")
        if len(text) > 2000:
            raise BotError("Discord limits messages to 2000 characters.")

        async def run() -> None:
            mentions = discord.AllowedMentions(everyone=False, roles=False, users=True, replied_user=False)
            channel = self._channel(channel_id)
            reference = None
            if reply_to:
                reference = channel.get_partial_message(int(reply_to)).to_reference(fail_if_not_exists=False)
            await channel.send(text, reference=reference, allowed_mentions=mentions)
            self.hub.log("bot", f"#{channel.name}, written by you: {text}")
        self._discord(run())

    def delete_message(self, channel_id: str, message_id: str) -> None:
        async def run() -> None:
            message = await self._channel(channel_id).fetch_message(int(message_id))
            if message.author.id != self.client.user.id:
                raise BotError("Only the bot's own messages can be deleted.")
            await message.delete()
        self._discord(run())

    def invite_url(self) -> str:
        bot = self._status["bot"]
        if not bot:
            raise BotError("Connect the bot first.")
        permissions = discord.Permissions(view_channel=True, send_messages=True, read_message_history=True,
                                          moderate_members=True)
        return discord.utils.oauth_url(int(bot["id"]), permissions=permissions, scopes=("bot",))

    def react(self, channel_id: str) -> None:
        async def run() -> None:
            channel = self._channel(channel_id)
            if channel.id in self._reacting:
                raise BotError("Claude is already writing in this channel.")
            self._spawn(self._react_safely(channel))
        self._call(run())

    def _spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    def _mentions_me(self, message: discord.Message) -> bool:
        me = self.client.user
        if me in message.mentions:
            return True
        ref = message.reference.resolved if message.reference else None
        if isinstance(ref, discord.Message) and ref.author.id == me.id:
            return True
        return self.settings.get("reply_on_name") and contains_name(message.content, self.settings.get("bot_name"))

    def _maybe_auto_reply(self, message: discord.Message) -> None:
        if (message.author.bot or message.is_system() or not isinstance(message.channel, discord.TextChannel)
                or str(message.channel.id) not in self.settings.get("auto_channels")
                or not self._mentions_me(message)):
            return
        # While Claude is busy in a channel, only the latest mention is kept.
        self._auto_pending[message.channel.id] = message
        if message.channel.id not in self._auto_channels:
            self._auto_channels.add(message.channel.id)
            self._spawn(self._auto_reply(message.channel.id))

    async def _auto_reply(self, channel_id: int) -> None:
        try:
            while channel_id in self._auto_pending:
                if channel_id not in self._reacting:
                    trigger = self._auto_pending.pop(channel_id)
                    await self._react_safely(trigger.channel, trigger)
                await asyncio.sleep(_AUTO_PAUSE)
        finally:
            self._auto_channels.discard(channel_id)

    async def _react_safely(self, channel: discord.TextChannel, trigger: discord.Message | None = None) -> None:
        self._reacting.add(channel.id)
        try:
            await self._react(channel, trigger)
        except (BrainError, BotError) as exc:
            self.hub.log("error", f"#{channel.name}: {exc}")
        except discord.HTTPException as exc:
            self.hub.log("error", f"#{channel.name}: Discord refused ({exc.text or exc}).")
        except Exception as exc:
            log.exception("Reply in #%s failed", channel.name)
            self.hub.log("error", f"#{channel.name}: unexpected error ({exc}).")
        finally:
            self._reacting.discard(channel.id)

    async def _react(self, channel: discord.TextChannel, trigger: discord.Message | None) -> None:
        me_id = self.client.user.id
        limit = self.settings.get("history_limit")
        reset = self.settings.get("memory_reset_at")
        after = datetime.fromtimestamp(reset).astimezone() if reset else None
        fetched = [m async for m in channel.history(limit=max(limit, _OWN_LOOKBACK), after=after, oldest_first=False)]
        fetched.reverse()
        messages = fetched[-limit:]
        if not messages:
            raise BotError("there is nothing to read in this channel (it is empty, or the memory was cleared).")
        if not trigger and not self.client.intents.message_content and not any(
                m.content for m in messages if m.author.id != me_id):
            raise BotError("Discord hides message text. Turn on Message Content Intent in the Developer Portal.")

        since_me = []
        for m in reversed(messages):
            if m.author.id == me_id:
                break
            since_me.append(m)
        target = trigger or next((m for m in since_me if not m.author.bot and self._mentions_me(m)), None)

        now = datetime.now().astimezone()
        own_older = [readable(m, self._name_of, now) for m in fetched[:-limit] if m.author.id == me_id and m.content]
        context = Context(
            transcript="\n".join(transcript_line(m, me_id, self._name_of, now) for m in messages),
            now=now_sentence(now),
            mention_author=self._name_of(target.author) if target else None,
            last_is_mine=target is None and not since_me,
            own_older=own_older[-_OWN_OLDER_MAX:],
            timeout_targets=await self._timeout_targets(channel.guild, [m.author.id for m in since_me]),
        )
        # Discord would keep showing the typing indicator during the review, so it only appears afterwards.
        review = self.settings.get("intercept_replies")
        async with contextlib.nullcontext() if review else channel.typing():
            text, timeout = await self.brain.reply(context, f"#{channel.name}")
        if not text:
            self.hub.log("warn", f"#{channel.name}: Claude had nothing to say.")
            return
        if review:
            decision = await self._intercept(channel, target, text, timeout)
            if decision is None:
                self.hub.log("info", f"#{channel.name}: reply canceled, nothing was sent.")
                return
            text, keep_timeout = decision
            timeout = timeout if keep_timeout else None
            async with channel.typing():
                await asyncio.sleep(_TYPING_AFTER_REVIEW)
        if timeout:
            await self._apply_timeout(channel.guild, timeout)
        reference = target.to_reference(fail_if_not_exists=False) if target else None
        await channel.send(text, reference=reference, mention_author=False)
        self.hub.log("bot", f"#{channel.name}: {text}")

    async def _intercept(self, channel: discord.TextChannel, target: discord.Message | None,
                         text: str, timeout: TimeoutRequest | None) -> tuple[str, bool] | None:
        iid = next(self._intercept_ids)
        now = datetime.now().astimezone()
        data = {
            "id": iid, "channel": str(channel.id), "channel_name": channel.name, "text": text,
            "author": self._name_of(target.author) if target else "",
            "quote": readable(target, self._name_of, now)[:300] if target else "",
            "timeout": f"Time out {timeout.name} for {timeout.minutes} min ({timeout.reason})" if timeout else "",
        }
        future = asyncio.get_running_loop().create_future()
        self._intercepts[iid] = (data, future)
        self.hub.emit("intercept", **data)
        try:
            return await future
        finally:
            del self._intercepts[iid]
            self.hub.emit("intercept_done", id=iid)

    def resolve_intercept(self, intercept_id: int, text: str | None, keep_timeout: bool = True) -> None:
        if text is not None:
            text = text.strip()
            if not text:
                raise BotError("The message is empty.")
            if len(text) > 2000:
                raise BotError("Discord limits messages to 2000 characters.")

        async def run() -> None:
            entry = self._intercepts.get(intercept_id)
            if entry is None or entry[1].done():
                raise BotError("This reply is no longer waiting.")
            entry[1].set_result(None if text is None else (text, keep_timeout))
        self._call(run())

    @staticmethod
    async def _member(guild: discord.Guild, user_id: int) -> discord.Member | None:
        member = guild.get_member(user_id)
        if member is None:
            with contextlib.suppress(discord.HTTPException):
                member = await guild.fetch_member(user_id)
        return member

    @staticmethod
    def _can_timeout(member: discord.Member | None) -> bool:
        if member is None or member.bot or member.timed_out:
            return False
        guild = member.guild
        return not (member.id == guild.owner_id or member.guild_permissions.administrator
                    or member.top_role >= guild.me.top_role)

    async def _timeout_targets(self, guild: discord.Guild, user_ids: list[int]) -> dict[str, int]:
        if not self.settings.get("timeout_enabled"):
            return {}
        if not guild.me.guild_permissions.moderate_members:
            if guild.id not in self._warned_guilds:
                self._warned_guilds.add(guild.id)
                self.hub.log("warn", f'Claude cannot time anyone out on "{guild.name}": the bot needs the '
                                     '"Time out members" permission.')
            return {}
        targets: dict[str, int] = {}
        for uid in dict.fromkeys(user_ids):
            member = await self._member(guild, uid)
            if self._can_timeout(member):
                name = self._name_of(member)
                targets[f"{name} ({member.name})" if name in targets else name] = uid
        return targets

    async def _apply_timeout(self, guild: discord.Guild, request: TimeoutRequest) -> None:
        if time.monotonic() - self._last_timeout < _TIMEOUT_COOLDOWN:
            self.hub.log("warn", f"Timeout of {request.name} skipped: another one just happened.")
            return
        # Rights may have changed while Claude was writing or while the reply was under review.
        member = await self._member(guild, request.user_id)
        if not self._can_timeout(member):
            self.hub.log("warn", f"{request.name} cannot be timed out.")
            return
        try:
            await member.timeout_for(timedelta(minutes=request.minutes), reason=f"{request.reason} (by Claude)")
        except discord.HTTPException as exc:
            self.hub.log("error", f"Could not time out {request.name}: {exc.text or exc}")
            return
        self._last_timeout = time.monotonic()
        self.hub.log("bot", f"{request.name} is timed out for {request.minutes} min: {request.reason}")

    def try_prompt(self, system: str, sample: str) -> str:
        lines = sample.strip().splitlines()
        if not lines:
            raise BotError('Write a sample conversation, one message per line ("Paul: hi").')
        author = lines[-1].split("] ", 1)[-1].split(":", 1)[0].strip()[:40]
        context = Context(transcript=sample.strip(), now=now_sentence(datetime.now().astimezone()),
                          mention_author=author)
        return self._call(self.brain.reply(context, "Prompt test", system), timeout=200.0)[0]

    def check_key(self, secret: str) -> None:
        self._call(check_key(secret), timeout=45.0)
