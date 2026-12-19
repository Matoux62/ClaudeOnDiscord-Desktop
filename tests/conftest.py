import pytest
from keyring.errors import PasswordDeleteError

TOKEN = "M" * 26 + "." + "G" * 6 + "." + "Z" * 34 + "last"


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
