from __future__ import annotations

import os
import sys
import zlib
from pathlib import Path

APP_NAME = "Claude on Discord"
LEGACY_KEYRING_SERVICE = "ClaudeOnDiscord"
FROZEN = bool(getattr(sys, "frozen", False))

PACKAGE_DIR = Path(__file__).resolve().parent
WEB_DIR = PACKAGE_DIR / "ui" / "web"
ICON_FILE = WEB_DIR / "app.ico"

CLAUDE_MODELS = [
    {"id": "claude-haiku-5-5", "label": "Haiku 5.5", "hint": "The fastest and by far the cheapest."},
    {"id": "claude-sonnet-5-5", "label": "Sonnet 5.5", "hint": "Finer replies, medium cost."},
    {"id": "claude-opus-5-5", "label": "Opus 5.5", "hint": "The smartest and the most expensive."},
]
THEMES = {
    "midnight": "#14161f",
    "slate": "#2b2d31",
    "oled": "#000000",
    "forest": "#101a16",
    "ember": "#1d1614",
    "paper": "#f5f2ec",
    "frost": "#eef2f8",
    "mint": "#edf5f2",
}


def _profile() -> tuple[str, Path]:
    app_id = "ClaudeOnDiscordDesktop" if FROZEN else "ClaudeOnDiscordDesktop-dev"
    override = os.environ.get("CLAUDE_ON_DISCORD_DATA")
    if override:
        folder = Path(override).resolve()
        return f"{app_id}-{zlib.crc32(str(folder).lower().encode()):08x}", folder
    if FROZEN:
        return app_id, Path(os.environ.get("APPDATA") or Path.home()) / "ClaudeOnDiscord"
    return app_id, PACKAGE_DIR.parents[1] / "data"


# A separate data folder is a separate profile, with its own credentials and its own running instance.
APP_ID, DATA_DIR = _profile()
INSTALLED = FROZEN and "CLAUDE_ON_DISCORD_DATA" not in os.environ
SETTINGS_FILE = DATA_DIR / "settings.json"
KEYS_FILE = DATA_DIR / "keys.json"
PROMPTS_FILE = DATA_DIR / "prompts.json"
USAGE_DB = DATA_DIR / "usage.db"
LOG_FILE = DATA_DIR / "app.log"
NAMES_FILE = DATA_DIR / "names.json"
