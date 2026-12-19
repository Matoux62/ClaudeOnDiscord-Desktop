import asyncio
import threading
import time
from datetime import datetime
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from claude_on_discord.bot.brain import BrainError
from claude_on_discord.bot.controller import BotController, BotError

ME = NS(id=1, display_name="ClaudeBot", bot=True)


def wait_until(condition, timeout=5.0):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.005)


class FakeBrain:
    def __init__(self):
        self.contexts = []
        self.answer = "hi"
        self.gate = threading.Event()
        self.gate.set()

    async def reply(self, ctx):
        self.contexts.append(ctx)
        while not self.gate.is_set():
            await asyncio.sleep(0.005)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class Typing:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


@pytest.fixture
def world(settings, credentials, hub):
    brain = FakeBrain()
    bot = BotController(settings, credentials, brain, hub)
    guild = MagicMock()
    guild.id, guild.owner_id = 10, 999
    channel = MagicMock(spec=discord.TextChannel)
    channel.id, channel.name, channel.guild = 11, "general", guild
    channel.send = AsyncMock()
    channel.typing = Typing
    history = []

    async def iterate(limit, after=None, oldest_first=None):
        for m in reversed(history[-limit:]):
            yield m
    channel.history = iterate
    bot.client = MagicMock()
    bot.client.user = ME
    bot.client.get_channel = lambda i: channel if i == 11 else None

    def message(text, uid=2, name="Paul", mention=False):
        author = MagicMock(spec=discord.Member)
        author.id, author.display_name, author.name, author.bot = uid, name, name.lower(), uid == 1
        m = MagicMock(spec=discord.Message)
        m.content = m.system_content = text
        m.is_system = lambda: False
        m.mentions = [ME] if mention else []
        m.role_mentions = m.channel_mentions = m.attachments = m.stickers = m.embeds = []
        m.reference, m.channel, m.author = None, channel, author
        m.created_at = datetime.now().astimezone()
        m.id = len(history) + 1
        history.append(m)
        return m

    yield NS(bot=bot, brain=brain, channel=channel, guild=guild, history=history, message=message,
             settings=settings, hub=hub)
    bot.loop.call_soon_threadsafe(bot.loop.stop)


def sent(w):
    return [c.args[0] for c in w.channel.send.call_args_list]


def logs(w):
    return [e["data"]["text"] for e in w.hub.poll(0)["events"] if e["kind"] == "log"]


def test_react_then_refuse_a_second_click(world):
    w = world
    w.message("I'm hungry")
    w.message("me again", uid=1)
    w.brain.gate.clear()
    w.bot.react("11")
    wait_until(lambda: w.brain.contexts)
    with pytest.raises(BotError, match="already"):
        w.bot.react("11")
    w.brain.gate.set()
    wait_until(lambda: sent(w) == ["hi"])
    assert w.brain.contexts[0].last_is_mine
    assert "Claude (you): me again" in w.brain.contexts[0].transcript


def test_failed_reply_is_logged(world):
    w = world
    w.message("yo")
    w.brain.answer = BrainError("no credit")
    w.bot.react("11")
    wait_until(lambda: logs(w))
    assert logs(w) == ["#general: no credit"] and sent(w) == []


def test_react_in_an_empty_channel(world):
    world.bot.react("11")
    wait_until(lambda: logs(world))
    assert "nothing to read" in logs(world)[0]
