# Contributing to Lemoria Agents

Este repo contiene la definición del agente, las skills vendorizadas, el
instalador y la telemetría de opencode. La memoria y las decisiones viven en la
plataforma Lemoria; acá se versiona el cliente que las usa.

## Setup

```bash
git clone https://github.com/devcristianlopez/lemoria-agents.git
cd lemoria-agents
uv sync --extra dev
```

Sin `uv`:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Checks

Los mismos que corre CI:

```bash
uv run pytest
uv run ruff check .
```

Si tocaste el instalador:

```bash
shellcheck install.sh installer/lib.sh
uv run pytest tests/test_installer.py -q
```

Si tocaste el agente o las skills:

```bash
uv run lemoria agent sync
```

`agent sync` no escribe nada: valida que el `.md` del agente tenga frontmatter
parseable. Un archivo inválido aparece en la lista `invalid` y rompe el
instalador.

## Commits

Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`),
en imperativo y con alcance cuando aplique:

```text
feat(agent): agregar effort por agente
fix(telemetry): tolerar columnas faltantes en opencode.db
docs(readme): describir el repo de agentes
```

Cada commit que cierre una decisión registrada lleva el trailer con la memoria:

```text
Lemoria: <memory-id>
```

Ejemplo completo:

```text
feat(installer): conectar el MCP remoto

El instalador escribe la key en ~/.config/lemoria/agents.key con 0600
y referencia el archivo desde opencode.json.

Lemoria: 0ceb0e5f-3eea-49a6-a674-8a595fb0c2ba
```

## Decisiones

Una decisión significativa se registra con `memory_decide` en la plataforma. El
agente solo puede crearla como `proposed`; la aprobación es humana. No edites el
estado a mano ni la presentes como aceptada en el PR: enlazá el id y dejá que se
revise en `platform.lemoria.org`.

## Pull requests

- Un PR, un cambio coherente.
- Tests para el comportamiento nuevo; sin tests que dependan de la red real.
- Docs y CHANGELOG en el mismo PR si el cambio es visible.
- Si tocás `install.sh` o `installer/lib.sh`, describí cómo lo probaste en un
  entorno limpio.
- No incluyas keys, prompts privados ni contenido de memoria.

## Estilo

- Python 3.11+, `ruff` con línea de 100.
- Errores claros antes que tracebacks.
- Los `.md` son la fuente de verdad: el agente se edita a mano o con
  `lemoria agent model`, nunca se regenera desde otro formato.
- Las skills son vendorizadas: si actualizás una, reemplazá su `SKILL.md` por el
  de upstream y actualizá `THIRD_PARTY_NOTICES.md` en el mismo commit.
- No agregues dependencias si la biblioteca estándar alcanza.
