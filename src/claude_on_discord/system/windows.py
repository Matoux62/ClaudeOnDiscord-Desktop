from __future__ import annotations

import ctypes
import sys
import threading
import time
import winreg
from collections.abc import Callable
from ctypes import wintypes

from .. import config

_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
BACKGROUND_FLAG = "--background"

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.SetEvent.argtypes = [wintypes.HANDLE]
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.OpenMutexW.restype = wintypes.HANDLE
_kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_ERROR_ALREADY_EXISTS = 183
_SYNCHRONIZE = 0x00100000
_INFINITE = 0xFFFFFFFF


class SingleInstance:
    """Two bots with the same token would both reply, so only one app runs per profile."""

    def __init__(self) -> None:
        self._mutex = _kernel32.CreateMutexW(None, False, config.APP_ID)
        self.first = ctypes.get_last_error() != _ERROR_ALREADY_EXISTS
        self._events = {name: _kernel32.CreateEventW(None, False, False, f"{config.APP_ID}.{name}")
                        for name in ("show", "quit")}

    def signal(self, name: str) -> None:
        _kernel32.SetEvent(self._events[name])

    def on_signal(self, name: str, callback: Callable[[], None]) -> None:
        def wait() -> None:
            while _kernel32.WaitForSingleObject(self._events[name], _INFINITE) == 0:
                callback()
        threading.Thread(target=wait, name=f"signal-{name}", daemon=True).start()

    def quit_first(self, timeout: float = 15.0) -> None:
        self.signal("quit")
        # The mutex exists as long as any process holds it, this one included.
        _kernel32.CloseHandle(self._mutex)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            handle = _kernel32.OpenMutexW(_SYNCHRONIZE, False, config.APP_ID)
            if not handle:
                return
            _kernel32.CloseHandle(handle)
            time.sleep(0.1)


def colorref(rgb: str) -> int:
    r, g, b = (int(rgb[i:i + 2], 16) for i in (1, 3, 5))
    return r | g << 8 | b << 16


def paint_title_bar(hwnd: int, background: str, text: str, dark: bool) -> None:
    attributes = {
        _DWMWA_USE_IMMERSIVE_DARK_MODE: int(dark),
        _DWMWA_CAPTION_COLOR: colorref(background),
        _DWMWA_TEXT_COLOR: colorref(text),
    }
    for attribute, value in attributes.items():
        data = wintypes.DWORD(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd), attribute, ctypes.byref(data), ctypes.sizeof(data))


def webview2_installed() -> bool:
    client = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, path in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\{client}"),
                       (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\{client}"),
                       (winreg.HKEY_CURRENT_USER, rf"Software\{client}")):
        try:
            with winreg.OpenKey(root, path) as key:
                if winreg.QueryValueEx(key, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            continue
    return False


def message_box(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, config.APP_NAME, 0x30)


def set_autostart(enabled: bool) -> None:
    if not config.INSTALLED:
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
        if enabled:
            winreg.SetValueEx(key, config.APP_ID, 0, winreg.REG_SZ, f'"{sys.executable}" {BACKGROUND_FLAG}')
        else:
            try:
                winreg.DeleteValue(key, config.APP_ID)
            except FileNotFoundError:
                pass


def autostart_blocked() -> bool:
    """Task Manager can disable the app: only the user can turn it back on there (an odd first byte means disabled)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APPROVED) as key:
            value, _ = winreg.QueryValueEx(key, config.APP_ID)
    except OSError:
        return False
    return bool(value) and value[0] % 2 == 1
