"""Build hooks for Lemoria Agents.

The agent and skill definitions live in ``.opencode/`` because that is where
OpenCode reads them from a checkout. An installed package has no checkout, so
the wheel carries its own copy under ``lemoria/bundled/``; ``lemoria
install-agents`` deploys those files to ``~/.config/opencode``.

Copying at build time keeps one source of truth: the same files OpenCode uses
in this repository are the ones that travel in the package.
"""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).parent
BUNDLED = "bundled"


class BuildPyWithBundled(build_py):
    """Copy ``.opencode/`` into ``lemoria/bundled/`` inside the build tree."""

    def run(self):
        super().run()
        self._bundle_opencode()

    def _bundle_opencode(self) -> None:
        source = ROOT / ".opencode"
        if not source.is_dir():
            raise SystemExit("error: .opencode/ is missing; the wheel would ship without agents")

        target = Path(self.build_lib) / "lemoria" / BUNDLED
        agents = sorted((source / "agents").glob("*.md"))
        skills = sorted((source / "skills").glob("*/SKILL.md"))

        if not agents or not skills:
            raise SystemExit("error: no agent or skill definitions found under .opencode/")

        for path in agents:
            self._copy(path, target / "agents" / path.name)
        for path in skills:
            self._copy(path, target / "skills" / path.parent.name / "SKILL.md")

    @staticmethod
    def _copy(source: Path, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())


setup(cmdclass={"build_py": BuildPyWithBundled})
