"""Tests for `lemoria doctor` and `lemoria uninstall`."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from click.testing import CliRunner

from lemoria import doctor
from lemoria.agents import install_bundled, remove_installed
from lemoria.cli import cli
from lemoria.uninstall import remove_key_files, remove_mcp_block


@pytest.fixture(autouse=True)
def isolated_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Keep the checks off the developer's machine: no real opencode, no real db."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(doctor, "default_config_dir", lambda: tmp_path / "global-opencode")
    monkeypatch.setattr(doctor, "check_opencode", lambda: doctor.Check("opencode", "ok", "fake"))
    monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "fake"))


def make_opencode(target: Path, *, default_agent: str = "lemoria") -> Path:
    (target / "agents").mkdir(parents=True)
    (target / "skills" / "demo").mkdir(parents=True)
    (target / "agents" / "lemoria.md").write_text(
        "---\nname: lemoria\ndescription: demo\nmode: primary\n---\nbody\n"
    )
    (target / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\n")
    (target / "opencode.json").write_text(
        json.dumps({"$schema": "https://opencode.ai/config.json", "default_agent": default_agent})
    )
    return target


def install_manifest(tmp_path: Path, agents: str, skills: str) -> None:
    state = tmp_path / "state" / "lemoria"
    state.mkdir(parents=True, exist_ok=True)
    (state / "opencode-agents.manifest").write_text(agents)
    (state / "opencode-skills.manifest").write_text(skills)


class TestDoctorChecks:
    def test_a_healthy_install_has_no_failures(self, tmp_path: Path, monkeypatch):
        target = make_opencode(tmp_path / "opencode")
        install_manifest(tmp_path, "lemoria\n", "demo\n")
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))
        monkeypatch.setattr(doctor, "KEY_PATH", tmp_path / "missing.key")

        report = doctor.run(target, cwd=tmp_path)

        assert report.ok
        names = {check.name for check in report.checks}
        assert {"cli", "opencode", "config", "agent", "skills", "install"} <= names

    def test_a_missing_agent_fails(self, tmp_path: Path, monkeypatch):
        target = tmp_path / "opencode"
        (target / "agents").mkdir(parents=True)
        (target / "opencode.json").write_text(json.dumps({"default_agent": "lemoria"}))
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))

        report = doctor.run(target, cwd=tmp_path)

        assert not report.ok
        agent = next(check for check in report.checks if check.name == "agent")
        assert agent.status == doctor.FAIL
        assert "install.sh" in agent.hint

    def test_a_default_agent_that_is_not_installed_fails(self, tmp_path: Path, monkeypatch):
        target = make_opencode(tmp_path / "opencode", default_agent="lemoria")
        (target / "agents" / "lemoria.md").unlink()
        (target / "agents" / "otro.md").write_text("---\nname: otro\nmode: primary\n---\n")
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))

        report = doctor.run(target, cwd=tmp_path)

        agent = next(check for check in report.checks if check.name == "agent")
        assert agent.status == doctor.FAIL
        assert "install-agents" in agent.hint

    def test_a_manifest_entry_missing_on_disk_is_a_warning(self, tmp_path: Path, monkeypatch):
        target = make_opencode(tmp_path / "opencode")
        install_manifest(tmp_path, "lemoria\nretirado\n", "demo\n")
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))

        report = doctor.run(target, cwd=tmp_path)

        assert report.ok  # a warning is not a failure
        install = next(check for check in report.checks if check.name == "install")
        assert install.status == doctor.WARN
        assert "retirado" in install.detail

    def test_a_project_without_the_mcp_is_a_note(self, tmp_path: Path, monkeypatch):
        target = make_opencode(tmp_path / "opencode")
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))

        report = doctor.run(target, cwd=tmp_path)

        memory = next(check for check in report.checks if check.name == "memory")
        assert memory.status == doctor.INFO
        assert report.ok

    def test_a_project_config_with_the_mcp_is_found(self, tmp_path: Path):
        project = tmp_path / "repo"
        project.mkdir()
        config = project / "opencode.jsonc"
        config.write_text(
            json.dumps({"mcp": {"lemoria": {"type": "remote", "url": "https://x/mcp"}}})
        )

        check, server = doctor.check_mcp(doctor.find_project_config(project))

        assert check.status == doctor.OK
        assert server["url"] == "https://x/mcp"

    def test_a_key_with_open_permissions_warns(self, tmp_path: Path, monkeypatch):
        key = tmp_path / "agents.key"
        key.write_text("lmk_test")
        key.chmod(0o644)
        monkeypatch.setattr(doctor, "KEY_PATH", key)

        check = doctor.check_key()

        assert check.status == doctor.WARN
        assert "chmod 600" in check.hint

    def test_sse_payloads_are_parsed(self):
        body = 'event: message\ndata: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}\n'

        assert doctor._sse_json(body) == {"jsonrpc": "2.0", "id": 2, "result": {"tools": []}}

    def test_plain_json_is_parsed(self):
        assert doctor._sse_json('{"a": 1}') == {"a": 1}

    def test_garbage_is_not_a_crash(self):
        assert doctor._sse_json("<html>") is None


class TestDoctorCommand:
    def test_it_prints_checks_and_succeeds(self, tmp_path: Path, monkeypatch):
        target = make_opencode(tmp_path / "opencode")
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))

        result = CliRunner().invoke(cli, ["doctor", "--dir", str(target)])

        assert result.exit_code == 0, result.output
        assert "default_agent = lemoria" in result.output
        assert "1 agente: lemoria" in result.output

    def test_json_output_is_machine_readable(self, tmp_path: Path, monkeypatch):
        target = make_opencode(tmp_path / "opencode")
        monkeypatch.setattr(doctor, "check_telemetry", lambda: doctor.Check("telemetry", "ok", "1"))

        result = CliRunner().invoke(cli, ["doctor", "--dir", str(target), "--json"])

        payload = json.loads(result.output)
        assert payload["ok"] is True
        assert {check["name"] for check in payload["checks"]} >= {"config", "agent"}

    def test_a_broken_install_exits_non_zero(self, tmp_path: Path):
        target = tmp_path / "opencode"
        target.mkdir()

        result = CliRunner().invoke(cli, ["doctor", "--dir", str(target)])

        assert result.exit_code == 1
        assert "FAIL" in result.output


class TestRemoveInstalled:
    def test_it_removes_only_what_the_manifest_lists(self, tmp_path: Path):
        target = tmp_path / "opencode"
        for name in ("lemoria", "orchestrator"):
            (target / "agents").mkdir(parents=True, exist_ok=True)
            (target / "agents" / f"{name}.md").write_text("---\n")
        third_party = target / "skills" / "superpowers-tdd"
        third_party.mkdir(parents=True)
        (third_party / "SKILL.md").write_text("---\n")
        ours = target / "skills" / "demo"
        ours.mkdir(parents=True)
        (ours / "SKILL.md").write_text("---\n")
        install_manifest(tmp_path, "lemoria\norchestrator\n", "demo\n")

        removed = remove_installed(target)

        assert removed == {"agents": ["lemoria", "orchestrator"], "skills": ["demo"]}
        assert not (target / "agents" / "lemoria.md").exists()
        assert (third_party / "SKILL.md").is_file()

    def test_dry_run_touches_nothing(self, tmp_path: Path):
        target = tmp_path / "opencode"
        (target / "agents").mkdir(parents=True)
        (target / "agents" / "lemoria.md").write_text("---\n")
        install_manifest(tmp_path, "lemoria\n", "")

        removed = remove_installed(target, dry_run=True)

        assert removed["agents"] == ["lemoria"]
        assert (target / "agents" / "lemoria.md").is_file()

    def test_it_forgets_the_manifest_once_done(self, tmp_path: Path):
        target = tmp_path / "opencode"
        (target / "agents").mkdir(parents=True)
        (target / "agents" / "lemoria.md").write_text("---\n")
        install_manifest(tmp_path, "lemoria\n", "")

        remove_installed(target)

        assert not (tmp_path / "state" / "lemoria" / "opencode-agents.manifest").exists()


class TestRemoveMcpBlock:
    def test_it_drops_only_the_lemoria_server(self, tmp_path: Path):
        config = tmp_path / "opencode.json"
        config.write_text(
            json.dumps(
                {
                    "default_agent": "lemoria",
                    "mcp": {
                        "lemoria": {"type": "remote", "url": "https://x"},
                        "otro": {"type": "local", "command": ["y"]},
                    },
                }
            )
        )

        assert remove_mcp_block(config) is True
        data = json.loads(config.read_text())
        assert list(data["mcp"]) == ["otro"]
        assert data["default_agent"] == "lemoria"

    def test_it_is_a_noop_without_the_server(self, tmp_path: Path):
        config = tmp_path / "opencode.json"
        config.write_text(json.dumps({"default_agent": "lemoria"}))

        assert remove_mcp_block(config) is False

    def test_it_leaves_an_unparseable_file_alone(self, tmp_path: Path):
        config = tmp_path / "opencode.json"
        config.write_text("{ broken")

        assert remove_mcp_block(config) is False
        assert config.read_text() == "{ broken"


class TestUninstallCommand:
    def _install(self, tmp_path: Path) -> Path:
        source = tmp_path / "bundled"
        (source / "agents").mkdir(parents=True)
        (source / "skills" / "demo").mkdir(parents=True)
        (source / "agents" / "lemoria.md").write_text("---\nname: lemoria\n---\n")
        (source / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\n")
        target = tmp_path / "opencode"
        install_bundled(target, source=source)
        return target

    def test_dry_run_lists_without_removing(self, tmp_path: Path):
        target = self._install(tmp_path)

        result = CliRunner().invoke(cli, ["uninstall", "--dir", str(target), "--dry-run"])

        assert result.exit_code == 0, result.output
        assert "dry run" in result.output
        assert (target / "agents" / "lemoria.md").is_file()

    def test_it_removes_with_yes(self, tmp_path: Path):
        target = self._install(tmp_path)

        result = CliRunner().invoke(cli, ["uninstall", "--dir", str(target), "--yes"])

        assert result.exit_code == 0, result.output
        assert not (target / "agents" / "lemoria.md").exists()
        assert not (target / "skills" / "demo").exists()

    def test_declining_the_confirmation_changes_nothing(self, tmp_path: Path):
        target = self._install(tmp_path)

        result = CliRunner().invoke(cli, ["uninstall", "--dir", str(target)], input="n\n")

        assert result.exit_code == 1
        assert (target / "agents" / "lemoria.md").is_file()

    def test_purge_removes_the_key(self, tmp_path: Path, monkeypatch):
        from lemoria import uninstall

        target = self._install(tmp_path)
        key = tmp_path / "agents.key"
        key.write_text("lmk_test")
        monkeypatch.setattr(uninstall, "KEY_PATH", key)
        monkeypatch.setattr(uninstall, "PROJECT_PATH", tmp_path / "agents.project")

        result = CliRunner().invoke(cli, ["uninstall", "--dir", str(target), "--yes", "--purge"])

        assert result.exit_code == 0, result.output
        assert not key.exists()

    def test_remove_key_files_reports_what_existed(self, tmp_path: Path, monkeypatch):
        from lemoria import uninstall

        key = tmp_path / "agents.key"
        key.write_text("lmk_test")
        monkeypatch.setattr(uninstall, "KEY_PATH", key)
        monkeypatch.setattr(uninstall, "PROJECT_PATH", tmp_path / "agents.project")

        assert remove_key_files() == [key]
        assert remove_key_files() == []


class TestMemoryStatus:
    def test_a_missing_cache_is_not_a_claim(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        monkeypatch.setattr(mcp, "KEY_PATH", tmp_path / "missing.key")

        status = mcp.summarize(tmp_path)

        assert status["online"] is None
        assert status["key"] is False
        assert status["configured"] is False

    def test_the_cache_round_trips(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))

        mcp.write_cache(online=True, url="https://x/mcp", tools=14)
        status = mcp.summarize(tmp_path)

        assert status["online"] is True
        assert status["tools"] == 14
        assert status["checkedAt"]

    def test_a_failed_check_keeps_the_reason(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))

        mcp.write_cache(online=False, url="https://x/mcp", error="HTTP 403")
        status = mcp.summarize(tmp_path)

        assert status["online"] is False
        assert status["error"] == "HTTP 403"

    def test_project_config_is_read_for_the_server_block(self, tmp_path: Path):
        from lemoria import mcp

        project = tmp_path / "repo"
        project.mkdir()
        (project / "opencode.json").write_text(
            json.dumps({"mcp": {"lemoria": {"type": "remote", "url": "https://y/mcp"}}})
        )

        server = mcp.server_config(project)

        assert server is not None
        assert server["url"] == "https://y/mcp"

    def test_a_corrupt_cache_is_ignored(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        state = tmp_path / "state" / "lemoria"
        state.mkdir(parents=True)
        (state / "mcp-status.json").write_text("{ broken")
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))

        assert mcp.read_cache() is None


class TestOnlineUrl:
    def test_the_configured_server_wins(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        mcp.write_cache(online=True, url="https://cached/mcp", tools=3)

        assert doctor.online_url({"url": "https://config/mcp"}) == "https://config/mcp"

    def test_the_cache_url_is_the_fallback(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        mcp.write_cache(online=True, url="https://cached/mcp", tools=3)

        assert doctor.online_url(None) == "https://cached/mcp"

    def test_the_default_endpoint_is_last(self, tmp_path: Path, monkeypatch):
        from lemoria import mcp

        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))

        assert doctor.online_url(None) == mcp.DEFAULT_URL


class TestFinishedSound:
    """The watcher turns `time_idle` into a sound and nothing else."""

    def _db(self, tmp_path: Path, rows) -> Path:
        db = tmp_path / "opencode.db"
        conn = sqlite3.connect(db)
        conn.execute(
            "CREATE TABLE session_v2 (id text PRIMARY KEY, agent text, directory text,"
            " parent_id text, time_idle integer, time_updated integer)"
        )
        conn.executemany(
            "INSERT INTO session_v2 (id, agent, directory, parent_id, time_idle,"
            " time_updated) VALUES (?,?,?,?,?,?)",
            rows,
        )
        conn.commit()
        conn.close()
        return db

    def test_it_returns_root_sessions_that_finished_after_the_cursor(self, tmp_path: Path):
        from lemoria import notify

        db = self._db(
            tmp_path,
            [
                ("a", "lemoria", "/p/Lemoria", None, 500, 500),
                ("b", "build", "/p/lemoria-agents", None, 100, 100),
                ("c", "general", "/p/x", "a", 600, 600),
            ],
        )

        finished = notify.finished_sessions(db, 400)

        assert finished == [("lemoria", "/p/Lemoria")]

    def test_subagents_do_not_ring_the_bell(self, tmp_path: Path):
        from lemoria import notify

        db = self._db(tmp_path, [("c", "general", "/p/x", "parent", 900, 900)])

        assert notify.finished_sessions(db, 800) == []

    def test_a_missing_database_is_silent(self, tmp_path: Path):
        from lemoria import notify

        assert notify.finished_sessions(tmp_path / "nope.db", 0) == []

    def test_set_sound_copies_to_the_stable_path(self, tmp_path: Path, monkeypatch):
        from lemoria import notify

        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
        source = tmp_path / "clip.mp3"
        source.write_bytes(b"ID3")

        destination = notify.set_sound(source)

        assert destination == tmp_path / "data" / "lemoria" / "sounds" / "agent-finished.mp3"
        assert destination.read_bytes() == b"ID3"

    def test_play_is_false_without_a_file(self, tmp_path: Path):
        from lemoria import notify

        assert notify.play(tmp_path / "missing.mp3") is False

    def test_player_prefers_pipewire(self, monkeypatch):
        from lemoria import notify

        monkeypatch.setattr(
            notify.shutil, "which", lambda name: f"/usr/bin/{name}" if name == "pw-play" else None
        )

        command = notify.player_command(Path("/tmp/x.mp3"))

        assert command is not None
        assert command[0] == "/usr/bin/pw-play"
        assert command[-1] == "/tmp/x.mp3"
