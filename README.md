<p align="center">
  <h1 align="center">Lemoria Agents</h1>
  <p align="center">
    <strong>Agentes, skills e instalador para OpenCode</strong>
  </p>
  <p align="center">
    <em>Ocho roles acotados, ocho skills por dominio y un CLI que los mantiene en orden.</em>
  </p>
  <p align="center">
    <a href="https://img.shields.io/badge/python-3.11%2B-blue?style=flat-square&logo=python"><img src="https://img.shields.io/badge/python-3.11%2B-blue?style=flat-square&logo=python" alt="Python 3.11+" /></a>
    <a href="https://img.shields.io/badge/version-0.1.0-blue?style=flat-square"><img src="https://img.shields.io/badge/version-0.1.0-blue?style=flat-square" alt="0.1.0" /></a>
    <a href="https://img.shields.io/badge/tests-166-brightgreen?style=flat-square&label=tests"><img src="https://img.shields.io/badge/tests-166-brightgreen?style=flat-square&label=tests" alt="166 tests" /></a>
    <a href="https://img.shields.io/badge/coverage-77%25-green?style=flat-square"><img src="https://img.shields.io/badge/coverage-77%25-green?style=flat-square" alt="77% coverage" /></a>
    <a href="https://img.shields.io/badge/license-MIT-green?style=flat-square"><img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT" /></a>
  </p>
</p>

---

**Lemoria Agents** es el paquete que convierte una instalación de OpenCode en un
equipo con roles definidos: un orquestador que planifica y delega, siete
subagentes especializados, ocho skills y el CLI `lemoria` con la telemetría
local. No hay servidor, base de datos ni contenedores: los agentes son archivos
markdown versionados.

