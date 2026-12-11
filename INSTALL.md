# Instalación de Lemoria Agents

Este repo instala el agente, las doce skills, el CLI `lemoria` y la telemetría.
No instala ningún servidor ni base de datos: las definiciones son archivos
markdown.

La memoria persistente es opcional: si la querés, se conecta el MCP de Lemoria
con una API key y las decisiones se guardan allá. Sin key, el paquete funciona
igual.

## Requisitos

| Requisito | Para qué | Cómo verificarlo |
|---|---|---|
| Python 3.11+ | CLI `lemoria` | `python3 --version` |
| OpenCode | Ejecutar el agente | `opencode --version` |
| `uv` (recomendado) | Instalar el CLI aislado | `uv --version` |
| API key `lmk_...` (opcional) | Conectar el MCP de Lemoria | [platform.lemoria.org](https://platform.lemoria.org) |

`pip` y un venv sirven como alternativa a `uv`. `gh` es opcional: sin GitHub CLI,
el agente usa `git` a mano. No hace falta servidor de memoria local.

## Instalación

```bash
git clone https://github.com/devcristianlopez/lemoria-agents.git
cd lemoria-agents
./install.sh
```

### Los 8 pasos del instalador

| Paso | Acción |
|---|---|
| 1 | Verifica Python, `git` y `gh` (opcional) |
| 2 | Instala el comando `lemoria` con `uv` → venv → `pip` |
| 3 | Copia el agente y las skills, según el modo elegido |
| 4 | Si querés memoria: pide la API key, la escribe en `~/.config/lemoria/agents.key` (`0600`) y conecta el MCP |
| 5 | Ofrece Context7 (opcional, requiere Node.js) |
| 6 | Detecta Omarchy y `opencode.db`; valida el agente con `lemoria agent sync` y lista las skills; ofrece el panel |
| 7 | Verifica `lemoria --version` |
| 8 | Resumen y próximos comandos |

## Instalar sin clonar el repo

El wheel trae el agente y las skills. Con el paquete instalado:

```bash
uv tool install lemoria-agents        # o: pip install lemoria-agents
lemoria install-agents                # copia a ~/.config/opencode
```

`install-agents` acepta `--dir` para otro directorio de OpenCode y `--dry-run`
para ver qué copiaría. Sobrescribe la copia anterior y retira los agentes y
skills que ya no se publican, así que después de un upgrade no quedan
definiciones viejas mezcladas. La lista de lo instalado queda en
`~/.local/state/lemoria/`; las skills de otros paquetes no se tocan.

## Dos modos

| Modo | Dónde quedan las definiciones | Cuándo usarlo |
|---|---|---|
| **Global** (default) | `~/.config/opencode/agents/` y `skills/` | Querés el agente en cualquier proyecto |
| **Proyecto** | `.opencode/agents/` y `.opencode/skills/` del repo | Querés que viajen con el proyecto |

En modo global, el instalador crea `~/.config/opencode/opencode.json` si falta o
le agrega `default_agent: lemoria` sin pisar otras claves. Si ya hay otro
default, lo respeta y avisa.

## Qué pide y qué escribe

Si elegís conectar la memoria, pide una vez la `LEMORIA_API_KEY` (`lmk_...`); si
la saltás, no se escribe el bloque MCP y el agente queda sin memoria (podés
volver a correr el instalador cuando tengas la key).
también se acepta por variable de entorno. Es opcional: podés saltearlo y el
agente queda instalado sin MCP. `LEMORIA_PROJECT_ID` es opcional: si se omite,
la key usa su proyecto default. Escribe:

```text
~/.config/lemoria/agents.key        0600, solo la key
~/.config/lemoria/agents.project    project id, si se indicó
~/.config/opencode/opencode.json    default_agent + MCP (modo global)
<repo>/opencode.jsonc               MCP (modo proyecto)
```

La key no se versiona ni se copia al proyecto.

## Configurar el MCP a mano (solo si querés memoria)

Si saltaste el paso de la key o querés revisarlo, la entrada del MCP en
`opencode.json` (o `opencode.jsonc`) es:

```json
{
  "mcp": {
    "lemoria": {
      "type": "remote",
      "url": "https://mcp.lemoria.org/mcp",
      "oauth": false,
      "headers": {
        "Authorization": "Bearer {file:~/.config/lemoria/agents.key}",
        "X-Lemoria-Project-Id": "{file:~/.config/lemoria/agents.project}"
      },
      "enabled": true
    }
  }
}
```

`{file:...}` hace que OpenCode lea el archivo en cada arranque. Para rotar la key
alcanza con reemplazar el contenido de `agents.key`; no hay que tocar el JSON.

## PEP 668 en Arch y la cadena uv → venv → pip

El instalador prueba tres caminos, de menos a más invasivo:

| # | Camino | Comando |
|---|---|---|
| 1 | `uv` | `uv tool install --editable "<repo>[dev]"` |
| 2 | venv | `python3 -m venv ~/.local/share/lemoria/venv` + `pip install -e "<repo>[dev]"` |
| 3 | pip | `python3 -m pip install --user -e "<repo>[dev]"` |

En Arch el Python del sistema está marcado `EXTERNALLY-MANAGED` y no trae `pip`:
`pip install` contra `/usr/bin/python3` falla con `externally-managed-environment`.
Por eso el camino 3 es último recurso. Si `uv` no está:

```bash
sudo pacman -S uv          # Arch / Omarchy
sudo apt install python3-venv  # Debian / Ubuntu
```

Si nada funciona, el instalador lista los tres comandos exactos. No uses
`--break-system-packages` salvo que aceptes romper otras herramientas.

## Crear un proyecto con OpenCode

```bash
mkdir ~/mi-aplicacion && cd ~/mi-aplicacion
git init        # opcional
opencode
```

Con `lemoria` como default, describí la feature en el prompt. El agente lee el
pedido, elige la skill que aplica y trabaja; si conectaste el MCP, además guarda
las decisiones durables en Lemoria. No hay slash commands ni proyecto que crear a
mano.

## Panel de Omarchy

Solo si usás Omarchy:

```bash
lemoria omarchy install --interval 1min
lemoria budget 500M
lemoria omarchy where
```

Instala el plugin en `~/.config/omarchy/plugins/lemoria.usage`, escribe el record
privado en `~/.local/state/lemoria/omarchy/usage.json` y deja un timer de usuario
que lo refresca. Si el widget no aparece:

```bash
omarchy plugin enable lemoria.usage --after omarchy.agents
systemctl --user status lemoria-usage.timer
omarchy restart shell
```

## Fijar modelo y esfuerzo

El agente usa el modelo de la sesión (`/models` y `/variants` de OpenCode) salvo
que se fije uno:

```bash
lemoria agent status
lemoria agent model lemoria openai/gpt-5.6-sol --effort high
lemoria agent model lemoria --clear
```

El comando escribe `model: provider/model#variant` en el `.md`. No hay copia en
otro lado: el archivo es la fuente de verdad.

## Verificar

```bash
lemoria doctor           # agente, skills, config, telemetría y estado del MCP
lemoria doctor --online  # además llama al MCP y cuenta sus tools
```

Solo falla si algo está roto. La memoria es opcional, así que un proyecto sin
MCP aparece como nota, no como error.

## Desinstalar

```bash
lemoria uninstall              # agente, skills y mcp.lemoria
lemoria uninstall --panel      # además el widget y el timer de Omarchy
lemoria uninstall --purge      # además la API key y el project id
uv tool uninstall lemoria-agents   # 'lemoria' si venís de 0.3.0
```

`uninstall` borra solo lo que figura en el manifiesto de instalación: una skill
instalada por otro paquete no se toca.

Después, reiniciá OpenCode. Si tenías el MCP conectado, el contenido guardado en
Lemoria sigue en la plataforma hasta que lo borres desde ahí.

## Troubleshooting

**No hay API key o el MCP responde 401 (solo si conectaste memoria).** Verificá
que `~/.config/lemoria/agents.key` exista, tenga la key completa y permisos
`0600`: `chmod 600 ~/.config/lemoria/agents.key`. Rotá la key en la plataforma y
reemplazá el archivo.

**El MCP no aparece en OpenCode.** Revisá que `opencode.json` tenga la entrada
`lemoria` con `"enabled": true` y que `opencode.jsonc` no la pise. Cerrá y abrí
OpenCode; la config se lee al arrancar.

**`uv: command not found`.** Instalá `uv` (`sudo pacman -S uv`) o dejá que el
instalador use el venv. No es obligatorio.

**`lemoria agent sync` marca un agente inválido.** El frontmatter YAML está roto
o falta el bloque `---`. El mensaje indica el archivo; corregilo y repetí.

**`lemoria usage` no muestra datos.** Solo lee `opencode.db`; se llena cuando
usás OpenCode. La ruta es
`${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db`.
