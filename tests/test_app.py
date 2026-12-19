import logging

import pytest

from claude_on_discord import app, config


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
