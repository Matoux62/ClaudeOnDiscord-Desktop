import asyncio
import time

import aiohttp
import discord
import pytest
from conftest import TOKEN

from claude_on_discord.bot import controller as module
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
    controller.failures = []

    async def run_client(token):
        controller.tokens.append(token)
        if controller.failures:
            raise controller.failures.pop(0)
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


def test_rejected_token_is_not_retried(bot):
    bot.credentials.set_discord_token(TOKEN)
    bot.failures = [discord.LoginFailure("no")]
    bot.connect()
    wait_until(lambda: not bot.running)
    status = bot.state()["status"]
    assert status["state"] == "error" and "rejected the token" in status["text"]
    assert len(bot.tokens) == 1


def test_other_failures_are_retried(bot, monkeypatch):
    monkeypatch.setattr(module, "_RETRY_MIN", 0.01)
    bot.credentials.set_discord_token(TOKEN)
    bot.failures = [aiohttp.ClientConnectionError("no"), OSError("no"), ValueError("boom")]
    bot.connect()
    wait_until(lambda: len(bot.tokens) == 4)
    assert bot.running
    assert [e["data"]["state"] for e in bot.hub.poll(0)["events"]] == ["connecting", "retrying"] * 3 + ["connecting"]


def test_retry_delay_grows_up_to_a_limit(bot, monkeypatch):
    monkeypatch.setattr(module, "_RETRY_MIN", 0.01)
    monkeypatch.setattr(module, "_RETRY_MAX", 0.03)
    bot.credentials.set_discord_token(TOKEN)
    bot.failures = [OSError("no")] * 4
    bot.connect()
    wait_until(lambda: len(bot.tokens) == 5)
    assert bot._retry_in == 0.03


def test_disconnect_stops_retrying(bot):
    bot.credentials.set_discord_token(TOKEN)
    bot.failures = [OSError("no")]
    bot.connect()
    wait_until(lambda: bot.state()["status"]["state"] == "retrying")
    assert bot.state()["status"]["text"] == "Offline, retrying in 5 s"
    bot.disconnect()
    assert not bot.running and bot.state()["status"]["state"] == "off"
