#!/usr/bin/env bash
set -euo pipefail

LEMORIA_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$LEMORIA_DIR"

# Las decisiones (qué instalador probar, qué paquete recomendar en cada distro,
# cómo dejar la config de opencode) viven en installer/lib.sh para poder
# testearlas: install.sh es lineal, pide prompts y escribe en $HOME, así que no
# se puede correr dentro de un test. Acá solo se cargan las funciones.
# shellcheck source=installer/lib.sh
source "$LEMORIA_DIR/installer/lib.sh"

echo "========================================"
echo "  Lemoria Agents — Instalación"
echo "========================================"
echo ""

# ----- Verificar requisitos -----
echo "[1/8] Verificando requisitos..."

command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 no encontrado"; exit 1; }
echo "  python3 : $(python3 --version)"

if command -v git >/dev/null 2>&1; then
    echo "  git     : $(git --version)"
else
    echo "  git     : no instalado (el agente lo necesita para commitear)"
fi

GH_AVAILABLE=false
if command -v gh >/dev/null 2>&1; then
    GH_AVAILABLE=true
    echo "  gh      : $(gh --version 2>&1 | head -1)"
else
    echo "  gh      : no instalado (opcional, para PRs y releases)"
fi

echo "  memoria : MCP remoto de Lemoria (sin binario local)"
echo "  OK"

# ----- Elegir modo de instalación -----
echo ""
echo "¿Cómo quieres instalar Lemoria?"
echo ""
echo "  1) Global  — Lemoria disponible en CUALQUIER proyecto que abras con OpenCode"
echo "               (agente y skills en ~/.config/opencode/)"
echo ""
echo "  2) Proyecto — Lemoria solo funciona dentro de esta carpeta"
echo "               (modo portable, .opencode/ local)"
echo ""
read -rp "Selecciona [1/2] (default: 1): " INSTALL_MODE
INSTALL_MODE="${INSTALL_MODE:-1}"
echo ""

# ----- Instalar el comando -----
echo "[2/8] Instalando el comando lemoria..."

# uv → venv → pip, en ese orden. Cada uno de los tres vive en installer/lib.sh:
# son los caminos que se prueban cuando los dos anteriores fallan.
if ! choose_installer; then
    echo ""
    echo "  ERROR: no se pudo instalar Lemoria por ninguno de los tres caminos"
    echo "  (uv → venv → pip). En orden de preferencia:"
    echo ""
    echo "    1) uv (recomendado, no pide sudo ni toca el sistema):"
    echo "         $(uv_install_hint)"
    echo "         uv tool install --editable \"${LEMORIA_DIR}[dev]\""
    echo ""
    echo "    2) venv propio (si preferís no instalar uv):"
    echo "         $(pkg_hint python python3-venv)"
    echo "         python3 -m venv ~/.local/share/lemoria/venv"
    echo "         ~/.local/share/lemoria/venv/bin/pip install -e \"${LEMORIA_DIR}[dev]\""
    echo ""
    echo "    3) pipx (otra variante de aislamiento):"
    echo "         $(pkg_hint python-pipx pipx)"
    echo ""
    echo "    Forzar sobre el intérprete del sistema solo como último recurso:"
    echo "      pip install --break-system-packages -e ."
    echo "      eso desactiva la protección PEP 668 y puede romper otras herramientas."
    exit 1
fi

echo "  ✓ Comando instalado vía: $INSTALLER"

LOCAL_BIN="$HOME/.local/bin"

# El PATH tiene que cubrir los dos destinos posibles: ~/.local/bin para venv y
# pip, y el directorio propio de uv cuando UV_TOOL_BIN_DIR lo apunta a otro
# lado. El resto del script llama a `lemoria agent sync`, así que si el
# ejecutable queda fuera del PATH el instalador se rompe igual.
if [ -n "${UV_BIN_DIR:-}" ] && [ "$UV_BIN_DIR" != "$LOCAL_BIN" ]; then
    export PATH="$PATH:$UV_BIN_DIR"
fi

