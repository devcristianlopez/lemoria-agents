# Roadmap

## Estado actual

- [x] La memoria se separó a la plataforma Lemoria (API REST + MCP remoto).
- [x] Los 8 agentes y las 8 skills consumen las tools `memory_*`.
- [x] El instalador conecta el MCP y guarda la key en `~/.config/lemoria/agents.key`.
- [x] El CLI quedó acotado a agentes y telemetría.
- [x] La documentación y el landing describen solo este repo.
- [x] 159 tests en verde (CI 3.11–3.13; 3.14 verificado localmente).

## Próximos pasos

- [ ] Publicar `lemoria-agents` 0.1.0 en PyPI.
- [ ] Empaquetar agentes y skills como package-data para instalar sin clonar.
- [ ] Renombrar el repositorio a `lemoria-agents` y actualizar URLs.
- [ ] CI con `ruff check`, `ruff format --check`, `shellcheck` y cobertura con gate.
- [ ] Prueba de instalación end-to-end en un contenedor limpio.
- [ ] Agregar agentes para dominios nuevos solo si una skill no alcanza.

## Lo que ya no aplica

- Memoria local, servidor propio y esquema en este repo: son de la plataforma.
- Todo lo que dependía de una memoria local —comandos de proyecto, conversación,
  flujo, tarea, decisión, spec, error, contexto y el vault de notas— fue eliminado
  junto con la capa de memoria.
- Instalar infraestructura desde `install.sh`: el instalador solo conecta el MCP.

## Prioridad

1. Empaquetar agentes y skills en el wheel: sin eso, instalar sigue exigiendo
   clonar y la promesa de `pip install` no se cumple.
2. Release automático a PyPI y verificación en un contenedor limpio.
3. CI con matriz 3.11–3.14, `ruff`, formato, `shellcheck` y cobertura con gate.
4. Documentación operativa alineada al release.
5. Renombrar el repositorio y actualizar URLs solo cuando el paquete ya se
   distribuya con el nombre nuevo.

## No objetivos de 1.0

- Volver a tener memoria local en este repo.
- Reemplazar la plataforma o duplicar su API.
- Un agente nuevo por cada tecnología: primero se evalúa si una skill alcanza.

## Criterio de avance

Una etapa se considera cerrada cuando el cambio está en `main`, los tests pasan,
la documentación refleja el comportamiento real y el flujo de instalación se
verificó en una máquina limpia. El contrato detallado de 1.0 está en
[ROADMAP-1.0.md](ROADMAP-1.0.md).
