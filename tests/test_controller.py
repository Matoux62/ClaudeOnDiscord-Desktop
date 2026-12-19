import asyncio
import time
from types import SimpleNamespace as NS

import aiohttp
import discord
import pytest
from conftest import TOKEN

from claude_on_discord.bot import controller as module
from claude_on_discord.bot.controller import BotController, BotError
from claude_on_discord.core.credentials import CredentialStore
from claude_on_discord.core.events import EventHub
from claude_on_discord.core.settings import Settings


def wait_until(condition, timeout=5.0):
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.005)


def states(bot):
    return [e["data"]["state"] for e in bot.hub.poll(0)["events"] if e["kind"] == "status"]


@pytest.fixture
def bot(tmp_path, keyring):
    controller = BotController(Settings(tmp_path / "settings.json"),
                               CredentialStore(tmp_path / "keys.json", backend=keyring), EventHub())
    controller.tokens = []
    controller.failures = []

    async def run_client(token, content):
        controller.tokens.append(token)
        controller.content = content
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
    assert states(bot) == ["connecting", "off"]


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
    assert states(bot) == ["connecting", "retrying"] * 3 + ["connecting"]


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


def test_guilds_list_visible_channels_in_order(bot):
    def channel(cid, name, position, category=None, visible=True):
        perms = NS(view_channel=visible, send_messages=True, read_message_history=True)
        return NS(id=cid, name=name, position=position, category=category, topic=None, permissions_for=lambda _: perms)

    talk = NS(name="Talk", position=0)
    big_id = 1580336439466524738
    guild = NS(id=big_id, name="Friends", me=None, text_channels=[
        channel(3, "games", 2, talk), channel(2, "general", 1, talk), channel(1, "rules", 5),
        channel(4, "staff", 0, talk, False)])
    bot.client = NS(is_ready=lambda: True, guilds=[guild])
    (result,) = bot.state()["guilds"]
    assert result["id"] == str(big_id)
    assert [c["name"] for c in result["channels"]] == ["rules", "general", "games"]
    bot.client = None
    assert bot.state()["guilds"] == []


def test_missing_content_intent_is_dropped(bot):
    bot.credentials.set_discord_token(TOKEN)
    bot.failures = [discord.PrivilegedIntentsRequired(0)]
    bot.connect()
    wait_until(lambda: len(bot.tokens) == 2)
    assert bot.running and bot.content is False


def test_open_channel_requires_a_connection(bot):
    with pytest.raises(BotError, match="offline"):
        bot.open_channel("11")


@pytest.mark.parametrize(("text", "message"), [("  ", "empty"), ("a" * 2001, "2000")])
def test_send_checks_the_text(bot, text, message):
    with pytest.raises(BotError, match=message):
        bot.send("11", text)


def test_invite_url(bot):
    with pytest.raises(BotError, match="Connect"):
        bot.invite_url()
    bot._status["bot"] = {"id": "42"}
    assert "client_id=42" in bot.invite_url() and "scope=bot" in bot.invite_url()
