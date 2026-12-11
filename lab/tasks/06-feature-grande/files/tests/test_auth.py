from accounts import auth, store


def test_login_ok(tmp_path):
    s = store.Store(tmp_path / "u.json", {"alice": {"password": "pw"}})
    assert auth.login(s, "alice", "pw") is True


def test_login_bad(tmp_path):
    s = store.Store(tmp_path / "u.json", {"alice": {"password": "pw"}})
    assert auth.login(s, "alice", "bad") is False


def test_unknown_user(tmp_path):
    s = store.Store(tmp_path / "u.json", {})
    assert auth.login(s, "nobody", "pw") is False
