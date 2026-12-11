"""Agent-side CLI for the Lemoria platform.

Memory lives in Lemoria (the platform) and is reached over MCP. This command
only manages the OpenCode agent definitions, their models and the usage
telemetry, so it never opens a database connection.
"""

from pathlib import Path

import click

from .agents import AgentSync, install_bundled
from .config import settings


@click.group()
@click.version_option(package_name="lemoria-agents", prog_name="lemoria")
def cli():
    pass


@cli.group()
def agent():
    """Manage agents."""


@agent.command("list")
@click.option("--dir", "agents_dir", default=None, help="Override the agents directory")
def list_cmd(agents_dir: str | None):
    """List the agents defined in .opencode/agents/*.md."""
    syncer = _syncer(agents_dir)
    definitions = syncer.discover()
    if not definitions:
        click.echo(f"No agents found in {syncer.agents_dir}")
        return
    click.echo(f"{'agent':22} {'role':26} model")
    for definition in definitions:
        click.echo(
            f"{definition.name:22} {definition.role or '-':26} {definition.model or 'inherited'}"
        )


def _syncer(agents_dir: str | None) -> AgentSync:
    directory = Path(agents_dir).expanduser() if agents_dir else settings.opencode_agents_dir
    return AgentSync(directory)


@agent.command("sync")
@click.option("--dir", "agents_dir", default=None, help="Override the agents directory")
def sync_cmd(agents_dir: str | None):
    """Validate the markdown definitions. The files are the source of truth."""
    syncer = _syncer(agents_dir)
    if not syncer.agents_dir.is_dir():
        click.echo(f"Error: no agents directory at {syncer.agents_dir}", err=True)
        raise SystemExit(1)

    report = syncer.sync()
    click.echo(f"validated {len(report['parsed'])} agent(s) in {syncer.agents_dir}")
    for name in report["invalid"]:
        click.echo(f"  ! {name} has unparseable frontmatter", err=True)
    if report["invalid"]:
        raise SystemExit(1)


@agent.command("status")
@click.option("--json", "as_json", is_flag=True, default=False, help="Emit JSON instead of a table")
def status_cmd(as_json: bool):
    """Show each agent's model, live sessions and token usage.

    The Omarchy panel models a provider, not a subagent, so this is where the
    per-agent breakdown lives.
    """
    import json as _json

    from .opencode_telemetry import OpenCodeTelemetry

    definitions = {d.name: d for d in AgentSync(settings.opencode_agents_dir).discover()}
    telemetry = OpenCodeTelemetry().read()
    session_model = None
    root = telemetry.by_agent.get("lemoria") or telemetry.by_agent.get("orchestrator")
    if root:
        session_model = root.model

    if as_json:
        payload = {
            "telemetryAvailable": telemetry.available,
            "telemetryReason": telemetry.reason,
            "sessionModel": session_model,
            "agents": [
                {
                    "name": name,
                    # False for opencode's own builtins: they show up in
                    # telemetry but have no .md, so there is nothing to pin.
                    "managed": definition is not None,
                    "role": definition.role if definition else None,
                    "mode": definition.mode if definition else None,
                    "model": definition.model if definition else None,
                    "variant": definition.variant if definition else None,
                    "inheritsFrom": None
                    if (definition is None or definition.model)
                    else session_model,
                    "sessions": usage.sessions if usage else 0,
                    "subagentSessions": usage.subagent_sessions if usage else 0,
                    "activeSessions": usage.active_sessions if usage else 0,
                    "tokens": usage.tokens if usage else 0,
                    "cost": usage.cost if usage else 0.0,
                    "observedModel": usage.model if usage else None,
                    "observedVariant": usage.variant if usage else None,
                }
                for name, definition, usage in (
                    (name, definitions.get(name), telemetry.by_agent.get(name))
                    for name in sorted(set(definitions) | set(telemetry.by_agent))
                )
            ],
        }
        click.echo(_json.dumps(payload, indent=2))
        return

    def human(value: int) -> str:
        for unit, size in (("G", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)):
            if abs(value) >= size:
                return f"{value / size:.1f}{unit}"
        return str(value)

    def short(model: str | None) -> str:
        return (model or "?").rstrip("/").split("/")[-1]

    header = f"{'agent':22} {'source':8} {'model':16} {'variant':8} {'sess':>5} {'live':>5} {'tokens':>9}"
    click.echo(header)
    click.echo("-" * len(header))

    # Agents with a .md are the ones this repo manages and can pin a model on.
    # opencode's own builtins follow: they appear in telemetry but have no file
    # to configure.
    managed = sorted(definitions)
    builtins = sorted(set(telemetry.by_agent) - set(definitions))

    def render(name: str, is_managed: bool) -> None:
        definition, usage = definitions.get(name), telemetry.by_agent.get(name)
        if definition and definition.model:
            model, source = short(definition.model), "pinned"
            variant = definition.variant or "default"
        else:
            model, source = short(session_model) or "?", "inherits"
            variant = (usage.variant if usage else None) or "default"
        if not is_managed:
            source = "builtin"
        live = usage.active_sessions if usage else 0
        click.echo(
            f"{name:22} {source:8} {model:16} {variant:8} "
            f"{(usage.sessions if usage else 0):>5} "
            f"{str(live) + ('*' if live else ''):>5} "
            f"{human(usage.tokens if usage else 0):>9}"
        )

    for name in managed:
        render(name, True)
    if managed and builtins:
        click.echo("-" * len(header))
    for name in builtins:
        render(name, False)

    if not telemetry.available:
        click.echo(f"\n! opencode telemetry unavailable: {telemetry.reason}", err=True)
    click.echo("\ninherits = no model in frontmatter, so opencode uses the calling agent's")
    click.echo("builtin   = opencode's own agent, no .md to pin a model on")
    click.echo("*         = session updated in the last 5 minutes")


