import asyncio
import threading
import time
from datetime import datetime
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from claude_on_discord.bot import controller as module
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
def world(settings, credentials, names, hub, monkeypatch):
    monkeypatch.setattr(module, "_AUTO_PAUSE", 0.0)
    brain = FakeBrain()
    bot = BotController(settings, credentials, names, brain, hub)
    guild = MagicMock()
    guild.id, guild.owner_id = 10, 999
    channel = MagicMock(spec=discord.TextChannel)
    channel.id, channel.name, channel.guild = 11, "general", guild
    channel.send = AsyncMock()
    channel.typing = Typing
    history = []

    async def iterate(limit, after=None, oldest_first=None):
        for m in reversed(history[-limit:]):
            if after is None or m.created_at > after:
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

    def receive(m):
        async def run():
            bot._maybe_auto_reply(m)
        bot._call(run())

    yield NS(receive=receive, bot=bot, brain=brain, channel=channel, guild=guild, history=history, message=message,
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


def test_auto_reply_only_where_enabled_and_when_mentioned(world):
    w = world
    w.receive(w.message("hey", mention=True))
    w.settings.update({"auto_channels": ["11"]})
    w.receive(w.message("nothing to see"))
    w.receive(w.message("myself", uid=1, mention=True))
    target = w.message("you there?", mention=True)
    w.receive(target)
    wait_until(lambda: sent(w) == ["hi"])
    assert [c.mention_author for c in w.brain.contexts] == ["Paul"]
    target.to_reference.assert_called_once()


def test_only_the_latest_mention_is_kept_while_busy(world):
    w = world
    w.settings.update({"auto_channels": ["11"]})
    w.brain.gate.clear()
    w.receive(w.message("1", name="One", uid=21, mention=True))
    wait_until(lambda: len(w.brain.contexts) == 1)
    w.receive(w.message("2", name="Two", uid=22, mention=True))
    w.receive(w.message("3", name="Three", uid=23, mention=True))
    w.brain.gate.set()
    wait_until(lambda: len(sent(w)) == 2)
    assert [c.mention_author for c in w.brain.contexts] == ["One", "Three"]


def test_name_trigger_can_be_turned_off(world):
    w = world
    w.settings.update({"auto_channels": ["11"], "reply_on_name": False})
    w.receive(w.message("Claude?"))
    w.settings.update({"reply_on_name": True})
    w.receive(w.message("claude, you there?", name="Lea", uid=3))
    wait_until(lambda: sent(w))
    assert [c.mention_author for c in w.brain.contexts] == ["Lea"]


def test_history_limit_and_older_own_messages(world):
    w = world
    w.settings.update({"history_limit": 2})
    w.message("my old joke", uid=1)
    w.message("too old")
    w.message("three")
    w.message("four")
    w.bot.react("11")
    wait_until(lambda: sent(w))
    (ctx,) = w.brain.contexts
    assert "three" in ctx.transcript and "four" in ctx.transcript and "old" not in ctx.transcript
    assert ctx.own_older == ["my old joke"]


def test_nickname_is_given_to_claude(world):
    w = world
    w.bot.names.set(2, "The Boss")
    w.message("yo", mention=True)
    w.bot.react("11")
    wait_until(lambda: sent(w))
    (ctx,) = w.brain.contexts
    assert ctx.mention_author == "The Boss" and "The Boss: yo" in ctx.transcript


def test_reply_waits_for_review(world, monkeypatch):
    w = world
    monkeypatch.setattr(module, "_TYPING_AFTER_REVIEW", 0.0)
    w.settings.update({"intercept_replies": True})
    w.message("yo", mention=True)
    w.bot.react("11")
    wait_until(lambda: w.bot.state()["intercepts"])
    (item,) = w.bot.state()["intercepts"]
    assert item["text"] == "hi" and item["quote"] == "yo" and sent(w) == []
    with pytest.raises(BotError, match="empty"):
        w.bot.resolve_intercept(item["id"], " ")
    w.bot.resolve_intercept(item["id"], "edited")
    wait_until(lambda: sent(w) == ["edited"])
    with pytest.raises(BotError, match="no longer"):
        w.bot.resolve_intercept(item["id"], "again")


def test_reviewed_reply_can_be_canceled(world):
    w = world
    w.settings.update({"intercept_replies": True})
    w.message("yo")
    w.bot.react("11")
    wait_until(lambda: w.bot.state()["intercepts"])
    w.bot.resolve_intercept(w.bot.state()["intercepts"][0]["id"], None)
    wait_until(lambda: logs(w))
    assert "canceled" in logs(w)[0] and sent(w) == [] and w.bot.state()["intercepts"] == []


def test_memory_reset_hides_older_messages(world):
    w = world
    w.message("old story")
    w.settings.update({"memory_reset_at": time.time()})
    time.sleep(0.02)
    w.message("new story")
    w.bot.react("11")
    wait_until(lambda: sent(w))
    assert "new story" in w.brain.contexts[0].transcript and "old story" not in w.brain.contexts[0].transcript
