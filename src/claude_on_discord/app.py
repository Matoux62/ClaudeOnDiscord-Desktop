from __future__ import annotations

import mimetypes

import webview

from . import config
from .core.settings import Settings
from .ui.api import Api


def main() -> None:
    # The Windows registry may map .js to text/plain, which makes browsers reject modules.
    mimetypes.add_type("text/javascript", ".js")
    settings = Settings()
    webview.create_window(
        config.APP_NAME, str(config.WEB_DIR / "index.html"), js_api=Api(settings),
        width=1240, height=800, min_size=(940, 620), background_color=config.THEMES[settings.get("theme")])
    webview.start(icon=str(config.ICON_FILE), private_mode=True)