@agent.command("model")
@click.argument("name")
@click.argument("model", required=False)
@click.option("--variant", "-v", default=None, help="Reasoning effort variant, e.g. high or low")
@click.option("--effort", "-e", default=None, help="Reasoning effort alias for --variant")
@click.option(
    "--clear", is_flag=True, default=False, help="Remove the pin and inherit the caller's model"
)
def model_cmd(name: str, model: str | None, variant: str | None, effort: str | None, clear: bool):
    """Show or set the model an agent runs on.

    With no MODEL, prints the current one. Passing MODEL writes it into the
    agent's markdown. Use --clear to remove the pin and restore inheritance
    from the invoking agent.
    """
    selected_effort = _selected_effort(variant, effort)
    if clear and model:
        raise click.UsageError("--clear and MODEL are mutually exclusive")
    if clear:
        model, selected_effort = None, None
    syncer = _syncer(None)
    path = syncer.agents_dir / f"{name}.md"
    if not path.is_file():
        click.echo(f"Error: no agent file at {path}", err=True)
        raise SystemExit(1)

    # `clear` also normalises both to None, so it must not fall through to the
    # read branch below.
    if model is None and selected_effort is None and not clear:
        current = next((d for d in syncer.discover() if d.name == name), None)
        if current is None:
            click.echo(f"Error: cannot parse {path}", err=True)
            raise SystemExit(1)
        if current.model:
            click.echo(f"{name}: model={current.model} variant={current.variant or 'default'}")
        else:
            click.echo(f"{name}: inherited (no model in frontmatter)")
        return

    try:
        definition = syncer.set_model(name, model, selected_effort)
        syncer.sync()
    except (ValueError, FileNotFoundError) as error:
        click.echo(f"Error: {error}", err=True)
        raise SystemExit(1)

    if definition.model:
        click.echo(f"{name}: model={definition.model} variant={definition.variant or 'default'}")
    else:
        click.echo(f"{name}: no model pinned; opencode will inherit the caller's")
    click.echo(f"  updated {definition.path}")


def _selected_effort(variant: str | None, effort: str | None) -> str | None:
    """Resolve the old --variant flag and the user-facing --effort alias."""
    if variant and effort and variant != effort:
        raise click.UsageError("--variant and --effort disagree")
    return effort or variant


