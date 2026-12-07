# Arquitectura

Lemoria son dos sistemas separados que se hablan por HTTP. Este repositorio es el
lado cliente: definiciones de agentes, skills, instalador y telemetría. La
memoria, la búsqueda y la persistencia son de la plataforma.

## Dos sistemas

```mermaid
graph TB
  subgraph DEV["Máquina del desarrollador"]
    U[Usuario] --> OC[OpenCode]
    subgraph AG["Lemoria Agents (este repo)"]
      OA[orchestrator]
      SA[7 subagentes]
      SK[8 skills]
      CLI[CLI lemoria]
      TEL[opencode_telemetry]
      OM[omarchy]
    end
    OC --> OA
    OA --> SA
    OC --> SK
    OC -->|MCP remote| MCP
    TEL -->|solo lectura| OCDB[(opencode.db)]
    OM --> PANEL[Panel Omarchy]
    CLI --> TEL
    CLI --> OM
    KEY["~/.config/lemoria/agents.key"] -.->|Bearer| MCP
  end

  subgraph PLAT["Plataforma Lemoria"]
    MCP["MCP · mcp.lemoria.org/mcp"]
    API["REST · api.lemoria.org"]
    STORE[("Almacenamiento<br/>y búsqueda vectorial")]
    WEB["platform.lemoria.org"]
    MCP --> API
    API --> STORE
    WEB --> API
  end
```

Los agentes no abren conexiones a la base de la plataforma. Todo pasa por el MCP,
que autentica con la API key y resuelve el proyecto con `X-Lemoria-Project-Id`.

## Flujo de una memoria

```mermaid
sequenceDiagram
  participant A as Agente
  participant O as OpenCode
  participant M as MCP
  participant P as Plataforma
  A->>O: memory_context(task)
  O->>M: tools/call (Bearer key)
  M->>P: consulta contextual
  P-->>M: decisiones, restricciones, hechos
  M-->>O: contexto acotado
  O-->>A: contexto para la tarea
  A->>O: memory_decide(...)
  O->>M: tools/call
  M->>P: crea decisión proposed
  P-->>M: id
  M-->>A: id para trazabilidad
```

El agente nunca aprueba una decisión. `memory_decide` con `status="accepted"`
falla; la aprobación ocurre en `platform.lemoria.org`.

## Componentes de este repo

| Archivo | Responsabilidad |
|---|---|
| `lemoria/agents.py` | Parsea y valida `.opencode/agents/*.md`; edita `model` en el frontmatter sin re-serializar |
| `lemoria/cli.py` | Comandos `agent`, `usage`, `budget`, `omarchy`, `configure` |
| `lemoria/opencode_telemetry.py` | Lee `opencode.db` en solo lectura y agrega sesiones, tokens y costo |
| `lemoria/omarchy.py` | Publica el record privado e instala el plugin `lemoria.usage` y su timer |
| `lemoria/budget.py` | Presupuesto mensual en tokens |
| `lemoria/config.py` | Rutas de configuración y del `opencode.db` |
| `installer/lib.sh` | Decisiones del instalador separadas para poder testearlas |
| `install.sh` | Orquesta los 8 pasos de instalación |

### Los `.md` son la fuente de verdad

OpenCode carga agentes desde `.opencode/agents/*.md`. No hay una copia en una base
de datos que pueda contradecirlos. `lemoria agent sync` es una validación de
parseo: recorre los archivos, informa cuáles parsean y cuáles tienen frontmatter
inválido. El instalador y CI lo usan como chequeo.

```mermaid
flowchart LR
  MD[".opencode/agents/*.md"] -->|parse| SYNC["lemoria agent sync"]
  SYNC -->|válido| OK[OpenCode carga el agente]
  SYNC -->|inválido| ERR[Reporte con el archivo]
  CLI["lemoria agent model"] -->|edita frontmatter| MD
```

### Telemetría

`opencode_telemetry.py` abre `opencode.db` con `mode=ro` y `query_only`. Detecta
columnas por feature detection: si opencode cambia el esquema, el reporte se
degrada con un motivo legible en vez de explotar. El panel de Omarchy consume un
JSON atómico en `~/.local/state/lemoria/omarchy/usage.json`; no toca el directorio
nativo de `omarchy.agents`.

## Qué NO vive acá

- La API de memoria y su almacenamiento.
- El esquema de proyectos, decisiones y planes: lo define la plataforma.
- La aprobación de decisiones: es humana y ocurre en la web.
- El contenido de la memoria: se consulta por MCP, no se replica en el repo.

Este repo se puede borrar después de instalar sin perder memoria. Lo único que
queda fuera de la plataforma es la configuración local de OpenCode y la key.
