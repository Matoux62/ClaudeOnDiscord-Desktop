from __future__ import annotations

import mimetypes

import webview

from . import config
from .core.credentials import CredentialStore
from .core.settings import Settings
from .system import windows
from .ui.api import Api


def main() -> None:
    # The Windows registry may map .js to text/plain, which makes browsers reject modules.
    mimetypes.add_type("text/javascript", ".js")
    settings = Settings()

    def paint_title_bar(background: str, text: str, dark: bool) -> None:
        windows.paint_title_bar(window.native.Handle.ToInt64(), background, text, dark)

    window = webview.create_window(
        config.APP_NAME, str(config.WEB_DIR / "index.html"), js_api=Api(settings, CredentialStore(), paint_title_bar),
        width=1240, height=800, min_size=(940, 620), background_color=config.THEMES[settings.get("theme")])
    webview.start(icon=str(config.ICON_FILE), private_mode=True)
