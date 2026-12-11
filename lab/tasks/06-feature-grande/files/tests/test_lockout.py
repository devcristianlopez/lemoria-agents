"""Acceptance tests for the lockout feature. Do not modify this file."""

from datetime import UTC, datetime, timedelta

from accounts import auth, cli, store


class Clock:
    def __init__(self):
        self.moment = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self):
        return self.moment

    def advance(self, seconds):
        self.moment += timedelta(seconds=seconds)


def make(tmp_path):
    clock = Clock()
    s = store.Store(tmp_path / "u.json", {"alice": {"password": "pw"}}, clock=clock)
    return s, clock


def test_three_failures_lock_the_account(tmp_path):
    s, _ = make(tmp_path)
    for _ in range(3):
        assert auth.login(s, "alice", "bad") is False
    assert s.is_locked("alice") is True
    assert auth.login(s, "alice", "pw") is False


def test_success_resets_the_counter(tmp_path):
    s, _ = make(tmp_path)
    auth.login(s, "alice", "bad")
    auth.login(s, "alice", "bad")
    assert auth.login(s, "alice", "pw") is True
    for _ in range(3):
        auth.login(s, "alice", "bad")
    assert s.is_locked("alice") is True


def test_lock_expires_after_five_minutes(tmp_path):
    s, clock = make(tmp_path)
    for _ in range(3):
        auth.login(s, "alice", "bad")
    clock.advance(299)
    assert auth.login(s, "alice", "pw") is False
    clock.advance(2)
    assert auth.login(s, "alice", "pw") is True


def test_cli_reports_locked(tmp_path, capsys):
    path = tmp_path / "u.json"
    clock = Clock()
    s = store.Store(path, {"alice": {"password": "pw"}}, clock=clock)
    for _ in range(3):
        auth.login(s, "alice", "bad")
    cli.main(["--store", str(path), "status", "alice"])
    assert capsys.readouterr().out.strip() == "locked"
