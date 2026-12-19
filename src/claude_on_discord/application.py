from __future__ import annotations

import mimetypes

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
from .system.tray import Tray
from .ui.api import Api


class Application:
    def __init__(self, background: bool = False) -> None:
        self.settings = Settings()
        self.credentials = CredentialStore()
        self.usage = UsageStore()
        names = NameStore()
        prompts = PromptStore()
        hub = EventHub()
        brain = ClaudeBrain(self.settings, self.credentials, prompts, self.usage, hub)
        self.bot = BotController(self.settings, self.credentials, names, brain, hub)
        api = Api(self.settings, self.credentials, names, prompts, self.usage, hub, self.bot, self._paint_title_bar,
                  self._pick_folder)
        self._quitting = False
        self._visible = not background
        self.window = webview.create_window(
            config.APP_NAME, str(config.WEB_DIR / "index.html"), js_api=api,
            width=1240, height=800, min_size=(940, 620), hidden=background, text_select=True,
            background_color=config.THEMES[self.settings.get("theme")])
        self.window.events.closing += self._on_closing
        self.window.events.before_show += self._allow_windows_shutdown
        self.tray = Tray(self.show, self._toggle_bot, self.quit, lambda: self.bot.running)
        hub.listen(self._on_event)

    def run(self) -> None:
        windows.set_autostart(self.settings.get("autostart"))
        self.tray.start()
        if self.settings.get("autoconnect") and self.credentials.discord_token():
            self.bot.connect()
        # The Windows registry may map .js to text/plain, which makes browsers reject modules.
        mimetypes.add_type("text/javascript", ".js")
        webview.start(icon=str(config.ICON_FILE), private_mode=True)
        self.tray.stop()
        self.bot.shutdown()
        self.usage.close()

    def show(self) -> None:
        self._visible = True
        self.window.show()
        if str(self.window.native.WindowState) == "Minimized":
            self.window.restore()

    def quit(self) -> None:
        self._quitting = True
        self.window.destroy()

    def _on_closing(self) -> bool:
        if self._quitting or not self.settings.get("close_to_tray"):
            return True
        self._visible = False
        self.window.hide()
        return False

    def _allow_windows_shutdown(self) -> None:
        # This runs after the pywebview handler and undoes its refusal to close.
        def on_form_closing(_, args) -> None:
            if str(args.CloseReason) == "WindowsShutDown":
                self._quitting = True
                args.Cancel = False
        self.window.native.FormClosing += on_form_closing

    def _paint_title_bar(self, background: str, text: str, dark: bool) -> None:
        windows.paint_title_bar(self.window.native.Handle.ToInt64(), background, text, dark)

    def _pick_folder(self) -> str | None:
        result = self.window.create_file_dialog(webview.FileDialog.FOLDER)
        return result[0] if result else None

    def _toggle_bot(self) -> None:
        try:
            if self.bot.running:
                self.bot.disconnect()
            else:
                self.bot.connect()
        except RuntimeError as exc:
            self.tray.notify(str(exc))

    def _on_event(self, kind: str, data: dict) -> None:
        if kind == "status":
            self.tray.set_status(data["text"])
            if data["state"] == "error" and not self._visible:
                self.tray.notify(data["text"])
        elif kind == "intercept" and not self._visible:
            self.tray.notify(f"Reply to review in #{data['channel_name']}: {data['text']}")
