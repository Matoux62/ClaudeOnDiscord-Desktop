from __future__ import annotations

import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import config
from .pricing import Tokens

_SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id          INTEGER PRIMARY KEY,
    ts          REAL    NOT NULL,
    key_id      TEXT    NOT NULL,
    channel     TEXT    NOT NULL,
    model       TEXT    NOT NULL,
    input       INTEGER NOT NULL,
    output      INTEGER NOT NULL,
    cache_read  INTEGER NOT NULL,
    cache_write INTEGER NOT NULL,
    cost        REAL,
    seconds     REAL    NOT NULL,
    ok          INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS calls_ts ON calls (ts);
"""

_TOTALS = """COUNT(*) AS calls, COALESCE(SUM(cost), 0) AS cost,
    COALESCE(SUM(input + cache_read + cache_write), 0) AS input, COALESCE(SUM(output), 0) AS output,
    COALESCE(SUM(1 - ok), 0) AS errors, COALESCE(SUM(ok AND cost IS NULL), 0) AS unpriced,
    COALESCE(AVG(CASE WHEN ok THEN seconds END), 0) AS seconds"""


_EMPTY = {"calls": 0, "cost": 0, "input": 0, "output": 0, "errors": 0, "unpriced": 0, "seconds": 0}


def _midnight(day: date) -> float:
    return datetime.combine(day, datetime.min.time()).timestamp()


class UsageStore:
    def __init__(self, path: Path | str = config.USAGE_DB) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock, self._db:
            self._db.executescript(_SCHEMA)

    def record(self, *, key_id: str, channel: str, model: str, tokens: Tokens, cost: float | None,
               seconds: float, ok: bool, ts: float | None = None) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO calls (ts, key_id, channel, model, input, output, cache_read, cache_write,"
                " cost, seconds, ok) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (ts or time.time(), key_id, channel, model, tokens.input, tokens.output,
                 tokens.cache_read, tokens.cache_write, cost, seconds, int(ok)))

    def _query(self, sql: str, args: list) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, args)]

    def month_cost(self) -> float:
        start = _midnight(date.today().replace(day=1))
        return self._query("SELECT COALESCE(SUM(cost), 0) AS c FROM calls WHERE ts >= ?", [start])[0]["c"]

    def report(self, days: int, key_id: str = "") -> dict:
        days = max(1, min(int(days), 366))
        first = date.today() - timedelta(days=days - 1)
        start = _midnight(first)
        before = _midnight(first - timedelta(days=days))
        key_sql, key_args = (" AND key_id = ?", [key_id]) if key_id else ("", [])
        where, args = f"WHERE ts >= ?{key_sql}", [start, *key_args]

        by_day = {r["day"]: r for r in self._query(
            f"SELECT date(ts, 'unixepoch', 'localtime') AS day, {_TOTALS} FROM calls {where} GROUP BY day", args)}
        series = []
        for i in range(days):
            day = (first + timedelta(days=i)).isoformat()
            series.append({**_EMPTY, **by_day.get(day, {}), "day": day})

        def group(column: str) -> list[dict]:
            return self._query(f"SELECT {column} AS name, {_TOTALS} FROM calls {where} GROUP BY {column}"
                               " ORDER BY cost DESC, calls DESC LIMIT 12", args)

        return {
            "days": days,
            "total": self._query(f"SELECT {_TOTALS} FROM calls {where}", args)[0],
            "previous": self._query(
                f"SELECT {_TOTALS} FROM calls WHERE ts >= ? AND ts < ?{key_sql}", [before, start, *key_args])[0],
            "series": series,
            "models": group("model"),
            "channels": group("channel"),
            "month_cost": self.month_cost(),
        }

    def clear(self) -> None:
        with self._lock, self._db:
            self._db.execute("DELETE FROM calls")

    def close(self) -> None:
        with self._lock:
            self._db.close()
