from __future__ import annotations

import threading
from pathlib import Path

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from .. import config
from . import jsonfile

_DISCORD = "discord_token"


class CredentialError(ValueError):
    pass


class CredentialStore:
    def __init__(self, path: Path = config.KEYS_FILE, service: str = config.APP_ID, backend=keyring) -> None:
        self._path = path
        self._service = service
        self._keyring = backend
        self._lock = threading.RLock()
        self._discord_hint = str(jsonfile.read(path).get("discord_hint", ""))

    def _save(self) -> None:
        jsonfile.write(self._path, {"discord_hint": self._discord_hint})

    def _read(self, name: str) -> str:
        try:
            return self._keyring.get_password(self._service, name) or ""
        except KeyringError:
            return ""

    def _write(self, name: str, secret: str) -> None:
        try:
            self._keyring.set_password(self._service, name, secret)
        except KeyringError as exc:
            raise CredentialError(f"Windows refused to store the credential: {exc}") from exc

    def _delete(self, name: str) -> None:
        try:
            self._keyring.delete_password(self._service, name)
        except PasswordDeleteError:
            pass
        except KeyringError as exc:
            raise CredentialError(f"Windows refused to delete the credential: {exc}") from exc

    def discord_token(self) -> str:
        return self._read(_DISCORD)

    def set_discord_token(self, token: str) -> None:
        token = token.strip()
        if token.lower().startswith("bot "):
            token = token[4:].strip()
        if token.count(".") != 2 or any(c.isspace() for c in token) or len(token) < 50:
            raise CredentialError("This is not a Discord bot token (three parts separated by dots).")
        with self._lock:
            self._write(_DISCORD, token)
            self._discord_hint = "…" + token[-4:]
            self._save()

    def delete_discord_token(self) -> None:
        with self._lock:
            self._delete(_DISCORD)
            self._discord_hint = ""
            self._save()

    def public(self) -> dict:
        with self._lock:
            return {"discord": self._discord_hint}
