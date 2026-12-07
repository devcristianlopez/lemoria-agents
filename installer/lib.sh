#!/usr/bin/env bash
# Lógica del instalador, separada de install.sh para poder testearla.
#
# install.sh es un script lineal que hace prompts, lee de stdin y escribe en
# $HOME: no se puede ejecutar en un test. Acá viven solo las decisiones —qué
# instalador probar, cómo decirle a cada distro qué paquete instalar, cómo
# dejar la config de opencode— que son justamente las partes donde un error
# produce un mensaje falso o un crash. Este archivo no hace nada al ser
# sourced: solo define funciones.
#
# Los tests (tests/test_installer.py) corren estas mismas funciones en un
# subshell con un PATH falso, así que lo que se prueba acá es exactamente lo
# que corre en la máquina del usuario.

# ----- Configuración global de OpenCode -----

# Hasta 0.3.0 el instalador copiaba un plugin TUI (menú Ctrl+P) y un slash
# command de Lemoria. Ninguno de los dos existe ya, pero una instalación que se
# actualiza conserva los archivos: el plugin seguiría cargándose desde cli.json
# y el comando seguiría apareciendo en el prompt. Esta función los retira sin
# tocar otros plugins ni otros comandos del usuario.
#
# El orden importa: primero se limpia cli.json y solo después se borran los
# archivos. Si cli.json no se puede leer o no parsea, se deja todo como está:
# borrar el plugin antes dejaría una entrada apuntando a algo inexistente.
#
# Es idempotente: si no hay nada que limpiar no imprime nada, así una
# instalación nueva no gana ruido.
cleanup_legacy_opencode_ui() {
    local opencode_dir="$1"
    local removed=false
    local cli_state=""
    # true = no hay registro en cli.json que pueda quedar colgado; se puede
    # borrar el plugin y el comando. false = no se toca nada.
    local cli_safe=true

    if [ -f "$opencode_dir/cli.json" ]; then
        cli_state="$(OPENCODE_DIR="$opencode_dir" python3 - <<'PYCLEANUP'
import json
import os
import sys
from pathlib import Path

path = Path(os.environ["OPENCODE_DIR"]) / "cli.json"
try:
    original = path.read_text()
except (OSError, UnicodeDecodeError):
    # No se pudo leer: mejor no tocarlo ni inventar un respaldo vacío.
    print("unreadable", end="")
    sys.exit(0)

try:
    data = json.loads(original or "{}")
except json.JSONDecodeError:
    # No es nuestro archivo para romper: si no parsea, se respalda y se deja
    # exactamente como estaba.
    path.with_suffix(path.suffix + ".bak").write_text(original)
    print("invalid", end="")
    sys.exit(0)

plugins = data.get("plugins") if isinstance(data, dict) else None
if not isinstance(plugins, list):
    print("noop", end="")
    sys.exit(0)

# str() porque una entrada corrupta o no-string no debe romper la limpieza.
kept = [entry for entry in plugins if "lemoria-menu" not in str(entry)]
if len(kept) == len(plugins):
    print("noop", end="")
    sys.exit(0)

path.with_suffix(path.suffix + ".bak").write_text(original)
data["plugins"] = kept
path.write_text(json.dumps(data, indent=2) + "\n")
print("changed", end="")
PYCLEANUP
)" || cli_state="error"

        case "$cli_state" in
            changed) removed=true ;;
            invalid)
                echo "  ! $opencode_dir/cli.json no es JSON válido; se dejó intacto"
                echo "    (respaldo en cli.json.bak)"
                cli_safe=false
                ;;
            error|unreadable)
                echo "  ! No se pudo leer $opencode_dir/cli.json"
                cli_safe=false
                ;;
        esac
    fi

    if $cli_safe; then
        if [ -d "$opencode_dir/plugins/lemoria-menu" ]; then
            if rm -rf "$opencode_dir/plugins/lemoria-menu" 2>/dev/null; then
                removed=true
            else
                echo "  ! No se pudo quitar $opencode_dir/plugins/lemoria-menu" >&2
            fi
        fi

        if [ -f "$opencode_dir/commands/lemoria.md" ]; then
            if rm -f "$opencode_dir/commands/lemoria.md" 2>/dev/null; then
                removed=true
            else
                echo "  ! No se pudo quitar $opencode_dir/commands/lemoria.md" >&2
            fi
        fi
        # rmdir solo borra el directorio si quedó vacío: si el usuario tiene
        # otros comandos propios, se conservan y el directorio también.
        rmdir "$opencode_dir/commands" 2>/dev/null || true
    else
        echo "  ! No se quitan el plugin ni el comando anteriores: cli.json podría"
        echo "    seguir apuntando a un plugin que ya no existiría."
    fi

    if $removed; then
        echo "  Limpiado menú Ctrl+P anterior (si existía)"
    fi
}

