# PRD — Lemoria Agents

## Problema

Un agente de código sin memoria compartida repite el discovery en cada sesión,
pierde las decisiones con su justificación y no puede retomar un plan a medias.
Cada herramienta guarda su historial en un formato distinto y nada de eso
sobrevive al cambio de máquina o de modelo.

## Solución

Este repo entrega las definiciones que convierten a OpenCode en un cliente de la
memoria Lemoria:

- Ocho agentes con roles acotados y un orquestador que aplica el flujo SDD.
- Ocho skills que aportan el criterio de cada dominio.
- Un MCP remoto con 13 tools de memoria; la autenticación es una API key.
- Un instalador que deja agentes, skills y MCP listos en dos modos.
- Telemetría local del consumo de OpenCode, sin enviar nada a la plataforma.

La memoria en sí —persistencia, búsqueda, aprobación de decisiones— es de la
plataforma Lemoria, no de este repo.

## Alcance

Incluye:

- Definiciones de agentes y skills versionadas como markdown.
- Instalación global o por proyecto, con `uv`, venv o `pip`.
- Conexión del MCP con `{file:...}` y key en `0600`.
- CLI para listar, validar, fijar modelo y consultar consumo.
- Panel de Omarchy y presupuesto mensual.

No incluye:

- Servidor de memoria, API, esquema o migraciones.
- Almacenamiento local de conversaciones o decisiones.
- Interfaz web de la plataforma.
- Aprobación automática de decisiones.

## Métricas

| Métrica | Objetivo |
|---|---|
| Instalación en limpio | `./install.sh` sin pasos manuales salvo la API key |
| Retomar contexto | Un `memory_search("plan <feature>")` reconstruye el plan |
| Decisiones autoaprobadas | 0 |
| Validación de agentes | `lemoria agent sync` sin archivos inválidos |
| Telemetría | `lemoria usage` funciona sin bloquear una sesión activa |
| Tests | 159 en verde |

## Riesgos

- Dependencia de disponibilidad del MCP: si la plataforma no responde, el agente
  pierde memoria, no la capacidad de trabajar.
- API key mal gestionada: se mitiga con `0600` y `{file:...}`.
- Deriva entre las definiciones `.md` y lo que OpenCode espera: se mitiga con
  `lemoria agent sync` en el instalador y en CI.
