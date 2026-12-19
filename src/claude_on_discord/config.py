from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Claude on Discord"
FROZEN = bool(getattr(sys, "frozen", False))
APP_ID = "ClaudeOnDiscordDesktop" if FROZEN else "ClaudeOnDiscordDesktop-dev"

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


def _data_dir() -> Path:
    override = os.environ.get("CLAUDE_ON_DISCORD_DATA")
    if override:
        return Path(override)
    if FROZEN:
        return Path(os.environ.get("APPDATA") or Path.home()) / "ClaudeOnDiscord"
    return PACKAGE_DIR.parents[1] / "data"


DATA_DIR = _data_dir()
SETTINGS_FILE = DATA_DIR / "settings.json"
KEYS_FILE = DATA_DIR / "keys.json"
PROMPTS_FILE = DATA_DIR / "prompts.json"
USAGE_DB = DATA_DIR / "usage.db"
LOG_FILE = DATA_DIR / "app.log"
NAMES_FILE = DATA_DIR / "names.json"
