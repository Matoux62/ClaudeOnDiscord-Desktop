from __future__ import annotations

import ctypes
import winreg
from ctypes import wintypes

from .. import config

_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36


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