# Deja "default_agent": "orchestrator" en el config global SIN pisar el resto
# de la configuración del usuario. En una instalación nueva crea el archivo; en
# una que se actualiza agrega solo la clave que falta. Si el usuario ya eligió
# otro agente por defecto, se respeta y solo se avisa: el instalador no es
# dueño de esa decisión.
ensure_global_default_agent() {
    local opencode_dir="$1"
    local config="$opencode_dir/opencode.json"
    local answer=""
    local state=""
    local current=""

    if [ ! -f "$config" ]; then
        mkdir -p "$opencode_dir"
        cat > "$config" <<- 'EOF'
{
  "$schema": "https://opencode.ai/config.json",
  "default_agent": "orchestrator",
  "skills": ["~/.config/opencode/skills"]
}
EOF
        echo "  Config global creada: $config"
        return 0
    fi

    answer="$(OPENCODE_CONFIG="$config" python3 - <<'PYDEFAULT'
import json
import os
import sys
from pathlib import Path

path = Path(os.environ["OPENCODE_CONFIG"])
try:
    original = path.read_text()
except (OSError, UnicodeDecodeError):
    print("unreadable", end="")
    sys.exit(0)

try:
    data = json.loads(original or "{}")
except json.JSONDecodeError:
    print("invalid", end="")
    sys.exit(0)

if not isinstance(data, dict):
    print("invalid", end="")
    sys.exit(0)

if "default_agent" in data:
    if data["default_agent"] == "orchestrator":
        print("present", end="")
    else:
        print("differs\t" + json.dumps(data["default_agent"]), end="")
    sys.exit(0)

path.with_suffix(path.suffix + ".bak").write_text(original)
data["default_agent"] = "orchestrator"
path.write_text(json.dumps(data, indent=2) + "\n")
print("added", end="")
PYDEFAULT
)" || answer="error"

    # `differs` trae el valor actual después de un tab: se parte en dos.
    if [ -n "$answer" ]; then
        IFS=$'\t' read -r state current <<< "$answer"
    fi

    case "$state" in
        added)
            echo "  Config global ya existe: $config (se agregó \"default_agent\": \"orchestrator\")"
            ;;
        present)
            echo "  Config global ya existe: $config (\"default_agent\" ya era \"orchestrator\")"
            ;;
        differs)
            echo "  Config global ya existe: $config"
            echo "  ! Tenés \"default_agent\": $current — se respeta tu elección"
            echo "    Para usar el flujo de Lemoria, cambialo a \"orchestrator\"."
            ;;
        invalid)
            echo "  Config global ya existe: $config (no es JSON válido, no se modifica)"
            echo "  ! Revisalo a mano: el flujo espera \"default_agent\": \"orchestrator\""
            ;;
        *)
            echo "  Config global ya existe: $config (no se pudo modificar)"
            echo "  ! Revisá que incluya \"default_agent\": \"orchestrator\""
            ;;
    esac
}


# ----- MCP de Lemoria -----

