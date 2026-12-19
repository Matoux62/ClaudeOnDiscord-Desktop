from __future__ import annotations

import threading
import time
import uuid
from pathlib import Path

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from .. import config
from . import jsonfile

_DISCORD = "discord_token"


class CredentialError(ValueError):
    pass


def _hint(secret: str) -> str:
    return "…" + secret[-4:]


def _label(label: str) -> str:
    return " ".join(label.split())[:40] or "Unnamed key"


class CredentialStore:
    def __init__(self, path: Path = config.KEYS_FILE, service: str = config.APP_ID, backend=keyring) -> None:
        self._path = path
        self._service = service
        self._keyring = backend
        self._lock = threading.RLock()
        data = jsonfile.read(path)
        self._discord_hint = str(data.get("discord_hint", ""))
        self._keys: list[dict] = [k for k in data.get("keys", []) if isinstance(k, dict) and k.get("id")]
        self._active = str(data.get("active", ""))

    def _save(self) -> None:
        jsonfile.write(self._path, {"discord_hint": self._discord_hint, "keys": self._keys, "active": self._active})

    def _read(self, name: str, service: str = "") -> str:
        try:
            return self._keyring.get_password(service or self._service, name) or ""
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
            self._discord_hint = _hint(token)
            self._save()

    def delete_discord_token(self) -> None:
        with self._lock:
            self._delete(_DISCORD)
            self._discord_hint = ""
            self._save()

    def _find(self, key_id: str) -> dict:
        for key in self._keys:
            if key["id"] == key_id:
                return key
        raise CredentialError("This key no longer exists.")

    def _has_key(self, secret: str) -> bool:
        return any(self.key_secret(k["id"]) == secret for k in self._keys)

    def add_key(self, label: str, secret: str) -> str:
        secret = secret.strip()
        if not secret.startswith("sk-ant-") or len(secret) < 30 or any(c.isspace() for c in secret):
            raise CredentialError("A Claude API key starts with sk-ant-.")
        if secret.startswith("sk-ant-admin"):
            raise CredentialError("This is an admin key. Create a standard API key instead.")
        with self._lock:
            if self._has_key(secret):
                raise CredentialError("This key is already saved.")
            key_id = uuid.uuid4().hex[:12]
            self._write(f"claude:{key_id}", secret)
            self._keys.append({"id": key_id, "label": _label(label), "hint": _hint(secret), "added": time.time()})
            self._active = self._active or key_id
            self._save()
            return key_id

    def rename_key(self, key_id: str, label: str) -> None:
        with self._lock:
            self._find(key_id)["label"] = _label(label)
            self._save()

    def delete_key(self, key_id: str) -> None:
        with self._lock:
            key = self._find(key_id)
            self._delete(f"claude:{key_id}")
            self._keys.remove(key)
            if self._active == key_id:
                self._active = self._keys[0]["id"] if self._keys else ""
            self._save()

    def activate_key(self, key_id: str) -> None:
        with self._lock:
            self._find(key_id)
            self._active = key_id
            self._save()

    def key_secret(self, key_id: str) -> str:
        return self._read(f"claude:{key_id}")

    def active_key(self) -> tuple[str, str]:
        with self._lock:
            return (self._active, self.key_secret(self._active)) if self._active else ("", "")

    def _legacy(self) -> tuple[str, str]:
        token = self._read("discord_token", config.LEGACY_KEYRING_SERVICE)
        key = self._read("anthropic_api_key", config.LEGACY_KEYRING_SERVICE).strip()
        return "" if self._discord_hint else token, "" if self._has_key(key) else key

    def import_legacy(self) -> None:
        with self._lock:
            token, key = self._legacy()
            if token:
                self.set_discord_token(token)
            if key:
                self.add_key("From the old version", key)

    def purge(self) -> None:
        with self._lock:
            for key in self._keys:
                self._delete(f"claude:{key['id']}")
            self._delete(_DISCORD)
            self._keys, self._active, self._discord_hint = [], "", ""
            self._save()

    def public(self) -> dict:
        with self._lock:
            return {"discord": self._discord_hint, "keys": [dict(k) for k in self._keys], "active": self._active,
                    "legacy": any(self._legacy())}