@agent.command("effort")
@click.argument("name")
@click.argument("effort", required=False)
@click.option(
    "--clear", is_flag=True, default=False, help="Remove effort while keeping the pinned model"
)
def effort_cmd(name: str, effort: str | None, clear: bool):
    """Show, set or clear an agent's reasoning effort.

    Effort is stored as opencode's model variant in the agent markdown
    frontmatter. The accepted values are whatever the selected provider/model
    supports; Lemoria does not invent a fixed enum.
    """
    if clear and effort:
        raise click.UsageError("--clear and EFFORT are mutually exclusive")
    syncer = _syncer(None)
    current = next((d for d in syncer.discover() if d.name == name), None)
    if current is None:
        click.echo(
            f"Error: no parseable agent file at {syncer.agents_dir / (name + '.md')}", err=True
        )
        raise SystemExit(1)
    if effort is None and not clear:
        click.echo(f"{name}: effort={current.variant or 'default'}")
        return
    try:
        definition = syncer.set_effort(name, None if clear else effort)
        syncer.sync()
    except (ValueError, FileNotFoundError) as error:
        click.echo(f"Error: {error}", err=True)
        raise SystemExit(1)
    click.echo(
        f"{name}: model={definition.model or 'inherited'} effort={definition.variant or 'default'}"
    )
    click.echo(f"  updated {definition.path}")


@cli.command("install-agents")
@click.option(
    "--dir",
    "target_dir",
    default=None,
    type=click.Path(path_type=Path),
    help="OpenCode config directory (default: ~/.config/opencode)",
)
@click.option("--dry-run", is_flag=True, default=False, help="Report what would be copied")
def install_agents_cmd(target_dir: Path | None, dry_run: bool):
    """Copy the packaged agent and skill definitions into OpenCode's config.

    The wheel carries the definitions; this command deploys them without
    needing a checkout. Re-running it after an upgrade overwrites the old
    files, so there is nothing stale left behind.
    """
    target = target_dir.expanduser() if target_dir else Path.home() / ".config" / "opencode"
    try:
        report = install_bundled(target, dry_run=dry_run)
    except FileNotFoundError as error:
        click.echo(f"Error: {error}", err=True)
        raise SystemExit(1) from error

    verb = "would install" if dry_run else "installed"
    removed = report["removed"]
    extra = ""
    if not dry_run and (removed["agents"] or removed["skills"]):
        extra = (
            f" (removed {len(removed['agents'])} agent(s) and "
            f"{len(removed['skills'])} skill(s) from a previous version)"
        )
    click.echo(
        f"{verb} {len(report['agents'])} agent(s) and {len(report['skills'])} "
        f"skill(s) in {target}{extra}"
    )


@cli.command("doctor")
@click.option(
    "--dir",
    "target_dir",
    default=None,
    type=click.Path(path_type=Path),
    help="OpenCode config directory (default: ~/.config/opencode)",
)
@click.option("--online", is_flag=True, default=False, help="Also call the Lemoria MCP")
@click.option("--json", "as_json", is_flag=True, default=False, help="Emit JSON")
@click.option("--quiet", is_flag=True, default=False, help="Only print what is not ok (for timers)")
def doctor_cmd(target_dir: Path | None, online: bool, as_json: bool, quiet: bool):
    """Check the install: agent, skills, config, telemetry and memory.

    Exit code is 1 only when something is actually broken. Memory is optional,
    so a project without the MCP is reported as a note, not a failure.
    """
    import json as _json

    from . import doctor

    target = target_dir.expanduser() if target_dir else doctor.default_config_dir()
    report = doctor.run(target, online=online)
    if as_json:
        click.echo(_json.dumps(report.as_dict(), indent=2))
    else:
        symbols = {doctor.OK: "ok  ", doctor.WARN: "warn", doctor.FAIL: "FAIL", doctor.INFO: "note"}
        for check in report.checks:
            if quiet and check.status == doctor.OK:
                continue
            click.echo(f"  {symbols[check.status]}  {check.name:<14} {check.detail}")
            if check.hint and check.status != doctor.OK:
                click.echo(f"          → {check.hint}")
    if not report.ok:
        raise SystemExit(1)


