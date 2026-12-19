from __future__ import annotations

import argparse
import logging
import os
from logging.handlers import RotatingFileHandler

from . import config
from .system import windows

log = logging.getLogger(__name__)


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
    parser = argparse.ArgumentParser(prog=config.APP_NAME)
    parser.add_argument(windows.BACKGROUND_FLAG, action="store_true", help="start with the window hidden")
    parser.add_argument("--quit", action="store_true", help="close the running app")
    parser.add_argument("--purge", action="store_true", help="delete the saved credentials and exit")
    args = parser.parse_args()

    if args.purge:
        from .core.credentials import CredentialStore
        CredentialStore().purge()
        return

    instance = windows.SingleInstance()
    if args.quit:
        if not instance.first:
            instance.quit_first()
        return
    if not instance.first:
        instance.signal("show")
        return
    setup_logging()
    if not windows.webview2_installed():
        windows.message_box("The Microsoft WebView2 component is missing. Install the Evergreen Bootstrapper from "
                            "https://developer.microsoft.com/microsoft-edge/webview2/ and start the app again.")
        return
    try:
        from .application import Application
        application = Application(args.background)
        instance.on_signal("show", application.show)
        instance.on_signal("quit", application.quit)
        application.run()
    except Exception:
        log.exception("Unexpected stop")
        windows.message_box(f"The app stopped because of an error. Details are in {config.LOG_FILE}")
        raise

    # Everything is saved and closed. A normal exit would wait about 7 seconds for .NET to unload,
    # and starting the app again meanwhile would do nothing.
    logging.shutdown()
    os._exit(0)
