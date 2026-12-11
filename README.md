<p align="center">
  <h1 align="center">Lemoria Agents</h1>
  <p align="center">
    <strong>Un agente y doce skills para OpenCode</strong>
  </p>
  <p align="center">
    <em>Un agente que edita directo, doce skills de la comunidad bajo demanda y un CLI que los mantiene en orden.</em>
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
entorno con criterio: un agente (`lemoria`), doce skills vendorizadas de la
comunidad y el CLI `lemoria` con la telemetría local. No hay servidor, base de
datos ni contenedores: el agente y las skills son archivos markdown versionados.

> **Memoria opcional.** Si querés que las decisiones y los procedimientos se
> guarden entre sesiones, conectá el MCP de [Lemoria](https://lemoria.org) con
> una API key. Sin key el agente funciona igual; solo no recuerda nada al cerrar.

## Features

- **Un agente**: `lemoria` (`primary`, default). Planifica liviano, elige la
  skill que aplica, edita directo y verifica antes de dar algo por hecho. Sin
  flujo fijo ni delegación por defecto.
- **12 skills de la comunidad**, vendorizadas sin modificar: TDD, debugging
  sistemático, verificación, code review, diseño de APIs, performance,
  git/versionado, seguridad, frontend UI, documentación y ADRs, diseño de
  frontend y Postgres. Se cargan por id cuando la tarea lo pide.
- **Instalador de 8 pasos**, modos global o por proyecto y cadena `uv` → venv →
  `pip` (compatible con PEP 668). El wheel trae el agente y las skills, así que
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

El instalador pregunta el modo, copia el agente y las skills, instala el CLI y
ofrece conectar el MCP si le pasás una key. Después creá un proyecto y hablá:

```bash
mkdir ~/mi-api && cd ~/mi-api
opencode
# → "Quiero un endpoint POST /login con JWT"
```

El agente lee el pedido, hace solo las preguntas que faltan y trabaja. Ver
[INSTALL.md](INSTALL.md).

## Cómo trabaja el agente

No hay una secuencia obligatoria: el agente elige el camino según el tamaño del
cambio.

| Cuándo | Qué hace |
|---|---|
| **Entender** | Lee el pedido y el código; pregunta solo lo que no puede inferir |
| **Elegir skill** | Carga la skill que aplica a la tarea, no todas |
| **Plan corto** | Para un cambio chico, lo hace; para un feature, escribe un plan en la respuesta (no un archivo) |
| **Cambiar y verificar** | Edita directo y corre el comando o test que prueba el cambio |
| **Commit** | Conventional commit con el alcance real; docs en el mismo cambio |

Si conectaste el MCP de Lemoria, las decisiones y los procedimientos durables se
guardan allá y se recuperan al retomar la tarea. El detalle está en
[docs/SDD.md](docs/SDD.md).

## Agente

| Agente | Modo | Qué hace |
|---|---|---|
| `lemoria` | `primary` (default) | Lee el pedido, elige la skill, edita directo y verifica |

El agente vive en `.opencode/agents/lemoria.md` y es la única fuente de verdad.
El instalador lo copia a `~/.config/opencode/agents/` (global) o lo deja en
`.opencode/agents/` (proyecto), y lo define como `default_agent`.

## Skills

Doce skills vendorizadas de la comunidad, sin modificar. Cada una vive en
`.opencode/skills/<id>/SKILL.md` y se carga bajo demanda por su id.

| Skill | Fuente | Para qué |
|---|---|---|
| `test-driven-development` | [obra/superpowers](https://github.com/obra/superpowers) | Escribir el test antes de la implementación |
| `systematic-debugging` | [obra/superpowers](https://github.com/obra/superpowers) | Diagnosticar antes de proponer un fix |
| `verification-before-completion` | [obra/superpowers](https://github.com/obra/superpowers) | Evidencia antes de declarar algo terminado |
| `code-review-and-quality` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | Revisión multi-eje antes de mergear |
| `api-and-interface-design` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | Contratos estables entre módulos y servicios |
| `performance-optimization` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | Perfilado y regresiones de rendimiento |
| `git-workflow-and-versioning` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | Commits atómicos, ramas y releases |
| `security-and-hardening` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | Endurecer entradas, sesiones y dependencias |
| `frontend-ui-engineering` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | UI accesible, responsive y con estado |
| `documentation-and-adrs` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | ADRs y docs que no derivan del código |
| `frontend-design` | [anthropics/skills](https://github.com/anthropics/skills) | Dirección visual intencional |
| `supabase-postgres-best-practices` | [supabase/agent-skills](https://github.com/supabase/agent-skills) | Esquema, índices y RLS en Postgres |

Origen, commit y licencia de cada skill están en
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Gestión del agente

```bash
lemoria install-agents             # copia el agente y las skills a ~/.config/opencode
lemoria doctor                     # ¿está todo en su lugar? (--online prueba el MCP)
lemoria uninstall                  # saca solo lo que Lemoria instaló
lemoria agent list                 # agente gestionado
lemoria agent sync                 # valida los .md (frontmatter, permisos)
lemoria agent status               # modelo efectivo, sesiones y tokens por agente
lemoria agent model <agente> <modelo> --effort high
lemoria agent model <agente> --clear
lemoria agent effort <agente> high
```

`lemoria agent model` edita el frontmatter del `.md`; no hay espejo en ninguna
base. Un agente sin `model` hereda el modelo de la sesión (`/models` y
`/variants` dentro de OpenCode).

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
quita con `lemoria omarchy uninstall`. El widget muestra el total histórico, hoy,
el mes, el costo, solo los agentes que están trabajando ahora (una fila por
agente y carpeta, con su modelo) y el estado de la memoria. Cuando no hay
nadie activo lo dice, sin listar el histórico.

Si querés un aviso sonoro cuando un agente termina un turno:

```bash
lemoria notify set ~/Downloads/hey_listen.mp3
lemoria notify test
```

`lemoria omarchy install` deja `lemoria-notify.service` corriendo: escucha los
`time_idle` de opencode y reproduce el clip una vez por turno terminado (los
subagentes no suenan). `uninstall --panel` lo retira. El agente que
está trabajando se marca con un pulso, y la memoria sale de la cache que escribe
`lemoria doctor --online` —el instalador deja ese chequeo cada 12 horas—, así que
el panel nunca llama a la red por su cuenta.

## Estructura del repo

```text
lemoria-agents/
├── lemoria/
│   ├── cli.py                # Comandos: agent, usage, budget, omarchy, doctor, uninstall
│   ├── agents.py             # Parseo, validación y edición de .md
│   ├── opencode_telemetry.py # Lectura de solo lectura de opencode.db
│   ├── omarchy.py            # Record privado + plugin lemoria.usage
│   ├── doctor.py             # Chequeos de instalación
│   ├── uninstall.py          # Desinstalación por manifiesto
│   ├── budget.py             # Presupuesto mensual en tokens
│   └── config.py             # Rutas de configuración
├── .opencode/
│   ├── agents/               # 1 definición de agente
│   └── skills/               # 12 skills vendorizadas
├── installer/lib.sh          # Decisiones del instalador (testeables)
├── install.sh                # Instalador de 8 pasos
├── tests/                    # 203 tests (pytest)
├── docs/                     # Arquitectura, PRD, SDD, roadmap, agente
└── THIRD_PARTY_NOTICES.md    # Origen, commit y licencia de cada skill
```

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.11+ |
| CLI | Click |
| Configuración | PyYAML |
| Telemetría | Lectura de `opencode.db` |
| Agente | OpenCode |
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
| [docs/SDD.md](docs/SDD.md) | Cómo trabaja el agente |
| [docs/AGENT-MANAGEMENT.md](docs/AGENT-MANAGEMENT.md) | Modelos, esfuerzo, telemetría y panel |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Estado y próximos pasos |
| [docs/ROADMAP-1.0.md](docs/ROADMAP-1.0.md) | Contrato de salida de 1.0 |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Origen y licencia de las skills |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Setup, checks y convenciones |

## Licencia

MIT License — Copyright © 2026 Cristian López.

<p align="center">
  <sub>Hecho por <a href="https://github.com/devcristianlopez">@devcristianlopez</a></sub>
</p>
