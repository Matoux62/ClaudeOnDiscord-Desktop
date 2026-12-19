import threading
import uuid
import winreg

import pytest

from claude_on_discord import config
from claude_on_discord.system import windows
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


@pytest.fixture
def registry(monkeypatch):
    key = rf"Software\ClaudeOnDiscordTests\{uuid.uuid4()}"
    monkeypatch.setattr(windows, "_RUN", key)
    monkeypatch.setattr(windows, "_APPROVED", key)
    yield key
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\ClaudeOnDiscordTests")


def test_autostart_is_only_registered_by_the_installed_app(registry, monkeypatch):
    def command():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, registry) as key:
            try:
                return winreg.QueryValueEx(key, config.APP_ID)[0]
            except FileNotFoundError:
                return None
    windows.set_autostart(True)
    assert command() is None
    monkeypatch.setattr(config, "INSTALLED", True)
    windows.set_autostart(True)
    assert command().endswith('" --background')
    windows.set_autostart(False)
    windows.set_autostart(False)
    assert command() is None


@pytest.mark.parametrize(("first_byte", "blocked"), [(2, False), (3, True)])
def test_autostart_blocked_by_task_manager(registry, first_byte, blocked):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, registry) as key:
        winreg.SetValueEx(key, config.APP_ID, 0, winreg.REG_BINARY, bytes([first_byte] + [0] * 11))
    assert windows.autostart_blocked() is blocked
