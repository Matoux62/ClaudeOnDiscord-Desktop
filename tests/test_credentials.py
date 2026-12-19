import json

import pytest
from conftest import KEY_A, KEY_B, TOKEN

from claude_on_discord.core.credentials import CredentialError, CredentialStore


@pytest.fixture
def path(tmp_path):
    return tmp_path / "keys.json"


def test_token_survives_restart_and_can_be_deleted(path, keyring):
    CredentialStore(path, backend=keyring).set_discord_token(f"  Bot {TOKEN}\n")
    again = CredentialStore(path, backend=keyring)
    assert again.discord_token() == TOKEN
    assert again.public()["discord"] == "…last"
    again.delete_discord_token()
    again.delete_discord_token()
    assert again.discord_token() == "" and keyring.data == {}
    assert CredentialStore(path, backend=keyring).public()["discord"] == ""


def test_secrets_never_reach_the_file_or_the_page(path, keyring):
    store = CredentialStore(path, backend=keyring)
    store.set_discord_token(TOKEN)
    store.add_key("Personal", KEY_A)
    visible = path.read_text(encoding="utf-8") + json.dumps(store.public())
    assert TOKEN not in visible and KEY_A not in visible


@pytest.mark.parametrize("bad", ["", "abc", "a.b.c", TOKEN.replace(".", ""), TOKEN[:30] + " " + TOKEN[30:]])
def test_bad_tokens_are_rejected(path, keyring, bad):
    with pytest.raises(CredentialError):
        CredentialStore(path, backend=keyring).set_discord_token(bad)
    assert keyring.data == {}


def test_keys_lifecycle(path, keyring):
    store = CredentialStore(path, backend=keyring)
    a = store.add_key(" Personal ", KEY_A + "\n")
    b = store.add_key("", KEY_B)
    assert store.active_key() == (a, KEY_A)
    store.activate_key(b)
    store.rename_key(b, "Friends")
    again = CredentialStore(path, backend=keyring)
    assert again.active_key() == (b, KEY_B)
    assert [k["label"] for k in again.public()["keys"]] == ["Personal", "Friends"]
    again.delete_key(b)
    assert again.active_key() == (a, KEY_A)
    again.delete_key(a)
    assert again.active_key() == ("", "") and keyring.data == {}


@pytest.mark.parametrize("bad", ["", "abc", "sk-ant-admin01-" + "a" * 40, "sk-ant-api03-a b" + "c" * 40])
def test_bad_keys_are_rejected(path, keyring, bad):
    with pytest.raises(CredentialError):
        CredentialStore(path, backend=keyring).add_key("x", bad)
    assert keyring.data == {}


def test_duplicate_and_unknown_keys_are_rejected(path, keyring):
    store = CredentialStore(path, backend=keyring)
    store.add_key("x", KEY_A)
    with pytest.raises(CredentialError, match="already"):
        store.add_key("y", KEY_A)
    with pytest.raises(CredentialError, match="no longer"):
        store.activate_key("nope")


def test_purge_only_removes_our_secrets(credentials, keyring):
    keyring.data["OtherApp", "token"] = "kept"
    credentials.set_discord_token(TOKEN)
    credentials.add_key("a", KEY_A)
    credentials.purge()
    assert keyring.data == {("OtherApp", "token"): "kept"}
    assert credentials.public()["keys"] == []


def test_import_from_the_old_version(credentials, keyring):
    assert credentials.public()["legacy"] is False
    keyring.data["ClaudeOnDiscord", "discord_token"] = TOKEN
    keyring.data["ClaudeOnDiscord", "anthropic_api_key"] = KEY_A
    assert credentials.public()["legacy"] is True
    credentials.import_legacy()
    credentials.import_legacy()
    assert credentials.discord_token() == TOKEN and credentials.active_key()[1] == KEY_A
    assert len(credentials.public()["keys"]) == 1 and credentials.public()["legacy"] is False
    assert keyring.data["ClaudeOnDiscord", "discord_token"] == TOKEN
