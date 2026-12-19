from __future__ import annotations

import logging
import mimetypes
from logging.handlers import RotatingFileHandler

import webview

from . import config
from .bot.brain import ClaudeBrain
from .bot.controller import BotController
from .core.credentials import CredentialStore
from .core.events import EventHub
from .core.names import NameStore
from .core.prompts import PromptStore
from .core.settings import Settings
from .core.usage import UsageStore
from .system import windows
from .ui.api import Api


def setup_logging() -> None:
    config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(config.LOG_FILE, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    for noisy in ("discord", "httpx", "httpx2", "httpcore", "httpcore2", "anthropic"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def main() -> None:
    setup_logging()
    # The Windows registry may map .js to text/plain, which makes browsers reject modules.
    mimetypes.add_type("text/javascript", ".js")
    settings = Settings()
    credentials = CredentialStore()
    names = NameStore()
    prompts = PromptStore()
    usage = UsageStore()
    hub = EventHub()
    brain = ClaudeBrain(settings, credentials, prompts, usage, hub)
    bot = BotController(settings, credentials, names, brain, hub)

    def paint_title_bar(background: str, text: str, dark: bool) -> None:
        windows.paint_title_bar(window.native.Handle.ToInt64(), background, text, dark)

    api = Api(settings, credentials, names, prompts, usage, hub, bot, paint_title_bar)
    window = webview.create_window(
        config.APP_NAME, str(config.WEB_DIR / "index.html"), js_api=api,
        width=1240, height=800, min_size=(940, 620), background_color=config.THEMES[settings.get("theme")],
        text_select=True)
    webview.start(icon=str(config.ICON_FILE), private_mode=True)
    bot.shutdown()
    usage.close()
