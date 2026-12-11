"""Tests for CLI commands."""

from pathlib import Path

from click.testing import CliRunner

from lemoria.cli import cli


class TestCLI:
    """Test CLI command existence and help output."""

    def test_version_comes_from_the_installed_metadata(self):
        """`__version__` is read from the package metadata, not a literal.

        A hardcoded copy is exactly how the two drifted apart (0.1.0 here
        against 0.2.0 in pyproject) — nothing read the literal, so nothing
        caught the disagreement.
        """
        import tomllib
        from pathlib import Path as _Path

        from lemoria import __version__

        pyproject = tomllib.loads(
            _Path(__file__).resolve().parents[1].joinpath("pyproject.toml").read_text()
        )
        assert __version__ == pyproject["project"]["version"]

    def test_version_flag_prints_it(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "lemoria" in result.output

    def test_configure_prints_model_effort_workflow(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["configure"])
        assert result.exit_code == 0
        assert "lemoria agent model <agent> <provider/model> --effort <effort>" in result.output

    def test_agent_model_accepts_effort_alias(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["agent", "model", "--help"])
        assert result.exit_code == 0
        assert "--effort" in result.output

    def test_agent_effort_command_exists(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["agent", "effort", "--help"])
        assert result.exit_code == 0
        assert "EFFORT" in result.output

    def test_omarchy_install_fails_clearly_when_omarchy_cli_missing(self, monkeypatch):
        import shutil

        _stub_omarchy_install_side_effects(monkeypatch)
        monkeypatch.setattr(
            shutil, "which", lambda name: None if name == "omarchy" else "/usr/bin/systemctl"
        )

        runner = CliRunner()
        result = runner.invoke(cli, ["omarchy", "install"])

        assert result.exit_code != 0
        assert "omarchy CLI not found in PATH" in result.output
        assert "omarchy plugin enable lemoria.usage --after omarchy.agents" in result.output

    def test_omarchy_install_surfaces_plugin_enable_failure(self, monkeypatch):
        import shutil
        import subprocess

        _stub_omarchy_install_side_effects(monkeypatch)
        monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda *args, **kwargs: subprocess.CompletedProcess(
                args[0], 1, stdout="", stderr="disabled by policy"
            ),
        )

        runner = CliRunner()
        result = runner.invoke(cli, ["omarchy", "install"])

        assert result.exit_code != 0
        assert "Could not enable lemoria.usage automatically" in result.output
        assert "disabled by policy" in result.output


def _stub_omarchy_install_side_effects(monkeypatch):
    from lemoria import budget, omarchy
    from lemoria import opencode_telemetry as telemetry

    monkeypatch.setattr(omarchy, "remove_legacy_agents_record", lambda: False)
    monkeypatch.setattr(omarchy, "install_plugin", lambda: "/tmp/plugin")
    monkeypatch.setattr(omarchy, "install_codex_stabilizer", lambda: ("/tmp/service", "/tmp/codex"))
    monkeypatch.setattr(
        omarchy, "install_timer", lambda interval: ("/tmp/lemoria.service", "/tmp/lemoria.timer")
    )
    monkeypatch.setattr(omarchy, "build_record", lambda *args, **kwargs: {"ok": True})
    monkeypatch.setattr(omarchy, "write_record", lambda record: "/tmp/record.json")
    monkeypatch.setattr(omarchy, "stabilize_codex_record", lambda: (False, "unchanged"))
    monkeypatch.setattr(omarchy, "known_agents", list)
    monkeypatch.setattr(omarchy, "current_default_model", lambda: None)
    monkeypatch.setattr(budget.Budget, "load", staticmethod(dict))

    class FakeTelemetry:
        def read(self):
            return {}

    monkeypatch.setattr(telemetry, "OpenCodeTelemetry", FakeTelemetry)


class TestInstallAgentsCommand:
    REPO = Path(__file__).resolve().parents[1]
    AGENTS = len(list((REPO / ".opencode" / "agents").glob("*.md")))
    SKILLS = len(list((REPO / ".opencode" / "skills").glob("*/SKILL.md")))

    def test_dry_run_reports_the_bundle(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(cli, ["install-agents", "--dir", str(tmp_path), "--dry-run"])

        assert result.exit_code == 0, result.output
        assert f"{self.AGENTS} agent(s) and {self.SKILLS} skill(s)" in result.output
        assert not (tmp_path / "agents").exists()

    def test_it_deploys_the_bundle(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(cli, ["install-agents", "--dir", str(tmp_path)])

        assert result.exit_code == 0, result.output
        assert len(list((tmp_path / "agents").glob("*.md"))) == self.AGENTS
        assert len(list((tmp_path / "skills").glob("*/SKILL.md"))) == self.SKILLS
