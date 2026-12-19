import asyncio
import time

import aiohttp
import discord
import pytest
from conftest import TOKEN

from claude_on_discord.bot.controller import BotController, BotError
from claude_on_discord.core.credentials import CredentialStore
from claude_on_discord.core.events import EventHub


def wait_until(condition, timeout=5.0):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.005)


@pytest.fixture
def bot(tmp_path, keyring):
    controller = BotController(CredentialStore(tmp_path / "keys.json", backend=keyring), EventHub())
    controller.tokens = []
    controller.failure = None

    async def run_client(token):
        controller.tokens.append(token)
        if controller.failure:
            raise controller.failure
        await asyncio.Event().wait()
    controller._run_client = run_client
    yield controller
    controller.shutdown()
    controller.loop.call_soon_threadsafe(controller.loop.stop)


def test_connect_requires_a_token(bot):
    with pytest.raises(BotError, match="token"):
        bot.connect()
    assert bot.state()["status"]["state"] == "off"


def test_connect_twice_then_disconnect(bot):
    bot.credentials.set_discord_token(TOKEN)
    bot.connect()
    bot.connect()
    wait_until(lambda: bot.tokens)
    assert bot.tokens == [TOKEN] and bot.running
    bot.disconnect()
    assert not bot.running
    assert [e["data"]["state"] for e in bot.hub.poll(0)["events"]] == ["connecting", "off"]


def test_restart_only_when_running(bot):
    bot.credentials.set_discord_token(TOKEN)
    bot.restart()
    assert not bot.running
    bot.connect()
    bot.restart()
    wait_until(lambda: bot.tokens)
    assert bot.running


@pytest.mark.parametrize(("failure", "message"), [
    (discord.LoginFailure("no"), "rejected the token"),
    (aiohttp.ClientConnectionError("no"), "unreachable"),
    (ValueError("boom"), "boom"),
])
def test_failures_are_explained(bot, failure, message):
    bot.credentials.set_discord_token(TOKEN)
    bot.failure = failure
    bot.connect()
    wait_until(lambda: not bot.running)
    status = bot.state()["status"]
    assert status["state"] == "error" and message in status["text"]
