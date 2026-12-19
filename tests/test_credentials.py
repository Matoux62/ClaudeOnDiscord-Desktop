import json

import pytest
from conftest import TOKEN

from claude_on_discord.core.credentials import CredentialError, CredentialStore


@pytest.fixture
def path(tmp_path):
    return tmp_path / "keys.json"


def test_token_survives_restart_and_can_be_deleted(path, keyring):
    CredentialStore(path, backend=keyring).set_discord_token(f"  Bot {TOKEN}\n")
    again = CredentialStore(path, backend=keyring)
    assert again.discord_token() == TOKEN
    assert again.public() == {"discord": "…last"}
    again.delete_discord_token()
    again.delete_discord_token()
    assert again.discord_token() == "" and keyring.data == {}
    assert CredentialStore(path, backend=keyring).public() == {"discord": ""}


def test_token_never_reaches_the_file_or_the_page(path, keyring):
    store = CredentialStore(path, backend=keyring)
    store.set_discord_token(TOKEN)
    assert TOKEN not in path.read_text(encoding="utf-8") + json.dumps(store.public())


@pytest.mark.parametrize("bad", ["", "abc", "a.b.c", TOKEN.replace(".", ""), TOKEN[:30] + " " + TOKEN[30:]])
def test_bad_tokens_are_rejected(path, keyring, bad):
    with pytest.raises(CredentialError):
        CredentialStore(path, backend=keyring).set_discord_token(bad)
    assert keyring.data == {}