@cli.command("uninstall")
@click.option(
    "--dir",
    "target_dir",
    default=None,
    type=click.Path(path_type=Path),
    help="OpenCode config directory (default: ~/.config/opencode)",
)
@click.option(
    "--panel", is_flag=True, default=False, help="Also remove the Omarchy panel and timer"
)
@click.option("--purge", is_flag=True, default=False, help="Also delete the API key and project id")
@click.option("--dry-run", is_flag=True, default=False, help="Report what would be removed")
@click.option("--yes", is_flag=True, default=False, help="Do not ask for confirmation")
def uninstall_cmd(target_dir: Path | None, panel: bool, purge: bool, dry_run: bool, yes: bool):
    """Remove the agent, the skills and the MCP block this install added.

    Only what Lemoria installed is touched: the agents and skills come from the
    install manifest, so a skill from another package survives.
    """
    from .uninstall import config_path, remove_key_files, remove_mcp_block

    target = target_dir.expanduser() if target_dir else Path.home() / ".config" / "opencode"
    from .agents import remove_installed

    removed = remove_installed(target, dry_run=True)
    config = config_path(target)
    total = len(removed["agents"]) + len(removed["skills"])
    if total == 0 and config is None:
        click.echo("Nothing to remove: no install manifest and no config found")
        return

    for kind in ("agents", "skills"):
        for name in removed[kind]:
            click.echo(f"  - {name} ({kind})")
    if config is not None:
        click.echo(f"  - mcp.lemoria en {config}")
    if panel:
        click.echo("  - panel y timer de Omarchy")
    if purge:
        click.echo("  - API key y project id")

    if dry_run:
        click.echo("(dry run: nothing was removed)")
        return
    if not yes and not click.confirm("Remove these?", default=False):
        raise SystemExit(1)

    result = remove_installed(target)
    if config is not None and remove_mcp_block(config):
        click.echo(f"Removed mcp.lemoria from {config}")
    if panel:
        omarchy_uninstall.callback(keep_record=False)
    if purge:
        for path in remove_key_files():
            click.echo(f"Removed {path}")
    click.echo(
        f"Removed {len(result['agents'])} agent(s) and {len(result['skills'])} skill(s) "
        f"from {target}"
    )


@cli.group()
def notify():
    """Play a sound when an agent finishes a turn."""


@notify.command("test")
def notify_test():
    """Play the configured clip once."""
    from . import notify as notify_mod

    path = notify_mod.sound_path()
    if not path.is_file():
        raise click.ClickException(
            f"no sound at {path}: copy one with `lemoria notify set <file.mp3>`"
        )
    if not notify_mod.play(path):
        raise click.ClickException("no audio player found (pw-play, paplay, ffplay or mpv)")
    click.echo(f"Playing {path}")


@notify.command("set")
@click.argument("source", type=click.Path(path_type=Path, exists=True, dir_okay=False))
def notify_set(source: Path):
    """Copy a clip so the service always finds it."""
    from . import notify as notify_mod

    destination = notify_mod.set_sound(source)
    click.echo(f"Sound set: {destination}")


@notify.command("watch")
def notify_watch():
    """Watch opencode for finished turns and play the clip (service mode)."""
    from . import notify as notify_mod

    notify_mod.watch()


@cli.command("configure")
def configure_cmd():
    """Print the Lemoria/opencode model and effort configuration workflow."""
    click.echo("Lemoria opencode configuration")
    click.echo("  list agents       : lemoria agent status")
    click.echo("  show model        : lemoria agent model <agent>")
    click.echo(
        "  set model+effort  : lemoria agent model <agent> <provider/model> --effort <effort>"
    )
    click.echo("  set effort only   : lemoria agent effort <agent> <effort>")
    click.echo("  clear effort      : lemoria agent effort <agent> --clear")
    click.echo("  inherit model     : lemoria agent model <agent> --clear")
    click.echo("Effort values are provider/model-specific; use values supported by opencode.")


def _plural(count: int, word: str) -> str:
    """`1 session`, not `1 sessions`. These counts land on one line."""
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


