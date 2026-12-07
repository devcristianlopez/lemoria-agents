# Contrato de salida de 1.0 — Lemoria Agents

Este documento define qué significa 1.0 para **este** repositorio. No cubre la
plataforma Lemoria ni su memoria: cubre los agentes, las skills, el instalador y
la telemetría distribuidos como paquete `lemoria-agents`.

La regla es simple: una casilla solo se marca con evidencia reproducible en un
entorno limpio.

## Checklist verificable

### Distribución

- [ ] `pip install lemoria-agents` instala el CLI `lemoria` y `lemoria-agents`.
- [ ] Los 8 agentes y las 8 skills viajan como package-data; instalar no requiere
  clonar el repo.
- [ ] Existe `lemoria install-agents` (o equivalente) que copia las definiciones
  a `~/.config/opencode/` sin depender del checkout.
- [ ] Release automatizado: tag → build sdist/wheel → PyPI → GitHub Release.
- [ ] `pyproject.toml` declara Python 3.11–3.14 y package-data completa.

### Instalación

- [ ] `./install.sh` funciona en una instalación limpia de Arch y Debian.
- [ ] La cadena `uv` → venv → `pip` está cubierta por tests de `installer/lib.sh`.
- [ ] Sin `uv`, sin `pip` y sin key, el instalador falla con un mensaje accionable,
  no con un traceback.
- [ ] Modo global y modo proyecto dejan el MCP configurado y `default_agent` correcto.
- [ ] Instalación en contenedor limpio, sin estado previo, documentada y en CI.

### CI y calidad

- [ ] Matriz Python 3.11, 3.12, 3.13 y 3.14 en GitHub Actions.
- [ ] `ruff check .` y `ruff format --check .` bloquean el merge.
- [ ] `shellcheck install.sh installer/lib.sh` bloquea el merge.
- [ ] Cobertura medida con gate mínimo acordado; el número queda en el README.
- [ ] Sin tests que dependan de una red real: el MCP se prueba con dobles.
- [ ] `lemoria agent sync` corre en CI sobre los `.md` del repo.

### Telemetría

- [ ] `opencode_telemetry` tiene tests para esquema esperado, columnas faltantes y
  base ausente.
- [ ] `lemoria usage` y `lemoria usage --json` no bloquean una sesión activa.
- [ ] El record de Omarchy se escribe de forma atómica y se valida en tests.
- [ ] `lemoria budget` persiste y se refleja en el record.

### MCP y documentación

- [ ] Un agente ejecuta `memory_context`, `memory_store` y `memory_search` contra
  el MCP real en una prueba end-to-end.
- [ ] `memory_decide(status="accepted")` falla y queda cubierto por un test.
- [ ] README, INSTALL, SECURITY, ARCHITECTURE, PRD, SDD y AGENT-MANAGEMENT
  describen el comportamiento real del release.
- [ ] El landing de `agents.lemoria.org` no promete funciones que el repo no tiene.
- [ ] Existe guía de rotación de key y de desinstalación completa.

## Fases

| Fase | Objetivo | Salida |
|---|---|---|
| 1 | Empaquetado | Agentes y skills como package-data; wheel instalable |
| 2 | Release | PyPI + GitHub Release automáticos desde tag |
| 3 | Calidad | Matriz 3.11–3.14, ruff, format, shellcheck, cobertura con gate |
| 4 | Verificación | Instalación en contenedor limpio + MCP end-to-end |
| 5 | Documentación | Docs operativas y landing alineados al release |

Las fases 1 y 2 son bloqueantes: sin paquete instalable no hay 1.0. Las fases 3 a
5 pueden avanzar en paralelo una vez que exista el wheel.

## Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Agentes fuera del wheel | Instalar exige clonar | Package-data + test de instalación en limpio |
| Cambios de esquema en `opencode.db` | Telemetría vacía o rota | Feature detection + tests de columnas faltantes |
| Cambios en el formato de agentes de OpenCode | Agentes inválidos | `lemoria agent sync` en CI y en instalador |
| MCP no disponible | El agente pierde memoria | El flujo degrada y lo informa; no bloquea el trabajo |
| API key filtrada | Acceso a la memoria del proyecto | `0600`, `{file:...}`, rotación documentada |
| Deriva entre README y release | Expectativa falsa | Checklist de docs en el mismo PR del release |

## Criterio de merge

Un cambio entra a `main` solo si:

1. Los tests pasan en la matriz completa.
2. `ruff check`, `ruff format --check` y `shellcheck` pasan.
3. La cobertura no baja del gate.
4. Si toca agentes o skills, `lemoria agent sync` valida los `.md`.
5. Si cambia comportamiento visible, actualiza docs y CHANGELOG en el mismo PR.
6. Si toca el instalador, se verificó en un entorno limpio o con un test de
   `installer/lib.sh`.

1.0 se declara cuando todas las casillas de Distribución e Instalación están
marcadas, la matriz está verde y existe un release instalable desde PyPI.
