<p align="center">
  <h1 align="center">Lemoria Agents</h1>
  <p align="center">
    <strong>Agentes, skills e instalador para la memoria Lemoria</strong>
  </p>
  <p align="center">
    <em>El conocimiento vive en la plataforma. Acá vive lo que lo usa.</em>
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

**Lemoria Agents** es el paquete que conecta OpenCode con la memoria persistente de
Lemoria. Instala ocho agentes, ocho skills y un MCP remoto; no guarda memoria por
su cuenta.

La memoria es un producto aparte: la **plataforma Lemoria** expone una API REST y
un MCP que este repo consume. Acá no hay servidor, ni esquema, ni migraciones, ni
infraestructura local.

| Pieza | Qué es | Dónde vive |
|---|---|---|
| **Plataforma Lemoria** | Memoria persistente, proyectos, decisiones, búsqueda | `api.lemoria.org` · `platform.lemoria.org` · `lemoria.org` |
| **Lemoria Agents** (este repo) | Agentes, skills, instalador, telemetría de opencode | `agents.lemoria.org` |
| **MCP** | Puente entre los agentes y la memoria | `mcp.lemoria.org/mcp` |

## Features

- **8 agentes OpenCode** con roles acotados y un orquestador que delega.
- **8 skills** cargables por tarea: lemoria, frontend, backend, database, testing,
  code-review, git-workflow y documentation.
- **Memoria compartida vía MCP**: 13 tools (`memory_context`, `memory_search`,
  `memory_store`, `memory_decide`, `memory_propose`, entre otras). La misma
  memoria entre sesiones, máquinas y proyectos.
- **Decisiones con aprobación humana**: el agente propone; una persona aprueba.
  `memory_decide` con `status="accepted"` falla por diseño.
- **Instalador** con dos modos (global o por proyecto) y conexión del MCP con una
  API key.
- **Telemetría de opencode**: sesiones, tokens y costo por agente con
  `lemoria usage`, presupuesto mensual y panel propio de Omarchy.
- **Sin infraestructura**: no compila servicios ni administra servidores. Si
  OpenCode arranca, los agentes arrancan.

## Quick start

Requisitos: **Python 3.11+**, **OpenCode**, **`uv`** (o un venv con `pip`) y una
**API key de Lemoria** (`lmk_...`), que se genera en
[platform.lemoria.org](https://platform.lemoria.org).

```bash
git clone https://github.com/devcristianlopez/lemoria-agents.git
cd lemoria-agents
./install.sh
```

El instalador pide la API key, la guarda en `~/.config/lemoria/agents.key` con
permisos `0600` y configura el MCP remoto. Si instalás el paquete sin clonar el
repo, `lemoria install-agents` deja las definiciones en `~/.config/opencode`.
Después:

```bash
mkdir ~/mi-api && cd ~/mi-api
opencode
# → "Quiero un endpoint POST /login con JWT"
```

El orquestador recupera contexto, registra la decisión, arma el plan y delega.
El detalle de la instalación está en [INSTALL.md](INSTALL.md).

## Flujo SDD (11 pasos)

| # | Paso | Qué produce |
|---|---|---|
| 1 | **Recall** | `memory_context` + `memory_project_brief`: qué ya se sabe |
| 2 | **Discovery** | Solo las preguntas cuya respuesta falta |
| 3 | **Decisiones** | `memory_decide` por cada decisión con alternativas |
| 4 | **Plan INVEST** | UNA memoria `procedural` con `structured_data.tasks` |
| 5 | **Implement** | Delegación a los subagentes |
| 6 | **Test** | Suite y verificación del cambio |
| 7 | **Review** | Revisión técnica contra el plan |
| 8 | **Commit** | Conventional commit con trailer `Lemoria: <memory-id>` |
| 9 | **Document** | Docs actualizadas en el mismo cambio |
| 10 | **Consolidate** | `memory_update` del plan + memoria episódica |
| 11 | **Closing checklist** | Nada queda sin registrar |

Si se pierde el contexto, se retoma con `memory_search("plan <feature>")`: el plan
es una memoria, no estado en la cabeza del modelo. Detalle en
[docs/SDD.md](docs/SDD.md).

## Agentes

| Agente | Modo | Rol |
|---|---|---|
| `orchestrator` | `primary` (default) | Recall, plan, delegación y cierre |
| `implementation-agent` | `subagent` | Lógica de backend, APIs y scripts |
| `frontend-agent` | `subagent` | Componentes, páginas, estilos y routing |
| `db-agent` | `subagent` | Esquemas, migraciones y consultas |
| `testing-agent` | `subagent` | Tests unitarios, integración y cobertura |
| `review-agent` | `subagent` | Revisión de código, deuda técnica y seguridad |
| `github-agent` | `subagent` | Commits, ramas, PRs e issues |
| `documentation-agent` | `subagent` | README, guías, referencia, ADRs y changelog |

Los agentes viven en `.opencode/agents/*.md` y son la única fuente de verdad. El
instalador los copia a `~/.config/opencode/agents/` (modo global) o los deja en
`.opencode/agents/` (modo proyecto), y define `orchestrator` como agente por
defecto.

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
base. Un agente sin `model` hereda el modelo de la sesión del orquestador, que se
elige dentro de OpenCode con `/models` y `/variants`.

## Telemetría

`lemoria usage` lee el `opencode.db` en modo solo lectura y resume sesiones,
tokens y costo por modelo y por agente. No interviene la sesión activa.

```bash
lemoria usage              # total, por modelo y por agente
lemoria usage --json       # lo mismo, estructurado
lemoria budget 500M        # presupuesto mensual en tokens (opcional)
```

En Omarchy, `lemoria omarchy install --interval 1min` publica el mismo dato en un
widget propio (`lemoria.usage`), aislado del panel nativo de Claude/Codex. Es
reversible con `lemoria omarchy uninstall`.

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
| Lint | Ruff |
| CI | GitHub Actions |

Sin base de datos local, sin contenedores y sin servicios que administrar.

## Documentación

| Documento | Contenido |
|---|---|
| [INSTALL.md](INSTALL.md) | Requisitos, instalación, MCP manual, troubleshooting |
| [SECURITY.md](SECURITY.md) | API key, datos y reporte de vulnerabilidades |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Plataforma vs agentes, MCP y componentes |
| [docs/PRD.md](docs/PRD.md) | Alcance de este repo |
| [docs/SDD.md](docs/SDD.md) | Flujo de 11 pasos y reglas de memoria |
| [docs/AGENT-MANAGEMENT.md](docs/AGENT-MANAGEMENT.md) | Modelos, esfuerzo, telemetría y panel |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Estado y próximos pasos |
| [docs/ROADMAP-1.0.md](docs/ROADMAP-1.0.md) | Contrato de salida de 1.0 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Setup, checks y convenciones |

## Licencia

MIT License — Copyright © 2026 Cristian López.

<p align="center">
  <sub>Hecho por <a href="https://github.com/devcristianlopez">@devcristianlopez</a></sub>
</p>
