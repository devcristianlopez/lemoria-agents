# Roadmap

## Estado actual

- [x] 1 agente (`lemoria`) y 12 skills vendorizadas en `.opencode/`, con origen y
  licencia documentados en `THIRD_PARTY_NOTICES.md`.
- [x] El agente y las skills viajan en el wheel como package-data;
  `lemoria install-agents` instala sin clonar.
- [x] Instalador de 8 pasos con modos global y proyecto y cadena `uv` → venv → `pip`.
- [x] CLI acotado a agentes, telemetría, presupuesto y panel de Omarchy.
- [x] 166 tests en verde (CI 3.11–3.14).
- [x] CI con `ruff check`, `ruff format --check`, `shellcheck` y cobertura con gate en 75%.
- [x] La documentación y el landing describen solo este repo.

## Próximos pasos

- [ ] Publicar `lemoria-agents` 0.1.0 en PyPI (falta el trusted publisher y el primer tag).
- [ ] `./install.sh` verificado en una instalación limpia de Debian (Arch ya está).
- [ ] Prueba end-to-end opcional del MCP contra la plataforma real de Lemoria.
- [ ] Release automatizado por tag: build sdist/wheel → PyPI → GitHub Release.
- [ ] Revisar el set de skills cuando upstream publique cambios relevantes.
- [ ] Agregar una skill propia solo si el set de la comunidad deja un hueco real.

## Lo que ya no aplica

- Memoria local, servidor propio, esquema o migraciones en este repo: son de la
  plataforma Lemoria.
- Todo lo que dependía de una memoria local —comandos de proyecto, conversación,
  flujo, tarea, decisión, spec, error, contexto y el vault de notas— fue eliminado
  junto con la capa de memoria.
- Instalar infraestructura desde `install.sh`: el instalador solo despliega
  archivos y, si hay key, conecta el MCP.

## Prioridad

1. Release a PyPI y verificación del wheel en un entorno limpio.
2. Instalación end-to-end en Debian.
3. Documentación operativa alineada al release.
4. Skills o agentes nuevos solo con evidencia de que el set actual no alcanza.

## No objetivos de 1.0

- Volver a tener memoria, base de datos o servidor en este repo.
- Duplicar la plataforma Lemoria o su API.
- Un subagente por cada tecnología: primero se evalúa si una skill alcanza.

## Criterio de avance

Una etapa se considera cerrada cuando el cambio está en `main`, los tests pasan,
la documentación refleja el comportamiento real y el flujo de instalación se
verificó en una máquina limpia. El contrato detallado de 1.0 está en
[ROADMAP-1.0.md](ROADMAP-1.0.md).