# La memoria no vive en este repo: el agente la alcanza por el MCP `lemoria`,
# que corre local (stdio) y habla con la API. Esta función deja el bloque
# `mcp.lemoria` en la config de opencode sin tocar otros servidores MCP ni
# otras claves. Si ya hay una API key distinta se respeta y solo se avisa:
# pisar una credencial existente rompería el agente sin que se entienda por qué.
#
# El archivo se deja en 0600 porque contiene la key. Es idempotente: correrlo
# dos veces con los mismos valores deja "present" y no reescribe nada.
ensure_lemoria_mcp() {
    local config="$1"
    local api_key="$2"
    local api_url="$3"
    local project_id="$4"
    local answer=""

    answer="$(OPENCODE_CONFIG="$config" LEMORIA_KEY="$api_key" LEMORIA_URL="$api_url" LEMORIA_PROJECT="$project_id" python3 - <<'PYMCP'
import json
import os
import sys
from pathlib import Path

path = Path(os.environ["OPENCODE_CONFIG"])
key = os.environ.get("LEMORIA_KEY", "")
url = os.environ.get("LEMORIA_URL", "https://api.lemoria.org")
project = os.environ.get("LEMORIA_PROJECT", "")

try:
    original = path.read_text()
except FileNotFoundError:
    original = ""
except (OSError, UnicodeDecodeError):
    print("unreadable", end="")
    sys.exit(0)

try:
    data = json.loads(original or "{}")
except json.JSONDecodeError:
    print("invalid", end="")
    sys.exit(0)
if not isinstance(data, dict):
    print("invalid", end="")
    sys.exit(0)

mcp = data.get("mcp", {})
if not isinstance(mcp, dict):
    print("invalid", end="")
    sys.exit(0)
current = mcp.get("lemoria")

environment = {"LEMORIA_API_URL": url}
if key:
    environment["LEMORIA_API_KEY"] = key
if project:
    environment["LEMORIA_PROJECT_ID"] = project

if isinstance(current, dict):
    existing = dict(current.get("environment") or {})
    existing_key = existing.get("LEMORIA_API_KEY", "")
    if existing_key and key and existing_key != key:
        print("differs", end="")
        sys.exit(0)
    if existing_key and not key:
        environment["LEMORIA_API_KEY"] = existing_key
    merged = dict(current)
    merged["type"] = "local"
    merged["command"] = ["lemoria-mcp"]
    merged["enabled"] = True
    merged["environment"] = {**existing, **environment}
    if merged == current:
        print("present", end="")
        sys.exit(0)
    state = "updated"
else:
    merged = {
        "type": "local",
        "command": ["lemoria-mcp"],
        "environment": environment,
        "enabled": True,
    }
    state = "added"

path.parent.mkdir(parents=True, exist_ok=True)
if original:
    path.with_suffix(path.suffix + ".bak").write_text(original)
data["mcp"] = {**mcp, "lemoria": merged}
path.write_text(json.dumps(data, indent=2) + "\n")
try:
    path.chmod(0o600)
except OSError:
    pass
print(state, end="")
PYMCP
)" || answer="error"

    case "$answer" in
        added)   echo "  MCP de Lemoria agregado en $config" ;;
        updated) echo "  MCP de Lemoria actualizado en $config" ;;
        present) echo "  MCP de Lemoria ya estaba configurado en $config" ;;
        differs) echo "  ! $config ya tiene otra LEMORIA_API_KEY — se respeta, no se pisó" ;;
        invalid) echo "  ! $config no es JSON válido: agregá el bloque mcp.lemoria a mano" ;;
        *)       echo "  ! No se pudo escribir el MCP de Lemoria en $config" ;;
    esac
}

# Nombres de paquete para el mismo requisito según la familia de distribución.
# Un comando equivocado en el mensaje de error es peor que no decir nada: en
# Arch el paquete se llama `python-pipx`, no `pipx`, y el módulo venv viene en
# `python`, no en `python3-venv`. Decir "sudo apt install" a un usuario de Arch
# lo manda a un binario que no existe, y el mensaje pasa a ser el problema.
pkg_hint() {
    if command -v pacman >/dev/null 2>&1; then
        printf 'sudo pacman -S %s' "$1"
    elif command -v apt-get >/dev/null 2>&1; then
        printf 'sudo apt install %s' "$2"
    else
        printf 'instalá "%s" (o "%s") con el gestor de paquetes de tu sistema' "$1" "$2"
    fi
}

# uv es el único caso con historia distinta: en Arch es un paquete normal, pero
# fuera de los repos oficiales se instala desde su propia documentación, así que
# no hay un nombre de paquete universal que sobreescribir.
uv_install_hint() {
    if command -v pacman >/dev/null 2>&1; then
        printf 'sudo pacman -S uv'
    else
        printf 'uv no viene en los repos de tu distro; instrucciones en https://docs.astral.sh/uv/getting-started/installation/'
    fi
}

