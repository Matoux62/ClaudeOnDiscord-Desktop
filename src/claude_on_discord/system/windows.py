from __future__ import annotations

import ctypes
from ctypes import wintypes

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
