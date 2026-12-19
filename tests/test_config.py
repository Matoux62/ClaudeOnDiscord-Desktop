from claude_on_discord import config


def test_each_data_folder_is_a_separate_profile(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_ON_DISCORD_DATA", raising=False)
    default_id, _ = config._profile()
    assert default_id == "ClaudeOnDiscordDesktop-dev"
    ids = set()
    for name in ("one", "two"):
        monkeypatch.setenv("CLAUDE_ON_DISCORD_DATA", str(tmp_path / name))
        app_id, folder = config._profile()
        assert folder == (tmp_path / name).resolve()
        ids.add(app_id)
    assert len(ids) == 2 and default_id not in ids
