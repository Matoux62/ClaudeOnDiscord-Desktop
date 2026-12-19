from __future__ import annotations

import threading
from pathlib import Path

from .. import config
from . import jsonfile


class NameStore:
    def __init__(self, path: Path = config.NAMES_FILE) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._names = {str(k): str(v) for k, v in jsonfile.read(path).items() if str(v).strip()}

    def get(self, user_id: int | str, default: str) -> str:
        with self._lock:
            return self._names.get(str(user_id)) or default

    def set(self, user_id: int | str, name: str) -> None:
        name = " ".join(name.split())[:40]
        with self._lock:
            if name:
                self._names[str(user_id)] = name
            else:
                self._names.pop(str(user_id), None)
            jsonfile.write(self._path, self._names)

    def merge(self, names: dict) -> int:
        with self._lock:
            new = {str(k): str(v)[:40] for k, v in names.items()
                   if str(k).isdigit() and str(v).strip() and str(k) not in self._names}
            if new:
                self._names.update(new)
                jsonfile.write(self._path, self._names)
            return len(new)