> **Memoria opcional.** Si querés que el plan y las decisiones se guarden entre
> sesiones, conectá el MCP de [Lemoria](https://lemoria.org) con una API key.
> Sin key los agentes funcionan igual; solo no recuerdan nada al cerrar.

## Features

- **8 agentes con roles acotados**: `orchestrator` (`primary`) que planifica y
  delega, más siete subagentes con permisos propios por dominio.
- **8 skills** cargables por tarea: lemoria, frontend, backend, database,
  testing, code-review, git-workflow y documentation.
- **Instalador de 8 pasos**, modos global o por proyecto y cadena `uv` → venv →
  `pip` (compatible con PEP 668). El wheel trae los `.md`, así que
  `lemoria install-agents` instala sin clonar.
- **Modelo y esfuerzo por agente**: `lemoria agent model` edita el frontmatter;
  el `.md` es la única fuente de verdad.
- **Definiciones validadas**: `lemoria agent sync` chequea frontmatter y
  permisos, y corre en el instalador y en CI.
- **Telemetría local**: sesiones, tokens y costo por agente desde `opencode.db`,
  con presupuesto mensual y panel de Omarchy.
- **Sin infraestructura**: nada que compilar, migrar ni administrar.
- **166 tests**, CI en Python 3.11–3.14, `ruff check`, `ruff format --check`,
  `shellcheck` y cobertura con gate en 75%.

## Quick start

Requisitos: **Python 3.11+**, **OpenCode** y **`uv`** (o un venv con `pip`). La
**API key de Lemoria** (`lmk_...`) es **opcional**: solo hace falta para memoria
persistente ([platform.lemoria.org](https://platform.lemoria.org)).

```bash
git clone https://github.com/devcristianlopez/lemoria-agents.git
cd lemoria-agents
./install.sh
```

El instalador pregunta el modo, copia agentes y skills, instala el CLI y ofrece
conectar el MCP si le pasás una key. Después creá un proyecto y hablá:

```bash
mkdir ~/mi-api && cd ~/mi-api
opencode
# → "Quiero un endpoint POST /login con JWT"
```

El orquestador pregunta lo que falta, planifica y delega. Ver [INSTALL.md](INSTALL.md).

## Flujo del orquestador

| # | Paso | Qué produce |
|---|---|---|
| 1 | **Discovery** | Solo las preguntas cuya respuesta falta |
| 2 | **Decisiones** | Cada alternativa evaluada con su rationale |
| 3 | **Plan** | Tareas con criterio de aceptación explícito |
| 4 | **Implement** | Delegación a los subagentes por tarea |
| 5 | **Test** | Suite y verificación del cambio |
| 6 | **Review** | Revisión técnica contra el plan |
| 7 | **Commit** | Conventional commit con el alcance del cambio |
| 8 | **Document** | Docs actualizadas en el mismo cambio |
| 9 | **Cierre** | Checklist: nada quedó sin test, doc ni commit |

Si conectaste el MCP de Lemoria, el plan y las decisiones se guardan allá. El
método completo está en [docs/SDD.md](docs/SDD.md).

## Agentes

| Agente | Modo | Rol |
|---|---|---|
| `orchestrator` | `primary` (default) | Discovery, plan, delegación y cierre |
| `implementation-agent` | `subagent` | Lógica de backend, APIs y scripts |
| `frontend-agent` | `subagent` | Componentes, páginas, estilos y routing |
| `db-agent` | `subagent` | Esquemas, migraciones y consultas |
| `testing-agent` | `subagent` | Tests unitarios, integración y cobertura |
| `review-agent` | `subagent` | Revisión de código, deuda técnica y seguridad |
| `github-agent` | `subagent` | Commits, ramas, PRs e issues |
| `documentation-agent` | `subagent` | README, guías, referencia, ADRs y changelog |

Los agentes viven en `.opencode/agents/*.md` y son la única fuente de verdad. El
instalador los copia a `~/.config/opencode/agents/` (global) o los deja en
`.opencode/agents/` (proyecto), y define `orchestrator` como default.

## Gestión de agentes

```bash
lemoria install-agents             # copia agentes y skills a ~/.config/opencode
lemoria agent list                 # agentes gestionados
lemoria agent sync                 # valida los .md (frontmatter, permisos)
lemoria agent status               # modelo efectivo, sesiones y tokens por agente
lemoria agent model <agente> <modelo> --effort high
lemoria agent model <agente> --clear
lemoria agent effort <agente> high
```

`lemoria agent model` edita el frontmatter del `.md`; no hay espejo en ninguna
base. Un agente sin `model` hereda el modelo de la sesión del orquestador
(`/models` y `/variants` dentro de OpenCode).

## Telemetría

`lemoria usage` lee el `opencode.db` en modo solo lectura y resume sesiones,
tokens y costo por modelo y por agente. No interviene la sesión activa.

```bash
lemoria usage              # total, por modelo y por agente
lemoria usage --json       # lo mismo, estructurado
lemoria budget 500M        # presupuesto mensual en tokens (opcional)
```

En Omarchy, `lemoria omarchy install --interval 1min` publica el mismo dato en un
widget propio (`lemoria.usage`), aislado del panel nativo de Claude/Codex, y se
quita con `lemoria omarchy uninstall`.

## Estructura del repo

```text
lemoria-agents/
├── lemoria/
│   ├── cli.py                # Comandos: agent, usage, budget, omarchy
│   ├── agents.py             # Parseo, validación y edición de .md
│   ├── opencode_telemetry.py # Lectura de solo lectura de opencode.db
│   ├── omarchy.py            # Record privado + plugin lemoria.usage
│   ├── budget.py             # Presupuesto mensual en tokens
│   └── config.py             # Rutas de configuración
├── .opencode/
│   ├── agents/               # 8 definiciones de agente
│   └── skills/               # 8 skills
├── installer/lib.sh          # Decisiones del instalador (testeables)
├── install.sh                # Instalador de 8 pasos
├── tests/                    # 166 tests (pytest)
└── docs/                     # Arquitectura, PRD, SDD, roadmap, agentes
```

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.11+ |
| CLI | Click |
| Configuración | PyYAML |
| Telemetría | Lectura de `opencode.db` |
| Agentes | OpenCode |
| Tests | pytest (166) |
| Lint | Ruff + shellcheck |
| CI | GitHub Actions (3.11–3.14) |

## Documentación

| Documento | Contenido |
|---|---|
| [INSTALL.md](INSTALL.md) | Requisitos, instalación, MCP manual, troubleshooting |
| [SECURITY.md](SECURITY.md) | API key, rotación y reporte de vulnerabilidades |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Componentes del repo y pipeline de telemetría |
| [docs/PRD.md](docs/PRD.md) | Alcance de este repo |
| [docs/SDD.md](docs/SDD.md) | Flujo de trabajo del orquestador |
| [docs/AGENT-MANAGEMENT.md](docs/AGENT-MANAGEMENT.md) | Modelos, esfuerzo, telemetría y panel |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Estado y próximos pasos |
| [docs/ROADMAP-1.0.md](docs/ROADMAP-1.0.md) | Contrato de salida de 1.0 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Setup, checks y convenciones |

## Licencia

MIT License — Copyright © 2026 Cristian López.

<p align="center">
  <sub>Hecho por <a href="https://github.com/devcristianlopez">@devcristianlopez</a></sub>
</p>
