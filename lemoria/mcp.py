"""Where the memory connection stands, for the CLI and the Omarchy panel.

The MCP is optional and per project, so "connected" is not a property of the
machine. Two facts can be known without lying: whether a key exists and whether
the last explicit check (`lemoria doctor --online`) reached the server. The
cache keeps that second answer so the panel never has to make a network call
from a widget that repaints every minute.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

KEY_PATH = Path.home() / ".config" / "lemoria" / "agents.key"
PROJECT_PATH = Path.home() / ".config" / "lemoria" / "agents.project"
CONFIG_NAMES = ("opencode.json", "opencode.jsonc")
DEFAULT_URL = "https://mcp.lemoria.org/mcp"


def cache_path() -> Path:
    state_home = os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")
    return Path(state_home) / "lemoria" / "mcp-status.json"


def read_cache() -> dict | None:
    try:
        data = json.loads(cache_path().read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def write_cache(
    *, online: bool, url: str | None, tools: int | None = None, error: str = ""
) -> None:
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "online": online,
                "url": url,
                "tools": tools,
                "error": error,
                "checkedAt": datetime.now(UTC).isoformat(),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def find_project_config(start: Path | None = None) -> Path | None:
    """The nearest opencode config above the working directory."""
    current = (start or Path.cwd()).resolve()
    for directory in (current, *current.parents):
        for name in CONFIG_NAMES:
            candidate = directory / name
            if candidate.is_file():
                return candidate
    return None


def server_config(cwd: Path | None = None) -> dict | None:
    """The `mcp.lemoria` block, from the project config or the global one."""
    candidates = []
    project = find_project_config(cwd)
    if project is not None:
        candidates.append(project)
    candidates.append(Path.home() / ".config" / "opencode" / "opencode.json")
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        server = (data.get("mcp") or {}).get("lemoria")
        if isinstance(server, dict):
            return server
    return None


def summarize(cwd: Path | None = None) -> dict:
    """What the panel and `doctor` can say about the memory connection."""
    server = server_config(cwd)
    cache = read_cache() or {}
    return {
        "configured": server is not None,
        "url": (server or {}).get("url") or cache.get("url"),
        "key": KEY_PATH.is_file(),
        "online": cache.get("online") if cache else None,
        "tools": cache.get("tools"),
        "checkedAt": cache.get("checkedAt"),
        "error": cache.get("error", ""),
    }