if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
    SHELL_CONFIG=""
    case "$SHELL" in
        */zsh) SHELL_CONFIG="$HOME/.zshrc" ;;
        */bash) SHELL_CONFIG="$HOME/.bashrc" ;;
    esac
    if [ -n "$SHELL_CONFIG" ]; then
        echo "export PATH=\"\$PATH:$LOCAL_BIN\"" >> "$SHELL_CONFIG"
        echo "  $LOCAL_BIN agregado al PATH en $SHELL_CONFIG"
    fi
fi
export PATH="$PATH:$LOCAL_BIN"

echo "  lemoria: $(command -v lemoria || echo 'recarga tu terminal')"

# ----- Configurar OpenCode -----
OPENCODE_GLOBAL_DIR="$HOME/.config/opencode"

if [ "$INSTALL_MODE" = "1" ]; then
    echo "[3/8] Instalando Lemoria en modo GLOBAL..."

    # Una actualización desde 0.3.0 conserva el plugin del menú Ctrl+P y el
    # antiguo comando de flujo. Se retiran antes de copiar, y es idempotente.
    cleanup_legacy_opencode_ui "$OPENCODE_GLOBAL_DIR"

    mkdir -p "$OPENCODE_GLOBAL_DIR/agents"
    mkdir -p "$OPENCODE_GLOBAL_DIR/skills"

    # El instalador copia, no sincroniza: sin esta lista una actualización deja
    # vivos los agentes y skills de la versión anterior. Se calcula primero lo
    # que se va a instalar y después se retira lo que ya no existe.
    AGENT_NAMES=()
    for agent_path in .opencode/agents/*.md; do
        [ -f "$agent_path" ] || continue
        agent_name="${agent_path##*/}"
        AGENT_NAMES+=("${agent_name%.md}")
    done
    SKILL_NAMES=()
    for skill_path in .opencode/skills/*/; do
        [ -d "$skill_path" ] || continue
        skill_name="${skill_path%/}"
        SKILL_NAMES+=("${skill_name##*/}")
    done

    prune_stale_entries "$(installed_manifest_path agents)" \
        "$OPENCODE_GLOBAL_DIR/agents" agent "${AGENT_NAMES[@]}"
    prune_stale_entries "$(installed_manifest_path skills)" \
        "$OPENCODE_GLOBAL_DIR/skills" skill "${SKILL_NAMES[@]}"

    for skill_dir in .opencode/skills/*/; do
        [ -d "$skill_dir" ] || continue
        skill_name="${skill_dir%/}"
        skill_name="${skill_name##*/}"
        mkdir -p "$OPENCODE_GLOBAL_DIR/skills/$skill_name"
        cp "$skill_dir/SKILL.md" "$OPENCODE_GLOBAL_DIR/skills/$skill_name/"
    done

    cp .opencode/agents/*.md "$OPENCODE_GLOBAL_DIR/agents/"
    write_installed_manifest "$(installed_manifest_path agents)" "${AGENT_NAMES[@]}"
    write_installed_manifest "$(installed_manifest_path skills)" "${SKILL_NAMES[@]}"
    echo "  Agentes copiados a $OPENCODE_GLOBAL_DIR/agents/"
    echo "  Skills copiados a $OPENCODE_GLOBAL_DIR/skills/"
    ensure_global_default_agent "$OPENCODE_GLOBAL_DIR"
    OPENCODE_CONFIG_PATH="$OPENCODE_GLOBAL_DIR/opencode.json"
else
    echo "[3/8] Instalación en modo PROYECTO..."
    # El plugin viejo se instalaba siempre en el directorio global, así que se
    # limpia también acá aunque en este modo los agentes queden locales.
    cleanup_legacy_opencode_ui "$OPENCODE_GLOBAL_DIR"
    if [ ! -f "$LEMORIA_DIR/opencode.jsonc" ]; then
        cat > "$LEMORIA_DIR/opencode.jsonc" <<- 'EOF'
{
  "$schema": "https://opencode.ai/config.json",
  "default_agent": "lemoria",
  "skills": [".opencode/skills"]
}
EOF
        echo "  Config local creado: opencode.jsonc"
    else
        echo "  Config local ya existe: opencode.jsonc (no se modifica)"
        echo '  Asegúrate de que incluya: "default_agent": "lemoria"'
    fi
    echo "  Agentes en .opencode/agents/ y skills en .opencode/skills/"
    OPENCODE_CONFIG_PATH="$LEMORIA_DIR/opencode.jsonc"
fi

# ----- Conectar la memoria (MCP de Lemoria) -----
echo ""
echo "[4/8] Conectando la memoria de Lemoria (MCP)..."
echo ""
echo "  El agente lee y escribe la memoria del proyecto en la plataforma"
echo "  Lemoria a través de su MCP remoto. Necesita una API key (lmk_...)."
echo "  Si no tenés una: https://platform.lemoria.org"
echo ""

MCP_URL="${LEMORIA_MCP_URL:-https://mcp.lemoria.org/mcp}"
API_KEY="${LEMORIA_API_KEY:-}"
PROJECT_ID="${LEMORIA_PROJECT_ID:-}"

if [ -z "$API_KEY" ]; then
    read -rsp "  LEMORIA_API_KEY (enter para saltar): " API_KEY
    echo ""
fi
if [ -z "$PROJECT_ID" ]; then
    read -rp "  LEMORIA_PROJECT_ID (opcional, enter = default de la key): " PROJECT_ID
fi

ensure_lemoria_mcp "$OPENCODE_CONFIG_PATH" "$API_KEY" "$MCP_URL" "$PROJECT_ID"

if [ -z "$API_KEY" ]; then
    echo ""
    echo "  ! Sin API key la memoria queda desactivada."
    echo "    Volvé a correr ./install.sh o editá $OPENCODE_CONFIG_PATH a mano."
fi

# ----- Context7 (documentation MCP) -----
echo ""
echo "[5/8] Context7 — documentación actualizada para librerías..."
echo ""
echo "  Context7 es un MCP server que provee documentación actualizada"
echo "  de React, Next.js, Prisma, Tailwind, etc. directamente al agente."
echo ""
echo "  ¿Quieres instalar Context7?"
echo "  (requiere Node.js — npx — para ejecutarse)"
echo ""
read -rp "  Instalar? [s/N]: " INSTALL_CTX7
if [ "${INSTALL_CTX7:-n}" = "s" ] || [ "${INSTALL_CTX7:-n}" = "S" ]; then
    echo ""
    echo "  Instalando Context7 MCP..."
    if command -v npx >/dev/null 2>&1; then
        npx -y ctx7 setup --opencode --mcp 2>&1 && \
            echo "  ✓ Context7 instalado y configurado" || \
            echo "  ✗ Falló instalación de Context7 (puedes hacerlo después: npx ctx7 setup --opencode --mcp)"
    else
        echo "  npx no encontrado. Salta este paso."
        echo "  Instala Node.js primero, luego: npx ctx7 setup --opencode --mcp"
    fi
else
    echo "  Saltado. Puedes instalar después: npx ctx7 setup --opencode --mcp"
fi

# ----- Integraciones del entorno -----
# What Lemoria can wire up depends on what this machine actually has: the
# Omarchy panel only exists on Omarchy, and telemetry only exists if opencode
# has a database to read. Neither is required to install.
echo ""
echo "[6/8] Detectando tu entorno..."

OMARCHY_AVAILABLE=false
if [ -n "${OMARCHY_PATH:-}" ] || [ -d /usr/share/omarchy ]; then
    OMARCHY_AVAILABLE=true
fi

OPENCODE_DB="${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db"
OPENCODE_AVAILABLE=false
[ -f "$OPENCODE_DB" ] && OPENCODE_AVAILABLE=true

# Los .md son la fuente de verdad: esto valida que todos parseen antes de que
# el usuario abra OpenCode y se encuentre con un agente roto.
echo "  Validando el agente y las skills..."
if lemoria agent sync 2>&1 | sed 's/^/    /'; then
    echo "  ✓ Agentes válidos"
else
    echo "  ! Hay un agente con frontmatter inválido. Revisá con: lemoria agent sync"
fi

PANEL_INSTALLED=false
if $OMARCHY_AVAILABLE; then
    echo ""
    echo "  Detectado Omarchy. Instalar el widget propio de Lemoria"
    echo "  (total en la barra, presupuesto, 7 días y agentes) más un timer"
    echo "  de usuario que refresca su record privado cada minuto."
    echo ""
    # Default yes: on Omarchy the widget is the whole point of this branch, and
    # "no" should be the thing you have to ask for. It only writes user-level
    # files: plugin, private record and timer, reversible with uninstall.
    read -rp "  ¿Instalar el panel? [S/n]: " USE_PANEL
    if [ "${USE_PANEL:-s}" != "n" ] && [ "${USE_PANEL:-N}" != "N" ]; then
        if lemoria omarchy install 2>&1 | sed 's/^/    /'; then
            PANEL_INSTALLED=true
            echo "  ✓ Widget Lemoria para Omarchy conectado (se refresca cada 1 min)"
        else
            echo "  ✗ No se pudo instalar el panel. Reintenta con: lemoria omarchy install"
        fi
    else
        echo "  Saltado. Conéctalo después con: lemoria omarchy install"
    fi
else
    echo "  Omarchy no detectado: no se instala el panel."
    echo "  Todo lo que el panel muestra está disponible en: lemoria usage"
fi

if $OPENCODE_AVAILABLE; then
    echo "  ✓ Telemetría activa (lectura de opencode.db)"
else
    echo "  ! No encontré opencode.db en $OPENCODE_DB"
    echo "    Sin él, 'lemoria usage' y el panel no tienen datos que mostrar."
    echo "    Se activa solo cuando uses opencode: la telemetría no se configura."
fi

# ----- Resumen -----
echo ""
echo "[7/8] Verificando la instalación..."
echo ""
if command -v lemoria >/dev/null 2>&1; then
    lemoria --version 2>&1 | sed 's/^/  /'
fi

echo ""
echo "[8/8] Instalación completada"
echo ""
echo "============================================"
echo "  Lemoria Agents está listo"
echo "============================================"
echo ""
echo "  Comando disponible en cualquier terminal:"
echo ""
echo "    lemoria agent list"
echo "    lemoria usage"
echo "    lemoria --help"
echo ""
if [ "$INSTALL_MODE" = "1" ]; then
echo "  El agente y las skills están disponibles GLOBALMENTE."
echo "  Abre OpenCode en cualquier proyecto y usá:"
echo "    @lemoria"
else
echo "  El agente y las skills están disponibles solo en este proyecto."
echo "  Abre OpenCode desde esta carpeta: opencode ."
fi
echo ""
if [ "$GH_AVAILABLE" = false ]; then
echo "  gh (GitHub CLI) no detectado. El agente usará git manual."
echo "  Para crear PRs y gestionar repos: https://cli.github.com/"
echo ""
fi
echo "  Memoria (MCP de Lemoria):"
if [ -n "$API_KEY" ]; then
echo "    ✓ configurada contra $MCP_URL"
echo "    Probala abriendo OpenCode y pidiendo: \"¿qué sabés de este proyecto?\""
else
echo "    ! incompleta — revisá los avisos de arriba"
fi
echo ""
echo "  Skills disponibles:"
for skill_dir in .opencode/skills/*/; do
    skill_name="${skill_dir%/}"
    echo "    ${skill_name##*/}"
done
echo ""
echo "  Consumo de opencode:"
if $PANEL_INSTALLED; then
echo "    • En el panel de Omarchy (pestaña 'Lemoria')"
echo "    • Texto plano:  lemoria usage"
echo "    • estructurado: lemoria usage --json"
elif $OMARCHY_AVAILABLE; then
echo "    • Texto plano:  lemoria usage"
echo "    • estructurado: lemoria usage --json"
echo "    • Panel:        lemoria omarchy install  (no lo instalaste)"
else
echo "    lemoria usage          # total, por modelo, por agente, 7 días"
echo "    lemoria usage --json   # lo mismo, estructurado"
fi
echo ""
echo "  Para fijar el modelo de un agente (opcional, hereda por defecto):"
echo "    lemoria agent model lemoria <modelo> --effort <effort>"
echo "    lemoria agent model lemoria --clear   # volver a heredar"
echo ""
