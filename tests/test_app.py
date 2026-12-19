import logging
import sys
import uuid

import pytest

from claude_on_discord import app, application, config


@pytest.fixture
def log_file(tmp_path, monkeypatch):
    path = tmp_path / "data" / "app.log"
    monkeypatch.setattr(config, "LOG_FILE", path)
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield path
    for handler in root.handlers[:]:
        if handler not in handlers:
            root.removeHandler(handler)
            handler.close()
    root.setLevel(level)


def test_log_file(log_file):
    app.setup_logging()
    logging.getLogger("claude_on_discord").info("hello")
    logging.getLogger("discord").info("noise")
    text = log_file.read_text(encoding="utf-8")
    assert "hello" in text and "noise" not in text


@pytest.fixture
def boxes(log_file, monkeypatch):
    monkeypatch.setattr(config, "APP_ID", f"claude-on-discord-test-{uuid.uuid4()}")
    shown = []
    monkeypatch.setattr(app.windows, "message_box", shown.append)
    monkeypatch.setattr(sys, "argv", ["app"])
    return shown


def test_missing_webview2_is_explained(boxes, monkeypatch):
    monkeypatch.setattr(app.windows, "webview2_installed", lambda: False)
    monkeypatch.setattr(application, "Application", lambda _: pytest.fail("the app must not start"))
    app.main()
    assert "WebView2" in boxes[0]


def test_crash_is_logged_and_shown(boxes, log_file, monkeypatch):
    def crash(_):
        raise RuntimeError("boom")
    monkeypatch.setattr(app.windows, "webview2_installed", lambda: True)
    monkeypatch.setattr(application, "Application", crash)
    with pytest.raises(RuntimeError):
        app.main()
    assert "app.log" in boxes[0] and "boom" in log_file.read_text(encoding="utf-8")
