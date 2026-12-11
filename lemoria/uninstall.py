"""Undo an install without touching anything Lemoria did not put there.

The agents and skills come from the install manifest, so a skill from another
package survives. The MCP block and the API key are separate decisions: the
block is what makes OpenCode talk to the platform, and the key lives outside
the OpenCode config, so each one is removed only when asked.
"""

from __future__ import annotations

import json
from pathlib import Path

KEY_DIR = Path.home() / ".config" / "lemoria"
KEY_PATH = KEY_DIR / "agents.key"
PROJECT_PATH = KEY_DIR / "agents.project"


def config_path(config_dir: Path) -> Path | None:
    """The file the installer wrote the MCP block into, if it exists."""
    for name in ("opencode.json", "opencode.jsonc"):
        candidate = config_dir / name
        if candidate.is_file():
            return candidate
    return None


def remove_mcp_block(config: Path, server: str = "lemoria") -> bool:
    """Drop the `mcp.<server>` entry and keep every other key untouched."""
    try:
        data = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    servers = data.get("mcp")
    if not isinstance(servers, dict) or server not in servers:
        return False
    servers.pop(server)
    if not servers:
        data.pop("mcp", None)
    config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return True


def remove_key_files() -> list[Path]:
    """Delete the API key and its project id. Returns what existed."""
    removed = []
    for path in (KEY_PATH, PROJECT_PATH):
        if path.is_file():
            path.unlink()
            removed.append(path)
    return removed