# Read one key out of .env. Deliberately NOT `source .env`: that executes
# whatever is in the file, and an installer should not run code it just
# copied from a repository. Parse the line instead.

# ----- Instalación de Lemoria como comando global -----

install_with_uv() {
    # --editable deja este checkout como fuente de verdad: los cambios en el
    # código se reflejan sin reinstalar, que es lo mismo que hacía el -e de pip.
    # El extra [dev] se escribe como path[extra] (PEP 508) y es lo que trae
    # pytest y ruff; verificado contra uv 0.12.x.
    echo "  uv tool install --editable \"$LEMORIA_DIR[dev]\""
    uv tool install --editable "$LEMORIA_DIR[dev]"
}

install_with_venv() {
    local VENV_DIR="$HOME/.local/share/lemoria/venv"
    echo "  Creando venv en $VENV_DIR ..."
    if ! python3 -m venv "$VENV_DIR"; then
        echo "  ! no se pudo crear el venv"
        return 1
    fi
    echo "  Instalando dependencias en el venv..."
    if ! "$VENV_DIR/bin/pip" install -q -e "$LEMORIA_DIR[dev]"; then
        echo "  ! falló la instalación dentro del venv"
        return 1
    fi
    mkdir -p "$HOME/.local/bin"
    ln -sf "$VENV_DIR/bin/lemoria" "$HOME/.local/bin/lemoria"
    echo "  ✓ comando disponible en ~/.local/bin/lemoria"
}

install_with_pip() {
    # Sin 2>/dev/null a propósito. Tapar el error hace que un pip que falló
    # por PEP 668 sea indistinguible de uno que funcionó, y cuando la cadena
    # entera se cae el usuario no tiene ni el motivo ni la pista de qué
    # instalar. El error va a la consola, que es donde lo está mirando.
    python3 -m pip install --user -q -e "$LEMORIA_DIR[dev]" || \
    python3 -m pip install -q -e "$LEMORIA_DIR[dev]"
}

# Camino 1: uv. Es el primario porque resuelve dependencias y crea el
# aislamiento él solo, sin tocar el intérprete del sistema ni pedir sudo.
#
# Los tres caminos se reciben como parámetros para que los tests puedan poner
# dobles y comprobar cuál se elige. install.sh los llama sin argumentos y
# recibe los de verdad, así que lo que decide esta función es exactamente lo
# que corre el instalador.
choose_installer() {
    local uv_fn="${1:-install_with_uv}"
    local venv_fn="${2:-install_with_venv}"
    local pip_fn="${3:-install_with_pip}"
    local UV_AVAILABLE=false

    if command -v uv >/dev/null 2>&1; then
        UV_AVAILABLE=true
    fi

    # Caminos 2 y 3: venv y pip. El orden va de más limpio a más invasivo, así que
    # el último es el que más puede romperle el sistema al usuario — por eso es
    # también el que menos se explica.
    INSTALLER=""

    if $UV_AVAILABLE; then
        echo "  → uv (primario, $(uv --version 2>/dev/null || echo 'disponible'))"
        if "$uv_fn"; then
            INSTALLER="uv"
            # uv deja el ejecutable en su propio directorio de binarios, que por
            # defecto es ~/.local/bin pero se puede mover con UV_TOOL_BIN_DIR. Sin
            # esto, una instalación por uv que sale con 0 igual terminaba en
            # "comando no encontrado" más abajo.
            UV_BIN_DIR="$(uv tool dir --bin 2>/dev/null || true)"
        else
            echo "  ! uv no pudo instalar Lemoria, pruebo con venv propio"
        fi
    else
        echo "  → uv no está instalado, arranco por venv propio"
    fi

    if [ -z "$INSTALLER" ]; then
        echo "  → venv propio"
        if "$venv_fn"; then
            INSTALLER="venv"
        fi
    fi

    if [ -z "$INSTALLER" ]; then
        echo "  → pip del sistema (último recurso)"
        if "$pip_fn"; then
            INSTALLER="pip"
        fi
    fi

    [ -n "$INSTALLER" ]
}
