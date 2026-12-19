import pytest
from keyring.errors import PasswordDeleteError

from claude_on_discord.core.credentials import CredentialStore
from claude_on_discord.core.events import EventHub
from claude_on_discord.core.names import NameStore
from claude_on_discord.core.prompts import PromptStore
from claude_on_discord.core.settings import Settings
from claude_on_discord.core.usage import UsageStore

TOKEN = "M" * 26 + "." + "G" * 6 + "." + "Z" * 34 + "last"
KEY_A = "sk-ant-api03-" + "a" * 40 + "AAAA"
KEY_B = "sk-ant-api03-" + "b" * 40 + "BBBB"


class FakeKeyring:
    def __init__(self):
        self.data = {}

    def get_password(self, service, name):
        return self.data.get((service, name))

    def set_password(self, service, name, secret):
        self.data[service, name] = secret

    def delete_password(self, service, name):
        if (service, name) not in self.data:
            raise PasswordDeleteError
        del self.data[service, name]


@pytest.fixture
def keyring():
    return FakeKeyring()


@pytest.fixture
def credentials(tmp_path, keyring):
    return CredentialStore(tmp_path / "keys.json", backend=keyring)


@pytest.fixture
def settings(tmp_path):
    return Settings(tmp_path / "settings.json")


@pytest.fixture
def hub():
    return EventHub()


@pytest.fixture
def names(tmp_path):
    return NameStore(tmp_path / "names.json")


@pytest.fixture
def prompts(tmp_path):
    return PromptStore(tmp_path / "prompts.json")


@pytest.fixture
def usage():
    store = UsageStore(":memory:")
    yield store
    store.close()
