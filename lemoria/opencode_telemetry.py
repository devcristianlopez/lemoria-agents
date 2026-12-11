"""Read-only telemetry from opencode's own database.

opencode records every session in ``$XDG_DATA_HOME/opencode/opencode.db``:
which agent ran it, which model, the token split and the cost. That is the
same data the orchestrator is asked about ("what is running, on what model,
how much has it spent"), so there is no reason to make the agents re-report it
over the SDD ledger.

The file is large (hundreds of MB on an active machine) and opencode writes to
it while we read, so every connection is read-only and every aggregate is
pushed into SQL. opencode owns this schema and may change it between
versions, so the columns are feature-detected and a missing one degrades the
report instead of raising.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .budget import month_start_ms

# What the report still needs from `session`. It used to include the token
# columns and time_created; those moved to `message`, which knows when the
# tokens were spent rather than when the session began. Requiring them here
# would reject a database that is perfectly readable.
_SESSION_COLUMNS = {"agent", "cost", "parent_id", "time_updated"}

# A session touched within this window counts as in flight. opencode has no
# explicit "running" flag, so recency is the honest signal.
ACTIVE_WINDOW_SECONDS = 300


@dataclass
class ModelBucket:
    """One model's totals, in the four buckets the panel's contract names.

    ``reasoning`` is tracked because the total reported to the CLI counts it,
    but the panel has no field for it: its contract is four buckets, so the
    panel's own sum is lower than `total_tokens` by exactly the reasoning
    tokens. Widening the contract is Omarchy's call, not ours.
    """

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read: int = 0
    cache_write: int = 0
    reasoning: int = 0

    @property
    def tokens(self) -> int:
        """Everything this bucket spent.

        Written out by hand in three places, one of which forgot the
        reasoning tokens, and the per-model line stopped adding up to the
        total. One definition instead.
        """
        return (
            self.input_tokens
            + self.output_tokens
            + self.reasoning
            + self.cache_read
            + self.cache_write
        )

    def as_contract(self) -> dict:
        """Shape the Omarchy panel expects for `modelUsage`."""
        return {
            "inputTokens": self.input_tokens,
            "outputTokens": self.output_tokens,
            "cacheReadInputTokens": self.cache_read,
            "cacheCreationInputTokens": self.cache_write,
        }


@dataclass
class AgentUsage:
    name: str
    sessions: int = 0
    subagent_sessions: int = 0
    active_sessions: int = 0
    tokens: int = 0
    cost: float = 0.0
    model: str | None = None
    variant: str | None = None
    # Folder of the newest session for this agent. With several projects open
    # at once, the panel needs to say where the work is happening.
    project: str | None = None
    prompts: int = 0
    # What this agent spent since midnight. Without it the panel can only show
    # an all-time number per agent, which is not a number anyone acts on.
    today_tokens: int = 0
    today_prompts: int = 0
    # Every model this agent has used, heaviest first. An agent is not pinned
    # to one model: the orchestrator runs on whatever the user picked, and a
    # subagent can be switched mid-session. Reporting a single "model" for an
    # agent is how a wrong answer becomes invisible. ``model`` is the one used
    # last, not the heaviest: "what is it running" is about recency.
    models: dict = field(default_factory=dict)


@dataclass
class ProjectUsage:
    """One agent in one folder.

    The same agent can run in two projects at once, and the panel has to show
    them apart: "lemoria in Lemoria" and "lemoria in other-thing" are two
    different sessions with two different models.
    """

    agent: str
    project: str | None = None
    tokens: int = 0
    today_tokens: int = 0
    prompts: int = 0
    today_prompts: int = 0
    sessions: int = 0
    active_sessions: int = 0
    cost: float = 0.0
    model: str | None = None


@dataclass
class Telemetry:
    """Everything the CLI and the panel record need."""

    available: bool = False
    reason: str = ""
    total_sessions: int = 0
    subagent_sessions: int = 0
    total_prompts: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    today_sessions: int = 0
    today_prompts: int = 0
    today_tokens: int = 0
    today_by_model: dict = field(default_factory=dict)
    # Since midnight on the 1st, local. The window a monthly budget is measured
    # against, kept separate from "today": they reset on different days.
    month_tokens: int = 0
    recent_days: list = field(default_factory=list)
    by_model: dict = field(default_factory=dict)
    by_agent: dict = field(default_factory=dict)
    # Keyed by (agent, directory) so two sessions of one agent in two folders
    # stay separate. The value carries the display name.
    by_project: dict = field(default_factory=dict)
    active_dates: list = field(default_factory=list)


def default_db_path() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    return Path(data_home) / "opencode" / "opencode.db"


# Token accounting lives on messages, not on `session`. The session table only
# carries a running total stamped with the session's *creation* time, which
# makes a session that starts at 23:31 and runs past midnight report nothing at
# all for the new day. Every message has its own timestamp and its own token
# split, so attributing per message is both exact and cheap. The two agree
# exactly in total: summing the message rows reproduces the session totals.
_MESSAGE_TOKEN_SUM = (
    "COALESCE(json_extract(m.data,'$.tokens.input'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.output'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.reasoning'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.cache.read'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.cache.write'),0)"
)
# opencode v2 moved turns to `session_message` and made the model a nested
# object. Legacy `message` rows keep providerID/modelID at the top level.
_MESSAGE_MODEL_V2 = (
    "CASE WHEN json_type(data,'$.model') = 'object'"
    " THEN json_extract(data,'$.model.providerID') || '/' || json_extract(data,'$.model.id')"
    " ELSE json_extract(data,'$.providerID') || '/' || json_extract(data,'$.modelID')"
    " END"
)
_MESSAGE_MODEL_LEGACY = "json_extract(data,'$.providerID') || '/' || json_extract(data,'$.modelID')"
# Both schemas are projected onto this shape so every aggregate stays SQL and
# only has to know one dialect.
_MESSAGE_COLUMNS = "id, session_id, time_created, data, type, model"
# Only assistant turns consume tokens; user rows carry zeroes. v2 records the
# role in a dedicated `type` column rather than inside the JSON payload.
_ASSISTANT = "m.type = 'assistant'"


def _message_cte(tables: set[str]) -> str:
    """Normalize `session_message` (v2) and `message` (legacy) into one source.

    A v2 build still keeps the legacy table for history opencode copied but
    never deleted. The same id can appear in both, so only legacy rows that v2
    does not own are added: counting a duplicated id twice would inflate every
    total.
    """
    v2 = (
        f"SELECT id, session_id, time_created, data, type, {_MESSAGE_MODEL_V2} FROM session_message"
    )
    legacy = (
        "SELECT id, session_id, time_created, data, json_extract(data,'$.role'),"
        f" {_MESSAGE_MODEL_LEGACY} FROM message"
    )
    if "session_message" in tables:
        branches = [v2]
        if "message" in tables:
            branches.append(f"{legacy} WHERE id NOT IN (SELECT id FROM session_message)")
    else:
        branches = [legacy]
    return f"WITH src({_MESSAGE_COLUMNS}) AS ({' UNION ALL '.join(branches)}) "


def _session_source(
    tables: set[str], idle_column: bool = False, directory_column: bool = False
) -> str:
    """The session table, with legacy rows added when v2 has taken over.

    v2 sessions live in `session_v2`; `session` keeps the pre-v2 rows. Both
    carry the same four facts the report needs.
    """
    columns = "id, agent, cost, parent_id, time_updated"
    # Old shapes may lack these columns entirely (v1 never had idle; older v2
    # builds may predate directory). NULL keeps every reader valid.
    directory = "directory" if directory_column else "NULL AS directory"
    idle = "time_idle" if idle_column else "NULL AS time_idle"
    if "session_v2" not in tables:
        return f"(SELECT {columns}, {directory}, NULL AS time_idle FROM session) AS session"
    v2 = f"SELECT {columns}, {directory}, {idle} FROM session_v2"
    if "session" not in tables:
        return f"({v2}) AS session"
    return (
        f"({v2} UNION ALL SELECT {columns}, {directory}, NULL AS time_idle FROM session"
        " WHERE id NOT IN (SELECT id FROM session_v2)) AS session"
    )


def _epoch_ms(days_ago: int = 0) -> int:
    """Start of the day boundary, in *local* time.

    The panel buckets by the user's calendar day, and so does Omarchy's own
    collector (datetime.now().date()). Using UTC here would file a morning
    session under the previous day for anyone west of Greenwich, which is
    exactly where this is being read.
    """
    # Naive local time on purpose: see the docstring.
    when = datetime.now().astimezone().replace(tzinfo=None) - timedelta(days=days_ago)
    start_of_day = when.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(start_of_day.timestamp() * 1000)


def _model_id(raw: str | None) -> str:
    """`model` is a JSON blob like {"id":"big-pickle","providerID":"opencode"}.

    Fall back to a tolerant read for a schema that stores a bare string.
    """
    if not raw:
        return "unknown"
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        parsed = None
    if isinstance(parsed, dict):
        model_id = str(parsed.get("id") or "unknown")
        provider = str(parsed.get("providerID") or "")
        return f"{provider}/{model_id}" if provider else model_id
    return str(raw).rstrip("/").split("/")[-1] or "unknown"


def _model_variant(raw: str | None) -> str | None:
    try:
        parsed = json.loads(raw or "")
    except (ValueError, TypeError):
        return None
    return parsed.get("variant") if isinstance(parsed, dict) else None


class OpenCodeTelemetry:
    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path) if db_path else default_db_path()

    def _connect(self) -> sqlite3.Connection:
        # mode=ro plus query_only guarantees a read can never block opencode's
        # writer or leave a WAL/journal file behind.
        uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=2)
        conn.execute("PRAGMA query_only = ON")
        # 16 MB of page cache is enough for the grouped scan and keeps the
        # process around 220 MB instead of 500 MB. The collector runs every
        # minute on a small laptop; a spike there is felt as lag.
        conn.execute("PRAGMA cache_size = -16000")
        return conn

    @staticmethod
    def _tables(conn: sqlite3.Connection) -> set[str]:
        return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _missing_columns(self, conn: sqlite3.Connection) -> set[str]:
        """What this opencode build lacks for us to read it at all.

        A message table is not optional: token accounting, the per-day chart
        and the per-agent model split all come from it, because a session row
        only carries a total stamped with the session's start. v2 renamed that
        table to `session_message` and the session table to `session_v2`; a
        build with either pair is readable. Anything else gets the plain
        "schema changed" report instead of a raw "no such table" from
        whichever query happened to run first.
        """
        tables = self._tables(conn)
        if "session_message" not in tables and "message" not in tables:
            return {"message table"}
        session_table = (
            "session_v2" if "session_v2" in tables else "session" if "session" in tables else None
        )
        if session_table is None:
            return {"session table"}
        have = {row[1] for row in conn.execute(f"PRAGMA table_info({session_table})")}
        return _SESSION_COLUMNS - have

    def read(self) -> Telemetry:
        telemetry = Telemetry()
        if not self.db_path.is_file():
            telemetry.reason = f"no opencode database at {self.db_path}"
            return telemetry

        try:
            conn = self._connect()
        except sqlite3.Error as error:
            telemetry.reason = f"cannot open opencode database: {error}"
            return telemetry

        try:
            missing = self._missing_columns(conn)
            if missing:
                # Degrade rather than raise: a future opencode schema should
                # cost us the report, not crash the command.
                telemetry.reason = f"opencode schema changed, missing: {', '.join(sorted(missing))}"
                return telemetry
            self._read_into(conn, telemetry)
            telemetry.available = True
        except sqlite3.Error as error:
            telemetry.reason = f"opencode database error: {error}"
        finally:
            conn.close()
        return telemetry

    def _read_into(self, conn: sqlite3.Connection, out: Telemetry) -> None:
        # Session-level facts still come from `session`: it is the only place
        # that knows how many sessions ran and which were subagent runs.
        # Everything measured in *tokens* comes from `message` instead, because
        # only a message knows when its tokens were spent and which model spent
        # them. Reading tokens off `session` attributes a whole session to the
        # day it started, so a session that crosses midnight reports nothing for
        # the new day and a multi-day session dumps its whole total on day one.
        # Cost is the one number still read off `session`, because opencode
        # keeps it as a session-level rollup and the per-agent cost is summed
        # from the same place. Tokens are the opposite case: the session only
        # holds a total, so they come per message.
        today = _epoch_ms()
        month = month_start_ms()
        active_cutoff = int((time.time() - ACTIVE_WINDOW_SECONDS) * 1000)
        tables = self._tables(conn)
        messages = _message_cte(tables)
        v2_columns = (
            {row[1] for row in conn.execute("PRAGMA table_info(session_v2)")}
            if "session_v2" in tables
            else set()
        )
        sessions = _session_source(
            tables,
            idle_column="time_idle" in v2_columns,
            directory_column="directory" in v2_columns,
        )

        row = conn.execute(
            "SELECT COUNT(*),"
            " COALESCE(SUM(CASE WHEN parent_id IS NOT NULL THEN 1 ELSE 0 END), 0),"
            " COALESCE(SUM(cost), 0)"
            f" FROM {sessions}"
        ).fetchone()
        out.total_sessions, out.subagent_sessions, out.total_cost = row

        today_day = datetime.now().astimezone().strftime("%Y-%m-%d")
        month_day = datetime.fromtimestamp(month / 1000).strftime("%Y-%m-%d")
        week_day = (datetime.now().astimezone() - timedelta(days=6)).strftime("%Y-%m-%d")

        days: dict[str, int] = {}
        dates: set[str] = set()
        last_agent_model: dict[str, tuple[int, str]] = {}
        last_project_model: dict[tuple[str, str | None], tuple[int, str]] = {}

        # One pass feeds every message-derived number: all-time and monthly
        # totals, the per-model split, per agent, per folder and the 7-day
        # chart. It used to be a dozen scans of a 300 MB table -- ~20 s of CPU
        # and 500 MB RSS every minute from the Omarchy timer, which is exactly
        # the background load that makes a 7 GB machine feel slow.
        grouped = conn.execute(
            f"{messages} SELECT COALESCE(json_extract(m.data,'$.agent'),'(none)'),"
            " session.directory, m.model,"
            " date(m.time_created / 1000, 'unixepoch', 'localtime'),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.input')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.output')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.reasoning')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.cache.read')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.cache.write')),0),"
            " COUNT(*), COALESCE(MAX(m.time_created),0)"
            f" FROM src m LEFT JOIN {sessions} ON session.id = m.session_id"
            f" WHERE {_ASSISTANT} GROUP BY 1,2,3,4"
        )
        for agent, directory, model, day, i, o, r, cr, cw, count, last_ts in grouped:
            tokens = (i or 0) + (o or 0) + (r or 0) + (cr or 0) + (cw or 0)
            out.total_tokens += tokens
            out.total_prompts += count
            if day:
                dates.add(day)
                if day >= month_day:
                    out.month_tokens += tokens
                if day >= week_day:
                    days[day] = days.get(day, 0) + tokens
                if day == today_day:
                    out.today_tokens += tokens
                    out.today_prompts += count
                    if model and "/" in model:
                        out.today_by_model[model] = out.today_by_model.get(model, 0) + tokens
            if model and "/" in model:
                bucket = out.by_model.setdefault(model, ModelBucket())
                bucket.input_tokens += i or 0
                bucket.output_tokens += o or 0
                bucket.reasoning += r or 0
                bucket.cache_read += cr or 0
                bucket.cache_write += cw or 0

            entry = out.by_agent.get(agent) or AgentUsage(name=agent)
            entry.tokens += tokens
            entry.prompts += count
            if day == today_day:
                entry.today_tokens += tokens
                entry.today_prompts += count
            if model and "/" in model:
                entry.models[model] = entry.models.get(model, 0) + tokens
            if model and last_ts >= last_agent_model.get(agent, (0, ""))[0]:
                last_agent_model[agent] = (last_ts, model)
            out.by_agent[agent] = entry

            key = (agent, directory)
            project = out.by_project.get(key) or ProjectUsage(
                agent=agent, project=Path(directory).name if directory else None
            )
            project.tokens += tokens
            project.prompts += count
            if day == today_day:
                project.today_tokens += tokens
            if model and last_ts >= last_project_model.get(key, (0, ""))[0]:
                last_project_model[key] = (last_ts, model)
                project.model = model
            out.by_project[key] = project

        out.active_dates = sorted(dates)
        out.recent_days = [
            {
                "date": (datetime.now().astimezone() - timedelta(days=offset)).strftime("%Y-%m-%d"),
                "messageCount": days.get(
                    (datetime.now().astimezone() - timedelta(days=offset)).strftime("%Y-%m-%d"), 0
                ),
            }
            for offset in range(6, -1, -1)
        ]

        # Drop models that never actually spent anything: they are rows the
        # panel would draw as an empty bar.
        out.by_model = {
            model: bucket
            for model, bucket in out.by_model.items()
            if bucket.input_tokens
            or bucket.output_tokens
            or bucket.reasoning
            or bucket.cache_read
            or bucket.cache_write
        }

        # Sessions that exchanged messages since midnight, so the "today"
        # header counts work, not merely open tabs.
        out.today_sessions = int(
            conn.execute(
                f"{messages} SELECT COUNT(DISTINCT session_id) FROM src WHERE time_created >= ?",
                (today,),
            ).fetchone()[0]
        )

        # `session` knows which runs were subagent runs and which are live;
        # the message pass above knows what each agent spent.
        for agent, sub, live, agent_sessions, cost in conn.execute(
            "SELECT COALESCE(agent,'(none)'),"
            " COALESCE(SUM(CASE WHEN parent_id IS NOT NULL THEN 1 ELSE 0 END),0),"
            f" COALESCE(SUM(CASE WHEN time_updated >= {active_cutoff}"
            " AND (time_idle IS NULL OR time_idle < time_updated) THEN 1 ELSE 0 END),0),"
            " COUNT(*), COALESCE(SUM(cost),0)"
            f" FROM {sessions} GROUP BY agent"
        ):
            entry = out.by_agent.get(agent) or AgentUsage(name=agent)
            entry.subagent_sessions += sub or 0
            entry.active_sessions += live or 0
            entry.sessions += agent_sessions or 0
            entry.cost += cost or 0.0
            out.by_agent[agent] = entry

        # Where each agent is working: the folder of its newest session.
        for agent, directory in conn.execute(
            "SELECT agent, directory FROM ("
            " SELECT agent, directory,"
            " ROW_NUMBER() OVER (PARTITION BY agent ORDER BY time_updated DESC) AS rank"
            f" FROM {sessions}"
            ") WHERE rank = 1"
        ):
            if not directory:
                continue
            entry = out.by_agent.get(agent)
            if entry is not None:
                entry.project = Path(directory).name

        for agent, directory, live, session_count, cost in conn.execute(
            "SELECT COALESCE(agent,'(none)'), directory,"
            f" COALESCE(SUM(CASE WHEN time_updated >= {active_cutoff}"
            " AND (time_idle IS NULL OR time_idle < time_updated) THEN 1 ELSE 0 END),0),"
            " COUNT(*), COALESCE(SUM(cost),0)"
            f" FROM {sessions} GROUP BY 1,2"
        ):
            key = (agent, directory)
            project = out.by_project.get(key) or ProjectUsage(
                agent=agent, project=Path(directory).name if directory else None
            )
            project.active_sessions += live or 0
            project.sessions += session_count or 0
            project.cost += cost or 0.0
            out.by_project[key] = project

        for entry in out.by_agent.values():
            if entry.models:
                # `models` stays heaviest first; the single `model` is the last
                # one used, falling back to the heaviest when no timestamp
                # resolves.
                ordered = sorted(entry.models.items(), key=lambda kv: -kv[1])
                last = last_agent_model.get(entry.name, (0, ""))[1]
                entry.model = last if last in entry.models else ordered[0][0]
                entry.models = dict(ordered)
            entry.variant = _model_variant(entry.model)


def default_db_path() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    return Path(data_home) / "opencode" / "opencode.db"


# Token accounting lives on messages, not on `session`. The session table only
# carries a running total stamped with the session's *creation* time, which
# makes a session that starts at 23:31 and runs past midnight report nothing at
# all for the new day. Every message has its own timestamp and its own token
# split, so attributing per message is both exact and cheap. The two agree
# exactly in total: summing the message rows reproduces the session totals.
_MESSAGE_TOKEN_SUM = (
    "COALESCE(json_extract(m.data,'$.tokens.input'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.output'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.reasoning'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.cache.read'),0)"
    " + COALESCE(json_extract(m.data,'$.tokens.cache.write'),0)"
)
# opencode v2 moved turns to `session_message` and made the model a nested
# object. Legacy `message` rows keep providerID/modelID at the top level.
_MESSAGE_MODEL_V2 = (
    "CASE WHEN json_type(data,'$.model') = 'object'"
    " THEN json_extract(data,'$.model.providerID') || '/' || json_extract(data,'$.model.id')"
    " ELSE json_extract(data,'$.providerID') || '/' || json_extract(data,'$.modelID')"
    " END"
)
_MESSAGE_MODEL_LEGACY = "json_extract(data,'$.providerID') || '/' || json_extract(data,'$.modelID')"
# Both schemas are projected onto this shape so every aggregate stays SQL and
# only has to know one dialect.
_MESSAGE_COLUMNS = "id, session_id, time_created, data, type, model"
# Only assistant turns consume tokens; user rows carry zeroes. v2 records the
# role in a dedicated `type` column rather than inside the JSON payload.
_ASSISTANT = "m.type = 'assistant'"


def _message_cte(tables: set[str]) -> str:
    """Normalize `session_message` (v2) and `message` (legacy) into one source.

    A v2 build still keeps the legacy table for history opencode copied but
    never deleted. The same id can appear in both, so only legacy rows that v2
    does not own are added: counting a duplicated id twice would inflate every
    total.
    """
    v2 = (
        f"SELECT id, session_id, time_created, data, type, {_MESSAGE_MODEL_V2} FROM session_message"
    )
    legacy = (
        "SELECT id, session_id, time_created, data, json_extract(data,'$.role'),"
        f" {_MESSAGE_MODEL_LEGACY} FROM message"
    )
    if "session_message" in tables:
        branches = [v2]
        if "message" in tables:
            branches.append(f"{legacy} WHERE id NOT IN (SELECT id FROM session_message)")
    else:
        branches = [legacy]
    return f"WITH src({_MESSAGE_COLUMNS}) AS ({' UNION ALL '.join(branches)}) "


def _session_source(
    tables: set[str], idle_column: bool = False, directory_column: bool = False
) -> str:
    """The session table, with legacy rows added when v2 has taken over.

    v2 sessions live in `session_v2`; `session` keeps the pre-v2 rows. Both
    carry the same four facts the report needs.
    """
    columns = "id, agent, cost, parent_id, time_updated"
    # Old shapes may lack these columns entirely (v1 never had idle; older v2
    # builds may predate directory). NULL keeps every reader valid.
    directory = "directory" if directory_column else "NULL AS directory"
    idle = "time_idle" if idle_column else "NULL AS time_idle"
    if "session_v2" not in tables:
        return f"(SELECT {columns}, {directory}, NULL AS time_idle FROM session) AS session"
    v2 = f"SELECT {columns}, {directory}, {idle} FROM session_v2"
    if "session" not in tables:
        return f"({v2}) AS session"
    return (
        f"({v2} UNION ALL SELECT {columns}, {directory}, NULL AS time_idle FROM session"
        " WHERE id NOT IN (SELECT id FROM session_v2)) AS session"
    )


def _epoch_ms(days_ago: int = 0) -> int:
    """Start of the day boundary, in *local* time.

    The panel buckets by the user's calendar day, and so does Omarchy's own
    collector (datetime.now().date()). Using UTC here would file a morning
    session under the previous day for anyone west of Greenwich, which is
    exactly where this is being read.
    """
    # Naive local time on purpose: see the docstring.
    when = datetime.now().astimezone().replace(tzinfo=None) - timedelta(days=days_ago)
    start_of_day = when.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(start_of_day.timestamp() * 1000)


def _model_id(raw: str | None) -> str:
    """`model` is a JSON blob like {"id":"big-pickle","providerID":"opencode"}.

    Fall back to a tolerant read for a schema that stores a bare string.
    """
    if not raw:
        return "unknown"
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        parsed = None
    if isinstance(parsed, dict):
        model_id = str(parsed.get("id") or "unknown")
        provider = str(parsed.get("providerID") or "")
        return f"{provider}/{model_id}" if provider else model_id
    return str(raw).rstrip("/").split("/")[-1] or "unknown"


def _model_variant(raw: str | None) -> str | None:
    try:
        parsed = json.loads(raw or "")
    except (ValueError, TypeError):
        return None
    return parsed.get("variant") if isinstance(parsed, dict) else None


class OpenCodeTelemetry:
    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path) if db_path else default_db_path()

    def _connect(self) -> sqlite3.Connection:
        # mode=ro plus query_only guarantees a read can never block opencode's
        # writer or leave a WAL/journal file behind.
        uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=2)
        conn.execute("PRAGMA query_only = ON")
        # 16 MB of page cache is enough for the grouped scan and keeps the
        # process around 220 MB instead of 500 MB. The collector runs every
        # minute on a small laptop; a spike there is felt as lag.
        conn.execute("PRAGMA cache_size = -16000")
        return conn

    @staticmethod
    def _tables(conn: sqlite3.Connection) -> set[str]:
        return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _missing_columns(self, conn: sqlite3.Connection) -> set[str]:
        """What this opencode build lacks for us to read it at all.

        A message table is not optional: token accounting, the per-day chart
        and the per-agent model split all come from it, because a session row
        only carries a total stamped with the session's start. v2 renamed that
        table to `session_message` and the session table to `session_v2`; a
        build with either pair is readable. Anything else gets the plain
        "schema changed" report instead of a raw "no such table" from
        whichever query happened to run first.
        """
        tables = self._tables(conn)
        if "session_message" not in tables and "message" not in tables:
            return {"message table"}
        session_table = (
            "session_v2" if "session_v2" in tables else "session" if "session" in tables else None
        )
        if session_table is None:
            return {"session table"}
        have = {row[1] for row in conn.execute(f"PRAGMA table_info({session_table})")}
        return _SESSION_COLUMNS - have

    def read(self) -> Telemetry:
        telemetry = Telemetry()
        if not self.db_path.is_file():
            telemetry.reason = f"no opencode database at {self.db_path}"
            return telemetry

        try:
            conn = self._connect()
        except sqlite3.Error as error:
            telemetry.reason = f"cannot open opencode database: {error}"
            return telemetry

        try:
            missing = self._missing_columns(conn)
            if missing:
                # Degrade rather than raise: a future opencode schema should
                # cost us the report, not crash the command.
                telemetry.reason = f"opencode schema changed, missing: {', '.join(sorted(missing))}"
                return telemetry
            self._read_into(conn, telemetry)
            telemetry.available = True
        except sqlite3.Error as error:
            telemetry.reason = f"opencode database error: {error}"
        finally:
            conn.close()
        return telemetry

    def _read_into(self, conn: sqlite3.Connection, out: Telemetry) -> None:
        # Session-level facts still come from `session`: it is the only place
        # that knows how many sessions ran and which were subagent runs.
        # Everything measured in *tokens* comes from `message` instead, because
        # only a message knows when its tokens were spent and which model spent
        # them. Reading tokens off `session` attributes a whole session to the
        # day it started, so a session that crosses midnight reports nothing for
        # the new day and a multi-day session dumps its whole total on day one.
        # Cost is the one number still read off `session`, because opencode
        # keeps it as a session-level rollup and the per-agent cost is summed
        # from the same place. Tokens are the opposite case: the session only
        # holds a total, so they come per message.
        today = _epoch_ms()
        month = month_start_ms()
        active_cutoff = int((time.time() - ACTIVE_WINDOW_SECONDS) * 1000)
        tables = self._tables(conn)
        messages = _message_cte(tables)
        v2_columns = (
            {row[1] for row in conn.execute("PRAGMA table_info(session_v2)")}
            if "session_v2" in tables
            else set()
        )
        sessions = _session_source(
            tables,
            idle_column="time_idle" in v2_columns,
            directory_column="directory" in v2_columns,
        )

        row = conn.execute(
            "SELECT COUNT(*),"
            " COALESCE(SUM(CASE WHEN parent_id IS NOT NULL THEN 1 ELSE 0 END), 0),"
            " COALESCE(SUM(cost), 0)"
            f" FROM {sessions}"
        ).fetchone()
        out.total_sessions, out.subagent_sessions, out.total_cost = row

        today_day = datetime.now().astimezone().strftime("%Y-%m-%d")
        month_day = datetime.fromtimestamp(month / 1000).strftime("%Y-%m-%d")
        week_day = (datetime.now().astimezone() - timedelta(days=6)).strftime("%Y-%m-%d")

        days: dict[str, int] = {}
        dates: set[str] = set()
        last_agent_model: dict[str, tuple[int, str]] = {}
        last_project_model: dict[tuple[str, str | None], tuple[int, str]] = {}

        # One pass feeds every message-derived number: all-time and monthly
        # totals, the per-model split, per agent, per folder and the 7-day
        # chart. It used to be a dozen scans of a 300 MB table -- ~20 s of CPU
        # and 500 MB RSS every minute from the Omarchy timer, which is exactly
        # the background load that makes a 7 GB machine feel slow.
        grouped = conn.execute(
            f"{messages} SELECT COALESCE(json_extract(m.data,'$.agent'),'(none)'),"
            " session.directory, m.model,"
            " date(m.time_created / 1000, 'unixepoch', 'localtime'),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.input')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.output')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.reasoning')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.cache.read')),0),"
            " COALESCE(SUM(json_extract(m.data,'$.tokens.cache.write')),0),"
            " COUNT(*), COALESCE(MAX(m.time_created),0)"
            f" FROM src m LEFT JOIN {sessions} ON session.id = m.session_id"
            f" WHERE {_ASSISTANT} GROUP BY 1,2,3,4"
        )
        for agent, directory, model, day, i, o, r, cr, cw, count, last_ts in grouped:
            tokens = (i or 0) + (o or 0) + (r or 0) + (cr or 0) + (cw or 0)
            out.total_tokens += tokens
            out.total_prompts += count
            if day:
                dates.add(day)
                if day >= month_day:
                    out.month_tokens += tokens
                if day >= week_day:
                    days[day] = days.get(day, 0) + tokens
                if day == today_day:
                    out.today_tokens += tokens
                    out.today_prompts += count
                    if model and "/" in model:
                        out.today_by_model[model] = out.today_by_model.get(model, 0) + tokens
            if model and "/" in model:
                bucket = out.by_model.setdefault(model, ModelBucket())
                bucket.input_tokens += i or 0
                bucket.output_tokens += o or 0
                bucket.reasoning += r or 0
                bucket.cache_read += cr or 0
                bucket.cache_write += cw or 0

            entry = out.by_agent.get(agent) or AgentUsage(name=agent)
            entry.tokens += tokens
            entry.prompts += count
            if day == today_day:
                entry.today_tokens += tokens
                entry.today_prompts += count
            if model and "/" in model:
                entry.models[model] = entry.models.get(model, 0) + tokens
            if model and last_ts >= last_agent_model.get(agent, (0, ""))[0]:
                last_agent_model[agent] = (last_ts, model)
            out.by_agent[agent] = entry

            key = (agent, directory)
            project = out.by_project.get(key) or ProjectUsage(
                agent=agent, project=Path(directory).name if directory else None
            )
            project.tokens += tokens
            project.prompts += count
            if day == today_day:
                project.today_tokens += tokens
            if model and last_ts >= last_project_model.get(key, (0, ""))[0]:
                last_project_model[key] = (last_ts, model)
                project.model = model
            out.by_project[key] = project

        out.active_dates = sorted(dates)
        out.recent_days = [
            {
                "date": (datetime.now().astimezone() - timedelta(days=offset)).strftime("%Y-%m-%d"),
                "messageCount": days.get(
                    (datetime.now().astimezone() - timedelta(days=offset)).strftime("%Y-%m-%d"), 0
                ),
            }
            for offset in range(6, -1, -1)
        ]

        # Drop models that never actually spent anything: they are rows the
        # panel would draw as an empty bar.
        out.by_model = {
            model: bucket
            for model, bucket in out.by_model.items()
            if bucket.input_tokens
            or bucket.output_tokens
            or bucket.reasoning
            or bucket.cache_read
            or bucket.cache_write
        }

        # Sessions that exchanged messages since midnight, so the "today"
        # header counts work, not merely open tabs.
        out.today_sessions = int(
            conn.execute(
                f"{messages} SELECT COUNT(DISTINCT session_id) FROM src WHERE time_created >= ?",
                (today,),
            ).fetchone()[0]
        )

        # `session` knows which runs were subagent runs and which are live;
        # the message pass above knows what each agent spent.
        for agent, sub, live, agent_sessions, cost in conn.execute(
            "SELECT COALESCE(agent,'(none)'),"
            " COALESCE(SUM(CASE WHEN parent_id IS NOT NULL THEN 1 ELSE 0 END),0),"
            f" COALESCE(SUM(CASE WHEN time_updated >= {active_cutoff}"
            " AND (time_idle IS NULL OR time_idle < time_updated) THEN 1 ELSE 0 END),0),"
            " COUNT(*), COALESCE(SUM(cost),0)"
            f" FROM {sessions} GROUP BY agent"
        ):
            entry = out.by_agent.get(agent) or AgentUsage(name=agent)
            entry.subagent_sessions += sub or 0
            entry.active_sessions += live or 0
            entry.sessions += agent_sessions or 0
            entry.cost += cost or 0.0
            out.by_agent[agent] = entry

        # Where each agent is working: the folder of its newest session.
        for agent, directory in conn.execute(
            "SELECT agent, directory FROM ("
            " SELECT agent, directory,"
            " ROW_NUMBER() OVER (PARTITION BY agent ORDER BY time_updated DESC) AS rank"
            f" FROM {sessions}"
            ") WHERE rank = 1"
        ):
            if not directory:
                continue
            entry = out.by_agent.get(agent)
            if entry is not None:
                entry.project = Path(directory).name

        for agent, directory, live, session_count, cost in conn.execute(
            "SELECT COALESCE(agent,'(none)'), directory,"
            f" COALESCE(SUM(CASE WHEN time_updated >= {active_cutoff}"
            " AND (time_idle IS NULL OR time_idle < time_updated) THEN 1 ELSE 0 END),0),"
            " COUNT(*), COALESCE(SUM(cost),0)"
            f" FROM {sessions} GROUP BY 1,2"
        ):
            key = (agent, directory)
            project = out.by_project.get(key) or ProjectUsage(
                agent=agent, project=Path(directory).name if directory else None
            )
            project.active_sessions += live or 0
            project.sessions += session_count or 0
            project.cost += cost or 0.0
            out.by_project[key] = project

        for entry in out.by_agent.values():
            if entry.models:
                # `models` stays heaviest first; the single `model` is the last
                # one used, falling back to the heaviest when no timestamp
                # resolves.
                ordered = sorted(entry.models.items(), key=lambda kv: -kv[1])
                last = last_agent_model.get(entry.name, (0, ""))[1]
                entry.model = last if last in entry.models else ordered[0][0]
                entry.models = dict(ordered)
            entry.variant = _model_variant(entry.model)

    @staticmethod
    def _count_prompts(conn: sqlite3.Connection, source: str, since: int | None = None) -> int:
        """Assistant messages are opencode's unit of work. Reading the JSON
        payload is the one query that scales with history; the caller caches
        its result by database mtime. `source` is the normalized message CTE,
        so the count means the same on both schemas."""
        sql = f"{source} SELECT COUNT(*) FROM src WHERE type = 'assistant'"
        params: tuple = ()
        if since is not None:
            sql += " AND time_created >= ?"
            params = (since,)
        try:
            return int(conn.execute(sql, params).fetchone()[0])
        except sqlite3.Error:
            return 0