@cli.command("usage")
@click.option("--json", "as_json", is_flag=True, default=False, help="Emit JSON instead of a table")
def usage_cmd(as_json: bool):
    """Show opencode token usage: all-time total, by model, by agent, last 7 days.

    Everything the Omarchy panel draws, plus the per-agent and cost breakdown
    the panel's contract has no field for. On a machine without Omarchy this
    is the whole view.
    """
    import json as _json

    from .opencode_telemetry import OpenCodeTelemetry

    telemetry = OpenCodeTelemetry().read()
    if not telemetry.available:
        if as_json:
            click.echo(_json.dumps({"available": False, "reason": telemetry.reason}, indent=2))
        else:
            click.echo(f"No telemetry: {telemetry.reason}", err=True)
        # Non-zero: the command was asked for numbers and could not produce
        # any, which is a failure worth catching in a script.
        raise SystemExit(1)

    def human(count: int) -> str:
        """Token counts reach hundreds of millions; digits stop being readable."""
        for unit, size in (("G", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)):
            if count >= size:
                return f"{count / size:.1f}{unit}"
        return str(count)

    def short(model: str | None) -> str:
        """`nvidia/nvidia/nemotron-3.5` is unreadable in a column."""
        return (model or "?").rstrip("/").split("/")[-1]

    if as_json:
        click.echo(
            _json.dumps(
                {
                    "available": True,
                    "total": {
                        "tokens": telemetry.total_tokens,
                        "sessions": telemetry.total_sessions,
                        "prompts": telemetry.total_prompts,
                        "cost": telemetry.total_cost,
                        "activeDays": len(telemetry.active_dates),
                        "firstDay": telemetry.active_dates[0] if telemetry.active_dates else None,
                        "lastDay": telemetry.active_dates[-1] if telemetry.active_dates else None,
                    },
                    "today": {
                        "tokens": telemetry.today_tokens,
                        "sessions": telemetry.today_sessions,
                        "prompts": telemetry.today_prompts,
                    },
                    "byModel": [
                        {
                            "model": model,
                            "tokens": bucket.tokens,
                            "inputTokens": bucket.input_tokens,
                            "outputTokens": bucket.output_tokens,
                            "cacheReadInputTokens": bucket.cache_read,
                            "reasoningTokens": bucket.reasoning,
                        }
                        for model, bucket in sorted(
                            telemetry.by_model.items(),
                            key=lambda kv: -kv[1].tokens,
                        )
                    ],
                    "byAgent": [
                        {
                            "agent": name,
                            "tokens": entry.tokens,
                            "sessions": entry.sessions,
                            "activeSessions": entry.active_sessions,
                            "cost": entry.cost,
                            "model": entry.model,
                        }
                        for name, entry in sorted(
                            telemetry.by_agent.items(), key=lambda kv: -kv[1].tokens
                        )
                    ],
                    "recentDays": telemetry.recent_days,
                },
                indent=2,
            )
        )
        return

    span = ""
    if telemetry.active_dates:
        span = f"  ({telemetry.active_dates[0]} → {telemetry.active_dates[-1]})"
    click.echo(f"\nTotal   {human(telemetry.total_tokens)} tokens{span}")
    click.echo(
        f"        {_plural(telemetry.total_sessions, 'session')}"
        f" · {_plural(telemetry.total_prompts, 'prompt')}"
        f" · ${telemetry.total_cost:.2f}"
        f" · {_plural(len(telemetry.active_dates), 'active day')}"
    )
    click.echo(
        f"Today   {human(telemetry.today_tokens)} tokens"
        f" · {_plural(telemetry.today_sessions, 'session')}"
        f" · {_plural(telemetry.today_prompts, 'prompt')}\n"
    )

    click.echo("By model (all-time)")
    for model, bucket in sorted(
        telemetry.by_model.items(),
        key=lambda kv: -kv[1].tokens,
    ):
        total = bucket.tokens
        click.echo(
            f"  {model:44} {human(total):>9}  in {human(bucket.input_tokens):>8}"
            f"  out {human(bucket.output_tokens):>7}  cache {human(bucket.cache_read):>8}"
        )

    agents = [entry for entry in telemetry.by_agent.values() if entry.tokens]
    if agents:
        click.echo("\nBy agent (all-time) · model: last used")
        for entry in sorted(agents, key=lambda e: -e.tokens):
            live = f"  {entry.active_sessions} live" if entry.active_sessions else ""
            # The model matters as much as the volume: an agent is not pinned to
            # one. Show the last one it used, and note the rest by count.
            count = len(entry.models)
            rest = f"  (+{count - 1} more)" if count > 1 else ""
            model = f"  {short(entry.model)}" if entry.model else ""
            share = ""
            if entry.model and entry.tokens:
                share = f" ({entry.models.get(entry.model, 0) / entry.tokens:.0%})"
            click.echo(
                f"  {entry.name:24} {human(entry.tokens):>9}  {entry.sessions} sessions{live}"
            )
            click.echo(f"  {'':24} {'':>9}  {model}{share}{rest}")
    click.echo("")


@cli.group()
def omarchy():
    """Integrate with the Omarchy desktop shell."""


