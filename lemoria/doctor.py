"""Health checks for an installed Lemoria.

One command that answers "is this actually set up?" without asking the user to
read four files by hand: the config, the agent, the skills, the install
manifest, the telemetry database and the memory key. Every check reports the
same shape, and only a real problem makes the command fail: memory is optional,
so a project without the MCP is a note, not an error.
"""

from __future__ import annotations

import json
import shutil
import stat
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import __version__, mcp
from .agents import _manifest_path, parse_agent

OK = "ok"
WARN = "warn"
FAIL = "fail"
INFO = "info"

KEY_PATH = mcp.KEY_PATH
PROJECT_PATH = mcp.PROJECT_PATH
CONFIG_NAMES = mcp.CONFIG_NAMES


@dataclass
class Check:
    name: str
    status: str
    detail: str
    hint: str = ""

    @property
    def failed(self) -> bool:
        return self.status == FAIL


@dataclass
class Report:
    version: str
    checks: list[Check] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(check.failed for check in self.checks)

    def as_dict(self) -> dict:
        return {
            "version": self.version,
            "ok": self.ok,
            "checks": [asdict(check) for check in self.checks],
        }


def default_config_dir() -> Path:
    return Path.home() / ".config" / "opencode"


def find_project_config(start: Path | None = None) -> Path | None:
    """The nearest opencode config above the working directory.

    Doctor runs inside a project, and that is where memory is configured: the
    global file says who the default agent is, not which MCP this repo uses.
    """
    return mcp.find_project_config(start)


