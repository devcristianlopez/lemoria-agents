# Contrato de salida de 1.0 — Lemoria Agents

Este documento define qué significa 1.0 para **este** repositorio. No cubre la
plataforma Lemoria ni su memoria: cubre el agente, las skills, el instalador y
la telemetría distribuidos como paquete `lemoria-agents`.

La regla es simple: una casilla solo se marca con evidencia reproducible en un
entorno limpio.

## Checklist verificable

### Distribución

- [x] `pip install lemoria-agents` instala el CLI `lemoria` y `lemoria-agents`
  (verificado instalando el wheel en un venv limpio; PyPI queda en el ítem de release).
- [x] El agente y las 12 skills viajan como package-data (`lemoria/bundled/`);
  instalar no requiere clonar el repo.
- [x] Existe `lemoria install-agents` que copia las definiciones a
  `~/.config/opencode/` (o `--dir`) sin depender del checkout.
- [ ] Release automatizado: tag → build sdist/wheel → PyPI → GitHub Release.
  El workflow (`release.yml`) está escrito; falta configurar el trusted publisher
  en PyPI y cortar el primer tag.
- [x] `pyproject.toml` declara Python 3.11–3.14 y el build incluye package-data.

### Instalación

- [ ] `./install.sh` funciona en una instalación limpia de Arch y Debian.
  Verificado en Arch/Omarchy; Debian sigue pendiente.
- [x] La cadena `uv` → venv → `pip` está cubierta por tests de `installer/lib.sh`.
- [x] Sin `uv`, sin `pip` y sin key, el instalador falla con un mensaje accionable,
  no con un traceback (instalación) o deja la memoria apagada sin escribir el
  bloque MCP (key).
- [x] Modo global y modo proyecto dejan el MCP configurado y `default_agent` correcto
  (cubierto por tests de `ensure_global_default_agent` y `ensure_lemoria_mcp`).
- [x] Instalación en entorno limpio en CI: el job `package` instala el wheel en un
  venv vacío y despliega el agente y las skills.

### CI y calidad

- [x] Matriz Python 3.11, 3.12, 3.13 y 3.14 en GitHub Actions.
- [x] `ruff check .` y `ruff format --check .` bloquean el merge.
- [x] `shellcheck install.sh installer/lib.sh` bloquea el merge.
- [x] Cobertura medida con gate en 75%; el número actual (77%) queda en el README.
- [x] Sin tests que dependan de una red real: el MCP se prueba con dobles.
- [x] `lemoria agent sync` corre en CI sobre los `.md` desplegados.

### Telemetría

- [x] `opencode_telemetry` tiene tests para esquema esperado, columnas faltantes y
  base ausente.
- [x] `lemoria usage` y `lemoria usage --json` no bloquean una sesión activa
  (lectura con `mode=ro` + `query_only`).
- [x] El record de Omarchy se escribe de forma atómica y se valida en tests.
- [x] `lemoria budget` persiste y se refleja en el record (tests de presupuesto y
  del contrato del panel).

### MCP y documentación

- [ ] Un agente consulta y guarda contra el MCP real en una prueba end-to-end.
  Verificado a mano contra `mcp.lemoria.org`; falta automatizarlo.
- [ ] El MCP rechaza una decisión autoaprobada y queda cubierto por un test.
  Verificado a mano; el test automatizado vive en la plataforma, no acá.
- [x] README, INSTALL, SECURITY, ARCHITECTURE, PRD, SDD y AGENT-MANAGEMENT
  describen el comportamiento real del release.
- [x] El landing de `agents.lemoria.org` no promete funciones que el repo no tiene.
- [x] Existe guía de rotación de key y de desinstalación completa (INSTALL.md).

## Fases

| Fase | Objetivo | Salida |
|---|---|---|
| 1 | Empaquetado | El agente y las skills como package-data; wheel instalable |
| 2 | Release | PyPI + GitHub Release automáticos desde tag |
| 3 | Calidad | Matriz 3.11–3.14, ruff, format, shellcheck, cobertura con gate |
| 4 | Verificación | Instalación en contenedor limpio + MCP end-to-end |
| 5 | Documentación | Docs operativas y landing alineados al release |

Las fases 1 y 2 son bloqueantes: sin paquete instalable no hay 1.0. Las fases 3 a
5 pueden avanzar en paralelo una vez que exista el wheel.

## Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Agente fuera del wheel | Instalar exige clonar | Package-data + test de instalación en limpio |
| Cambios de esquema en `opencode.db` | Telemetría vacía o rota | Feature detection + tests de columnas faltantes |
| Cambios en el formato de agente de OpenCode | Agente inválido | `lemoria agent sync` en CI y en instalador |
| MCP no disponible | El agente pierde memoria | El flujo degrada y lo informa; no bloquea el trabajo |
| API key filtrada | Acceso a la memoria del proyecto | `0600`, `{file:...}`, rotación documentada |
| Deriva entre README y release | Expectativa falsa | Checklist de docs en el mismo PR del release |

## Criterio de merge

Un cambio entra a `main` solo si:

1. Los tests pasan en la matriz completa.
2. `ruff check`, `ruff format --check` y `shellcheck` pasan.
3. La cobertura no baja del gate.
4. Si toca el agente o las skills, `lemoria agent sync` valida los `.md`.
5. Si cambia comportamiento visible, actualiza docs y CHANGELOG en el mismo PR.
6. Si toca el instalador, se verificó en un entorno limpio o con un test de
   `installer/lib.sh`.

1.0 se declara cuando todas las casillas de Distribución e Instalación están
marcadas, la matriz está verde y existe un release instalable desde PyPI.
