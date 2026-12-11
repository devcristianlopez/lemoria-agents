"""Tiny JSON-backed user store."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path


class Store:
    def __init__(self, path, users=None, clock=None):
        self.path = Path(path)
        self.clock = clock or (lambda: datetime.now(UTC))
        self.users = dict(users or {})
        if self.path.exists():
            self.users = json.loads(self.path.read_text())
        elif users:
            self.save()

    def save(self) -> None:
        self.path.write_text(json.dumps(self.users, indent=2))

    def get(self, username: str):
        return self.users.get(username)

    def set(self, username: str, record: dict) -> None:
        self.users[username] = record
        self.save()

    def now(self):
        return self.clock()

    def is_locked(self, username: str) -> bool:
        record = self.users.get(username) or {}
        locked_until = record.get("locked_until")
        return bool(locked_until) and datetime.fromisoformat(locked_until) > self.now()
