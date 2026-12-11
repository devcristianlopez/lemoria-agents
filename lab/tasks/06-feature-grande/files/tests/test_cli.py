from accounts import cli, store


def test_status_ok(tmp_path, capsys):
    path = tmp_path / "u.json"
    store.Store(path, {"alice": {"password": "pw"}})
    cli.main(["--store", str(path), "status", "alice"])
    assert capsys.readouterr().out.strip() == "ok"


def test_status_unknown(tmp_path, capsys):
    path = tmp_path / "u.json"
    store.Store(path, {})
    cli.main(["--store", str(path), "status", "nobody"])
    assert capsys.readouterr().out.strip() == "unknown"