@cli.command("budget")
@click.argument("limit", required=False)
@click.option("--clear", is_flag=True, default=False, help="Remove the budget")
def budget_cmd(limit: str | None, clear: bool):
    """Set, show or clear the monthly token budget.

    The budget is measured in tokens because opencode reports zero cost for
    every provider reached through a subscription; a dollar ceiling would sit
    at zero and look broken. `lemoria budget 500M` resets on the 1st.
    """
    from .budget import Budget, format_limit, parse_limit
    from .opencode_telemetry import OpenCodeTelemetry

    if clear:
        click.echo(f"Cleared {Budget().save()}")
        return
    if limit:
        try:
            tokens = parse_limit(limit)
        except ValueError as exc:
            raise click.BadParameter(str(exc)) from exc
        target = Budget(monthly_tokens=tokens).save()
        click.echo(f"Monthly budget: {format_limit(tokens)} tokens -> {target}")
        return

    current = Budget.load()
    if current.monthly_tokens is None:
        click.echo("No budget set. `lemoria budget 500M` to set one.")
        return
    state = current.state(OpenCodeTelemetry().read().month_tokens)
    click.echo(
        f"Monthly budget: {format_limit(current.monthly_tokens)} tokens\n"
        f"  spent this month : {state['used']:,} ({state['percent']}%)\n"
        f"  remaining        : {state['remaining']:,}\n"
        f"  status           : {state['status']}"
    )


@omarchy.command("record")
@click.option(
    "--output", "-o", default=None, help="Write here instead of the private Lemoria panel record"
)
@click.option(
    "--print", "print_only", is_flag=True, default=False, help="Print the record, write nothing"
)
def omarchy_record(output: str | None, print_only: bool):
    """Publish opencode usage for the Lemoria-owned Omarchy widget."""
    from . import mcp
    from .budget import Budget
    from .omarchy import (
        build_record,
        current_default_agent,
        current_default_model,
        known_agents,
        stabilize_codex_record,
        validate_record,
    )
    from .opencode_telemetry import OpenCodeTelemetry

    telemetry = OpenCodeTelemetry().read()
    record = build_record(
        telemetry,
        Budget.load(),
        known_agents(),
        current_default_model(),
        mcp.summarize(),
        current_default_agent(),
    )
    problems = validate_record(record)
    if problems:
        for problem in problems:
            click.echo(f"contract problem: {problem}", err=True)
    if print_only:
        import json as _json

        click.echo(_json.dumps(record, indent=2, sort_keys=True))
        return

    from .omarchy import write_record

    destination = write_record(record, Path(output) if output else None)
    click.echo(f"Wrote {destination}")
    codex_changed, codex_message = stabilize_codex_record()
    if codex_changed:
        click.echo(f"  {codex_message}")
    if telemetry.reason:
        click.echo(f"  ! {telemetry.reason}", err=True)
    if record["ready"]:
        budget = record["budget"]
        spent = f"{record['monthTokens']:,} tokens este mes"
        if budget["funded"]:
            spent += f" de {budget['funded']:,} ({budget['percent']}%, {budget['status']})"
        click.echo(
            f"  {record['totalSessions']} sessions, "
            f"{record['totalPrompts']} prompts, "
            f"{record['totalTokens']:,} tokens acumulados, "
            f"${record['totalCost']:.2f}"
        )
        click.echo(f"  {spent}")
    else:
        click.echo("  record is not ready; the Lemoria widget will not show data")


@omarchy.command("stabilize-codex")
def omarchy_stabilize_codex():
    """Sanitize the native Codex usage record after Omarchy rewrites it."""
    from .omarchy import stabilize_codex_record

    changed, message = stabilize_codex_record()
    click.echo(message)
    if not changed and "missing" in message:
        raise click.ClickException(message)


