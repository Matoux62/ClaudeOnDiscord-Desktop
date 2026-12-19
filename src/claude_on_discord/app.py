from __future__ import annotations

import mimetypes

import webview

from . import config
from .core.settings import Settings
from .ui.api import Api


def main() -> None:
    # The Windows registry may map .js to text/plain, which makes browsers reject modules.
    mimetypes.add_type("text/javascript", ".js")
    webview.create_window(
        config.APP_NAME, str(config.WEB_DIR / "index.html"), js_api=Api(Settings()),
        width=1240, height=800, min_size=(940, 620), background_color="#14161f")
    webview.start(icon=str(config.ICON_FILE), private_mode=True)
