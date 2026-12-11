# Arquitectura

Lemoria Agents es el lado cliente: la definición del agente y las skills
vendorizadas en markdown, un instalador shell, un CLI en Python y la telemetría
local de OpenCode. No contiene servidores, bases de datos ni migraciones. El
detalle del método de trabajo está en [SDD.md](SDD.md); el alcance, en
[PRD.md](PRD.md).

## Componentes

```mermaid
graph TB
  subgraph REPO["lemoria-agents (este repo)"]
    MD[".opencode/agents/lemoria.md<br/>1 definición"]
    SK[".opencode/skills/*<br/>12 skills vendorizadas"]
    INSTALL["install.sh<br/>8 pasos"]
    LIB["installer/lib.sh<br/>decisiones testeables"]
    CLI["lemoria/cli.py<br/>Click"]
    AG["lemoria/agents.py"]
    TEL["lemoria/opencode_telemetry.py"]
    OM["lemoria/omarchy.py"]
    BUD["lemoria/budget.py"]
    CFG["lemoria/config.py"]
    BUILD["setup.py + MANIFEST.in<br/>bundle de .opencode/"]
  end

  DEV["~/.config/opencode/"]
  OC["OpenCode"]
  OCDB[("opencode.db")]

  INSTALL --> LIB
  INSTALL --> CLI
  INSTALL -->|copia| DEV
  BUILD -->|package-data| PKG["wheel lemoria-agents"]
  PKG -->|install-agents| DEV
  MD --> BUILD
  SK --> BUILD
  DEV --> OC
  CLI --> AG
  CLI --> TEL
  CLI --> OM
  CLI --> BUD
  AG -->|lee y edita| MD
  AG --> CFG
  TEL -->|mode=ro| OCDB
  OM -->|usage.json| PANEL["Plugin Omarchy<br/>lemoria.usage"]
  BUD --> OM
```

| Archivo | Responsabilidad |
|---|---|
| `lemoria/cli.py` | Grupo Click con `agent`, `install-agents`, `uninstall`, `doctor`, `configure`, `usage`, `budget` y `omarchy` |
| `lemoria/agents.py` | Parsea y valida `.opencode/agents/*.md`; edita `model` en el frontmatter sin re-serializar; despliega el bundle |
| `lemoria/opencode_telemetry.py` | Lee `opencode.db` en solo lectura y agrega sesiones, tokens y costo |
| `lemoria/omarchy.py` | Escribe el record privado e instala el plugin `lemoria.usage` y su timer |
| `lemoria/budget.py` | Presupuesto mensual en tokens, con formato `500M` |
| `lemoria/doctor.py` | Chequeos de instalación: config, agente, skills, manifiesto, telemetría y MCP |
| `lemoria/uninstall.py` | Quita el bloque MCP y la key; el resto sale del manifiesto |
| `lemoria/config.py` | Rutas de configuración y del `opencode.db` |
| `installer/lib.sh` | Decisiones del instalador, separadas para poder testearlas |
| `install.sh` | Orquesta los 8 pasos y llama a `lib.sh` |

### Los `.md` son la fuente de verdad

OpenCode carga el agente desde `.opencode/agents/lemoria.md` y las skills desde
`.opencode/skills/*/SKILL.md`. No hay una copia en una base de datos que pueda
contradecirlos. `lemoria agent sync` es una validación de parseo: recorre los
archivos, informa cuáles parsean y cuáles tienen frontmatter inválido. El
instalador y CI lo usan como chequeo.

```mermaid
flowchart LR
  MD[".opencode/agents/*.md"] -->|parse| SYNC["lemoria agent sync"]
  SYNC -->|válido| OK[OpenCode carga el agente]
  SYNC -->|inválido| ERR[Reporte con el archivo]
  CLI["lemoria agent model"] -->|edita frontmatter| MD
```

### Empaquetado

`setup.py` engancha `build_py` y copia `.opencode/agents` y
`.opencode/skills` a `lemoria/bundled/` al construir el wheel. `MANIFEST.in`
hace lo mismo para el sdist. Así el mismo archivo que OpenCode lee en el checkout
es el que viaja en el paquete, y `lemoria install-agents` no necesita el repo.
Si `.opencode/` falta, el build falla en vez de publicar un wheel vacío.

### Instalador

`install.sh` ejecuta 8 pasos y delega cada decisión no trivial en
`installer/lib.sh`: detectar Python, elegir el modo, copiar definiciones,
instalar el CLI con la cadena `uv` → venv → `pip` (PEP 668), conectar el MCP si
hay key, detectar Omarchy y verificar `lemoria --version`. `tests/test_installer.py`
ejercita esas funciones sin ejecutar el instalador completo.

## Pipeline de telemetría

```mermaid
flowchart LR
  SQLITE[("opencode.db")] -->|"mode=ro<br/>query_only"| READ["opencode_telemetry.read()"]
  READ -->|feature detection| AGG["Agregados por modelo<br/>y por agente"]
  AGG --> USAGE["lemoria usage / agent status"]
  AGG --> REC["omarchy record<br/>usage.json atómico"]
  BUD["budget.py<br/>límite mensual"] --> REC
  REC --> PANEL["Widget lemoria.usage"]
```

`opencode_telemetry.py` abre la base con `mode=ro` y `query_only`, de modo que
nunca bloquea ni modifica una sesión activa. Detecta columnas por feature
detection: si OpenCode cambia el esquema, el reporte se degrada con un motivo
legible en vez de explotar. El record se escribe de forma atómica en
`~/.local/state/lemoria/omarchy/usage.json` y el panel solo lee ese archivo; no
toca el directorio nativo de `omarchy.agents`.

## Dependencia externa

La memoria persistente no es parte de este repo: es un MCP remoto que se conecta
opcionalmente con una API key (`https://mcp.lemoria.org/mcp`, docs en
`https://api.lemoria.org/docs`). Sin esa conexión el agente funciona igual, solo
no recuerda nada entre sesiones.