@omarchy.command("install")
@click.option(
    "--interval", default="1min", help="How often the panel should refresh (e.g. 1min, 5min, 1h)"
)
@click.option(
    "--enable/--no-enable",
    default=True,
    help="Enable and start the timer (--no-enable to only write)",
)
def omarchy_install(interval: str, enable: bool):
    """Install the user-level timer that keeps the panel record fresh."""
    from . import mcp
    from .budget import Budget
    from .omarchy import (
        build_record,
        current_default_agent,
        current_default_model,
        install_codex_stabilizer,
        install_doctor_timer,
        install_notify_service,
        install_plugin,
        install_timer,
        known_agents,
        remove_legacy_agents_record,
        stabilize_codex_record,
        write_record,
    )
    from .opencode_telemetry import OpenCodeTelemetry

    if remove_legacy_agents_record():
        click.echo("Removed legacy native-panel record for Lemoria")

    plugin = install_plugin()
    click.echo(f"Wrote {plugin}")

    codex_service, codex_path = install_codex_stabilizer()
    click.echo(f"Wrote {codex_service}")
    click.echo(f"Wrote {codex_path}")

    service, timer = install_timer(interval=interval)
    click.echo(f"Wrote {service}")
    click.echo(f"Wrote {timer}")
    doctor_service, doctor_timer = install_doctor_timer()
    click.echo(f"Wrote {doctor_service}")
    click.echo(f"Wrote {doctor_timer}")
    notify_service = install_notify_service()
    click.echo(f"Wrote {notify_service}")

    # Publish once now so the panel is populated before the first tick.
    destination = write_record(
        build_record(
            OpenCodeTelemetry().read(),
            Budget.load(),
            known_agents(),
            current_default_model(),
            mcp.summarize(),
            current_default_agent(),
        )
    )
    click.echo(f"Wrote {destination}")
    codex_changed, codex_message = stabilize_codex_record()
    if codex_changed:
        click.echo(f"  {codex_message}")

    if not enable:
        click.echo("\nPlugin, record and timer written but not enabled.")
        return

    import shutil as _shutil
    import subprocess

    if not _shutil.which("omarchy"):
        raise click.ClickException(
            "omarchy CLI not found in PATH, so lemoria.usage was installed but not enabled. "
            "Open a shell where omarchy is available and run: "
            "omarchy plugin enable lemoria.usage --after omarchy.agents"
        )

    result = subprocess.run(
        ["omarchy", "plugin", "enable", "lemoria.usage", "--after", "omarchy.agents"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        click.echo("Enabled lemoria.usage in the Omarchy bar")
    else:
        detail = (result.stderr or result.stdout or "").strip()
        message = (
            "Could not enable lemoria.usage automatically. Run:\n"
            "    omarchy plugin enable lemoria.usage --after omarchy.agents"
        )
        if detail:
            message += f"\n\nomarchy output:\n{detail}"
        raise click.ClickException(message)

    if not _shutil.which("systemctl"):
        click.echo("\nsystemctl not found; enable the timer manually.", err=True)
        return
    try:
        # Stop before reloading, always. A daemon-reload under a running timer
        # can leave systemd holding a stale record of when the service last
        # exited, which makes the OnUnitActiveSec elapse compute to zero: the
        # timer then sits in "elapsed" forever, still reporting enabled and
        # never firing again. Stopping first drops that record. It costs
        # nothing when the timer was already stopped.
        subprocess.run(["systemctl", "--user", "stop", "lemoria-usage.timer"], check=False)
        subprocess.run(["systemctl", "--user", "stop", "lemoria-doctor.timer"], check=False)
        subprocess.run(["systemctl", "--user", "stop", "lemoria-notify.service"], check=False)
        subprocess.run(["systemctl", "--user", "stop", "lemoria-codex-stabilize.path"], check=False)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", "lemoria-codex-stabilize.path"], check=True
        )
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", "lemoria-usage.timer"], check=True
        )
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", "lemoria-doctor.timer"], check=True
        )
        subprocess.run(
            ["systemctl", "--user", "enable", "--now", "lemoria-notify.service"], check=True
        )
    except subprocess.CalledProcessError as error:
        click.echo(f"\ncould not enable the timer: {error}", err=True)
        return

    # Verify the timer actually has a next run scheduled, rather than trusting
    # "enabled". A timer can report active with nothing queued, which looks
    # fine until you notice the record stopped updating.
    if not _timer_armed():
        subprocess.run(["systemctl", "--user", "start", "lemoria-usage.service"], check=False)
        if _timer_armed():
            click.echo("\nTimer was installed but not scheduled; re-armed it.")
        else:
            click.echo(
                "\n! The timer is enabled but has no next run scheduled. Try:\n"
                "    systemctl --user stop lemoria-usage.timer\n"
                "    systemctl --user start lemoria-usage.service\n"
                "    systemctl --user start lemoria-usage.timer",
                err=True,
            )
            return

    click.echo("\nTimer enabled. Next runs:")
    subprocess.run(
        ["systemctl", "--user", "list-timers", "lemoria-usage.timer", "--no-pager"],
        check=False,
    )


