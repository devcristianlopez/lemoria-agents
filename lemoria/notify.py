"""Play a sound when an agent finishes a turn.

opencode records `time_idle` on the session the moment a turn ends, which is
the exact event we want. A small watcher polls for new idle marks and plays
the configured clip; nothing is inferred from tokens or timing.

The watcher is a user service, so it works with the panel closed and with no
terminal open.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from .opencode_telemetry import default_db_path

DEFAULT_SOUND_NAME = "agent-finished.mp3"
POLL_SECONDS = 2.0

# First one that exists wins. pw-play/paplay handle mp3 through the session's
# own server; ffplay and mpv cover a machine without either.
PLAYERS: tuple[tuple[str, list[str]], ...] = (
    ("pw-play", []),
    ("paplay", []),
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("mpv", ["--no-video", "--really-quiet"]),
)


def sounds_dir() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    return Path(data_home) / "lemoria" / "sounds"


def sound_path() -> Path:
    override = os.environ.get("LEMORIA_SOUND")
    return Path(override).expanduser() if override else sounds_dir() / DEFAULT_SOUND_NAME


def player_command(path: Path) -> list[str] | None:
    for name, flags in PLAYERS:
        binary = shutil.which(name)
        if binary:
            return [binary, *flags, str(path)]
    return None


def play(path: Path | None = None) -> bool:
    """Play the clip without blocking the caller. False when there is nothing to play."""
    target = path or sound_path()
    if not target.is_file():
        return False
    command = player_command(target)
    if command is None:
        return False
    try:
        subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return False
    return True


def set_sound(source: Path) -> Path:
    """Copy the user's clip to a stable path the service can always find."""
    source = source.expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"no sound file at {source}")
    destination = sounds_dir() / DEFAULT_SOUND_NAME
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return destination


def finished_sessions(db: Path, since_ms: int) -> list[tuple[str, str | None]]:
    """Root sessions that went idle after `since_ms`, oldest first.

    Subagent sessions are skipped: one prompt can finish several of them and
    the sound is about the turn the user is waiting for.
    """
    if not db.is_file():
        return []
    uri = f"{db.resolve().as_uri()}?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=2)
    except sqlite3.Error:
        return []
    try:
        connection.execute("PRAGMA query_only = ON")
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "session_v2" not in tables:
            return []
        rows = connection.execute(
            "SELECT agent, directory FROM session_v2"
            " WHERE time_idle IS NOT NULL AND time_idle > ? AND parent_id IS NULL"
            " ORDER BY time_idle",
            (since_ms,),
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        connection.close()
    return [(agent or "", directory) for agent, directory in rows]


def watch(poll: float = POLL_SECONDS, db: Path | None = None) -> None:
    """Poll for finished turns and play the clip once per batch."""
    database = db or default_db_path()
    # Everything before this moment is history: starting the watcher must not
    # replay every turn of the day.
    cursor = int(time.time() * 1000)
    while True:
        time.sleep(poll)
        finished = finished_sessions(database, cursor)
        if not finished:
            continue
        cursor = int(time.time() * 1000)
        if play():
            names = ", ".join(agent for agent, _ in finished)
            print(f"played {sound_path().name} for {names}", flush=True)


def main() -> int:  # pragma: no cover - the service entry point
    try:
        watch()
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
