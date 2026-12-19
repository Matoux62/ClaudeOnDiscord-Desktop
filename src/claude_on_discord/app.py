from __future__ import annotations

import webview

from . import config


def main() -> None:
    webview.create_window(
        config.APP_NAME, str(config.WEB_DIR / "index.html"),
        width=1240, height=800, min_size=(940, 620), background_color="#14161f")
    webview.start(icon=str(config.ICON_FILE), private_mode=True)
