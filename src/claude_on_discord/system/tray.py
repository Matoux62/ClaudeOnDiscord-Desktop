from __future__ import annotations

from collections.abc import Callable

import pystray
from PIL import Image

from .. import config


class Tray:
    def __init__(self, on_open: Callable[[], None], on_toggle: Callable[[], None], on_quit: Callable[[], None],
                 is_running: Callable[[], bool]) -> None:
        self._icon = pystray.Icon(
            config.APP_ID, Image.open(config.ICON_FILE), config.APP_NAME,
            menu=pystray.Menu(
                pystray.MenuItem("Open", lambda: on_open(), default=True),
                pystray.MenuItem(lambda _: "Disconnect the bot" if is_running() else "Connect the bot",
                                 lambda: on_toggle()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", lambda: on_quit())))

    def start(self) -> None:
        self._icon.run_detached()

    def stop(self) -> None:
        self._icon.stop()

    def set_status(self, text: str) -> None:
        self._icon.title = f"{config.APP_NAME}: {text}"[:127]
        self._icon.update_menu()

    def notify(self, text: str) -> None:
        self._icon.notify(text[:250], config.APP_NAME)