def _timer_armed() -> bool:
    """Whether systemd has a next elapse queued for the timer.

    SubState is the only reliable signal here. `list-timers` and the
    TimersMonotonic dump both keep reporting a next elapse for a stopped or
    broken timer, because they describe the persisted config rather than the
    live schedule. SubState does not:

      waiting  armed, fires on the next elapse
      dead     not started
      elapsed  the bug this guards against: unit is active, nothing is queued,
               and it never fires again
    """
    import shutil as _shutil
    import subprocess

    if not _shutil.which("systemctl"):
        return False
    out = subprocess.run(
        ["systemctl", "--user", "show", "lemoria-usage.timer", "-p", "SubState", "--value"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return out == "waiting"


@omarchy.command("uninstall")
@click.option(
    "--keep-record",
    is_flag=True,
    default=False,
    help="Leave the record in place (the panel keeps its last tab)",
)
def omarchy_uninstall(keep_record: bool):
    """Remove the user-level timer and the record it published.

    Everything written lives under the user's own home: two systemd units and
    one JSON file. Nothing under /usr/share/omarchy is ever touched, so there
    is nothing for omarchy update to miss.
    """
    import shutil as _shutil
    import subprocess

    from .omarchy import (
        default_record_path,
        default_unit_dir,
        legacy_agents_record_path,
        plugin_destination_dir,
        uninstall_plugin,
    )

    units = [
        default_unit_dir() / "lemoria-usage.service",
        default_unit_dir() / "lemoria-usage.timer",
        default_unit_dir() / "lemoria-codex-stabilize.service",
        default_unit_dir() / "lemoria-codex-stabilize.path",
        default_unit_dir() / "lemoria-doctor.service",
        default_unit_dir() / "lemoria-doctor.timer",
        default_unit_dir() / "lemoria-notify.service",
    ]

    if _shutil.which("systemctl"):
        # Stop first: deleting a unit that systemd still has loaded leaves a
        # timer running from an in-memory copy of the old file.
        subprocess.run(
            ["systemctl", "--user", "disable", "--now", "lemoria-usage.timer"],
            check=False,
            capture_output=True,
        )
        subprocess.run(
            ["systemctl", "--user", "disable", "--now", "lemoria-codex-stabilize.path"],
            check=False,
            capture_output=True,
        )
        subprocess.run(
            ["systemctl", "--user", "disable", "--now", "lemoria-doctor.timer"],
            check=False,
            capture_output=True,
        )
        subprocess.run(
            ["systemctl", "--user", "disable", "--now", "lemoria-notify.service"],
            check=False,
            capture_output=True,
        )
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, capture_output=True)

    for unit in units:
        if unit.exists():
            unit.unlink()
            click.echo(f"Removed {unit}")
        else:
            click.echo(f"Not present: {unit}")

    plugin = plugin_destination_dir()
    if uninstall_plugin():
        click.echo(f"Removed {plugin}")
    else:
        click.echo(f"Not present: {plugin}")

    record = default_record_path()
    legacy = legacy_agents_record_path()
    if keep_record:
        click.echo(f"\nKept the record: {record}")
        click.echo("The Lemoria panel will keep showing its last values until they age out.")
    elif record.exists():
        record.unlink()
        click.echo(f"Removed {record}")
    else:
        click.echo(f"Not present: {record}")

    if legacy.exists():
        legacy.unlink()
        click.echo(f"Removed legacy native-panel record: {legacy}")

    click.echo("\nUninstalled. Reinstall with: lemoria omarchy install")


@omarchy.command("where")
def omarchy_where():
    """Show where the panel reads its records from."""
    from .omarchy import default_record_dir, legacy_agents_record_path

    directory = default_record_dir()
    click.echo(f"lemoria panel records: {directory}")
    click.echo(f"native agents legacy record: {legacy_agents_record_path()}")
    if directory.is_dir():
        for path in sorted(directory.glob("*.json")):
            click.echo(f"  {path.name:16} {path.stat().st_size:>7} bytes")
