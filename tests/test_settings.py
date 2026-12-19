import pytest

from claude_on_discord.core.settings import DEFAULTS, Settings


@pytest.fixture
def path(tmp_path):
    return tmp_path / "settings.json"


def test_settings_survive_restart(path):
    Settings(path).update({"bot_name": "  Claude   Bot "})
    assert Settings(path).get("bot_name") == "Claude Bot"


@pytest.mark.parametrize("bad", [
    {"bot_name": "  "},
    {"bot_name": "x" * 33},
    {"theme": "pink"},
    {"theme": []},
    {"accent": "red"},
    {"reply_on_name": 1},
    {"claude_model": "gpt"},
    {"effort": "max"},
    {"accent": "#12345g"},
    {"unknown": 1},
    {"monthly_budget": -1},
    {"monthly_budget": float("nan")},
])
def test_invalid_changes_are_rejected(path, bad):
    settings = Settings(path)
    with pytest.raises(ValueError):
        settings.update({"bot_name": "Other", **bad})
    assert settings.all() == DEFAULTS
    assert not path.exists()


@pytest.mark.parametrize("content", ["{", "[]", '{"bot_name": "", "old": 1}'])
def test_damaged_file_falls_back_to_defaults(path, content):
    path.write_text(content, encoding="utf-8")
    assert Settings(path).all() == DEFAULTS


def test_history_limit_is_clamped(path):
    assert Settings(path).update({"history_limit": 500})["history_limit"] == 100
    assert Settings(path).update({"history_limit": 0})["history_limit"] == 1
