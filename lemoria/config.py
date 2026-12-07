"""Settings for the agent-side CLI.

Everything that configured PostgreSQL, the vault or GitHub is gone: memory now
lives in Lemoria (the platform) and is reached over MCP, so the only path this
CLI needs is where the agent definitions live.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_path(name: str, default: Path) -> Path:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else default


@dataclass
class Settings:
    opencode_agents_dir: Path = field(
        default_factory=lambda: _env_path(
            "LEMORIA_OPENCODE_AGENTS_DIR", Path("./.opencode/agents")
        )
    )


settings = Settings()