def _load_json(path: Path) -> tuple[dict | None, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        return None, str(error)
    if not isinstance(data, dict):
        return None, "not a JSON object"
    return data, ""


def _key_mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def check_cli() -> Check:
    import sys

    return Check("cli", OK, f"lemoria {__version__} · python {sys.version.split()[0]}")


def check_opencode() -> Check:
    binary = shutil.which("opencode")
    if binary is None:
        return Check("opencode", FAIL, "no encontrado en PATH", "instalá OpenCode o revisá tu PATH")
    try:
        result = subprocess.run(
            ["opencode", "--version"], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Check("opencode", FAIL, f"no se pudo ejecutar: {error}")
    version = (result.stdout or result.stderr).strip().splitlines()[0] if result else "?"
    return Check("opencode", OK, f"{version} en {binary}")


def check_config(config_dir: Path) -> tuple[Check, dict]:
    path = config_dir / "opencode.json"
    if not path.is_file():
        return Check("config", FAIL, f"no existe {path}", "corré ./install.sh"), {}
    data, error = _load_json(path)
    if data is None:
        return Check("config", FAIL, f"{path} no parsea: {error}", "revisá el JSON a mano"), {}
    agent = data.get("default_agent")
    if not agent:
        return (
            Check(
                "config",
                WARN,
                f"{path} sin default_agent",
                'agregá "default_agent": "lemoria" o reinstallá',
            ),
            data,
        )
    return Check("config", OK, f"default_agent = {agent}"), data


def check_agents(config_dir: Path, default_agent: str | None) -> tuple[Check, list[str]]:
    directory = config_dir / "agents"
    files = sorted(directory.glob("*.md")) if directory.is_dir() else []
    if not files:
        return Check("agent", FAIL, f"no hay agentes en {directory}", "corré ./install.sh"), []
    names, broken = [], []
    for path in files:
        definition = parse_agent(path)
        if definition is None:
            broken.append(path.name)
            continue
        names.append(definition.name)
    if broken:
        return (
            Check(
                "agent",
                FAIL,
                f"{len(broken)} definición(es) sin parsear: {', '.join(broken)}",
                "revisá el frontmatter o reinstallá",
            ),
            names,
        )
    if default_agent and default_agent not in names:
        return (
            Check(
                "agent",
                FAIL,
                f"default_agent={default_agent} pero los instalados son {', '.join(names)}",
                "corré lemoria install-agents",
            ),
            names,
        )
    plural = "agente" if len(names) == 1 else "agentes"
    return Check("agent", OK, f"{len(names)} {plural}: {', '.join(names)}"), names


def check_skills(config_dir: Path) -> Check:
    directory = config_dir / "skills"
    skills = (
        sorted(p.parent.name for p in directory.glob("*/SKILL.md")) if directory.is_dir() else []
    )
    if not skills:
        return Check("skills", FAIL, f"no hay skills en {directory}", "corré ./install.sh")
    return Check("skills", OK, f"{len(skills)} instaladas")


def check_manifest(config_dir: Path) -> Check:
    """Names the last install wrote that are not on disk anymore."""
    missing: list[str] = []
    recorded = 0
    for kind in ("agents", "skills"):
        manifest = _manifest_path(kind)
        if not manifest.is_file():
            continue
        for line in manifest.read_text(encoding="utf-8").splitlines():
            name = line.strip()
            if not name:
                continue
            recorded += 1
            if kind == "agents":
                present = (config_dir / "agents" / f"{name}.md").is_file()
            else:
                present = (config_dir / "skills" / name / "SKILL.md").is_file()
            if not present:
                missing.append(name)
    if not recorded:
        return Check("install", INFO, "sin manifiesto: no hay registro de qué se instaló")
    if missing:
        return Check(
            "install",
            WARN,
            f"faltan {len(missing)} de {recorded}: {', '.join(missing[:4])}",
            "corré lemoria install-agents",
        )
    return Check("install", OK, f"{recorded} definiciones instaladas, todas presentes")


def check_telemetry() -> Check:
    from .opencode_telemetry import OpenCodeTelemetry

    telemetry = OpenCodeTelemetry().read()
    if not telemetry.available:
        return Check(
            "telemetry",
            WARN,
            telemetry.reason or "opencode.db no disponible",
            "el panel y lemoria usage quedan vacíos hasta que opencode escriba su base",
        )
    sessions = telemetry.total_sessions
    plural = "sesión" if sessions == 1 else "sesiones"
    return Check("telemetry", OK, f"{sessions} {plural} · {telemetry.total_tokens:,} tokens")


def check_mcp(project_config: Path | None) -> tuple[Check, dict | None]:
    configs = [project_config] if project_config else []
    global_config = default_config_dir() / "opencode.json"
    if global_config.is_file():
        configs.append(global_config)
    for path in configs:
        data, _ = _load_json(path)
        server = ((data or {}).get("mcp") or {}).get("lemoria")
        if server:
            url = server.get("url", "?")
            return Check("memory", OK, f"MCP configurado en {path} ({url})"), server
    return (
        Check(
            "memory",
            INFO,
            "MCP de Lemoria no configurado en este proyecto (la memoria es opcional)",
            "agregalo con la API key cuando quieras memoria",
        ),
        None,
    )


def check_key() -> Check:
    if not KEY_PATH.is_file():
        return Check(
            "key",
            INFO,
            f"sin API key en {KEY_PATH}",
            "la key solo hace falta para la memoria",
        )
    mode = _key_mode(KEY_PATH)
    if mode & (stat.S_IRWXG | stat.S_IRWXO):
        return Check(
            "key",
            WARN,
            f"{KEY_PATH} tiene permisos {oct(mode)[2:]}",
            f"chmod 600 {KEY_PATH}",
        )
    return Check("key", OK, f"{KEY_PATH} · modo {oct(mode)[2:]}")


def _sse_json(body: str) -> dict | None:
    """MCP answers over SSE: the JSON is on the last `data:` line."""
    payload = body
    if body.lstrip().startswith("event:") or "data: " in body:
        lines = [line[6:] for line in body.splitlines() if line.startswith("data: ")]
        if not lines:
            return None
        payload = lines[-1]
    try:
        parsed = json.loads(payload)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def check_online(url: str, timeout: float = 10.0) -> Check:
    """Call the MCP once: initialize and count its tools."""
    if not KEY_PATH.is_file():
        return Check("memory online", INFO, "sin API key: no hay nada que probar")
    key = KEY_PATH.read_text(encoding="utf-8").strip()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {key}",
        # Cloudflare rejects urllib's default user agent with a bare 403.
        "User-Agent": f"lemoria-doctor/{__version__}",
    }
    if PROJECT_PATH.is_file():
        headers["X-Lemoria-Project-Id"] = PROJECT_PATH.read_text(encoding="utf-8").strip()

    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "lemoria-doctor", "version": __version__},
        },
    }
    started = time.monotonic()
    try:
        request = urllib.request.Request(url, data=json.dumps(initialize).encode(), headers=headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            session = response.headers.get("mcp-session-id")
            _sse_json(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as error:
        return Check("memory online", FAIL, f"no responde: {error}", "revisá la key y la conexión")

    if session:
        headers["mcp-session-id"] = session
    try:
        request = urllib.request.Request(
            url,
            data=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).encode(),
            headers=headers,
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            parsed = _sse_json(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as error:
        mcp.write_cache(online=False, url=url, error=str(error))
        return Check("memory online", FAIL, f"initialize ok, tools/list falló: {error}")
    elapsed = time.monotonic() - started
    tools = ((parsed or {}).get("result") or {}).get("tools") or []
    if not tools:
        mcp.write_cache(online=False, url=url, error="no tools returned")
        return Check("memory online", WARN, "conecta pero no devuelve tools")
    mcp.write_cache(online=True, url=url, tools=len(tools))
    return Check("memory online", OK, f"{len(tools)} tools en {elapsed * 1000:.0f} ms")


def online_url(server: dict | None) -> str:
    """Where to check the MCP from a timer that runs outside any project.

    The config wins; then the last URL tried; then the default endpoint. The
    timer runs in $HOME, where no project config exists, and without this the
    twice-a-day check would silently never call anything.
    """
    if server and server.get("url"):
        return str(server["url"])
    cached = mcp.read_cache() or {}
    return str(cached.get("url") or mcp.DEFAULT_URL)


def run(config_dir: Path | None = None, *, online: bool = False, cwd: Path | None = None) -> Report:
    target = config_dir or default_config_dir()
    report = Report(version=__version__)
    report.checks.append(check_cli())
    report.checks.append(check_opencode())
    config_check, config = check_config(target)
    report.checks.append(config_check)
    agents_check, _ = check_agents(target, config.get("default_agent") if config else None)
    report.checks.append(agents_check)
    report.checks.append(check_skills(target))
    report.checks.append(check_manifest(target))
    report.checks.append(check_telemetry())
    project_config = find_project_config(cwd)
    mcp_check, server = check_mcp(project_config)
    report.checks.append(mcp_check)
    report.checks.append(check_key())
    if online:
        report.checks.append(check_online(online_url(server)))
    return report
