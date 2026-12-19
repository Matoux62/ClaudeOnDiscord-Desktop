from __future__ import annotations

from pathlib import Path

APP_NAME = "Claude on Discord"

PACKAGE_DIR = Path(__file__).resolve().parent
WEB_DIR = PACKAGE_DIR / "ui" / "web"
ICON_FILE = WEB_DIR / "app.ico"
