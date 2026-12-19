import threading
import uuid

from claude_on_discord import config
from claude_on_discord.system.windows import SingleInstance, colorref


def test_colorref_swaps_red_and_blue():
    assert colorref("#123456") == 0x563412


def test_only_the_first_instance_runs(monkeypatch):
    monkeypatch.setattr(config, "APP_ID", f"claude-on-discord-test-{uuid.uuid4()}")
    first, shown = SingleInstance(), threading.Event()
    first.on_signal("show", shown.set)
    second = SingleInstance()
    assert first.first and not second.first
    second.signal("show")
    assert shown.wait(5)
