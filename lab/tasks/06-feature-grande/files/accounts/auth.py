"""Login checks."""

from .store import Store


def login(store: Store, username: str, password: str) -> bool:
    record = store.get(username)
    if record is None:
        return False
    return record.get("password") == password
