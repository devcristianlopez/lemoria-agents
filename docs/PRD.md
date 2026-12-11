# PRD — Lemoria Agents

## Problema

OpenCode arranca con un agente generalista: sin criterio reusable, cada tarea
compite por el mismo contexto y cada proyecto rearma a mano las instrucciones.
El resultado es predecible:

- El agente escribe código, tests, commits y docs con el mismo criterio, sin
  cargar el método que corresponde a cada tarea.
- Las buenas prácticas (TDD, debugging sistemático, revisión, seguridad) viven
  dispersas en prompts que se copian de proyecto en proyecto.
- No hay verificación obligatoria: es fácil declarar un cambio terminado sin
  correr el test que lo respalda.
- El consumo de tokens no se mide: no se sabe qué cuesta qué.

## Solución

Este repo distribuye, como paquete instalable, un entorno con criterio para
OpenCode:

- Un agente (`lemoria`) que planifica liviano, elige la skill que aplica, edita
  directo y verifica antes de cerrar. Sin flujo fijo ni delegación por defecto.
- Doce skills vendorizadas de la comunidad (superpowers, addyosmani, anthropics
  y supabase), cargables por id cuando la tarea lo pide.
- Un instalador de 8 pasos con modos global y por proyecto.
- Un CLI (`lemoria agent ...`, `install-agents`, `usage`, `budget`,
  `omarchy ...`) para mantener las definiciones y medir el consumo.
- Telemetría local del consumo de OpenCode, calculada desde `opencode.db`.

La memoria persistente es una dependencia externa opcional: si se conecta el MCP
de Lemoria, las decisiones y los procedimientos se guardan allá. Sin esa
conexión, el agente funciona igual y no recuerda entre sesiones.

## Alcance

Incluye:

- La definición del agente y las doce skills versionadas como markdown.
- Instalación global o por proyecto, con `uv`, venv o `pip`.
- Modelo y esfuerzo por agente, persistidos en el frontmatter del `.md`.
- Validación de las definiciones con `lemoria agent sync`.
- CLI para listar, validar, fijar modelo y consultar consumo.
- Panel de Omarchy y presupuesto mensual en tokens.
- Empaquetado del wheel con el agente y las skills como package-data.

No incluye:

- Servidor de memoria, API, esquema, migraciones o almacenamiento local.
- Base de datos propia, contenedores o servicios que administrar.
- Interfaz web de la plataforma.
- Un equipo de subagentes propio ni un flujo de trabajo obligatorio: el agente
  decide el camino.
- Ejecución remota del agente: corre dentro de OpenCode.

## Métricas

| Métrica | Objetivo |
|---|---|
| Instalación en limpio | `./install.sh` sin pasos manuales |
| Instalación sin clonar | `lemoria install-agents` deja el agente y las 12 skills |
| Validación de agentes | `lemoria agent sync` sin archivos inválidos |
| Telemetría | `lemoria usage` funciona sin bloquear una sesión activa |
| Tests | 166 en verde |
| Cobertura | gate en 75% en CI |

## Riesgos

- Deriva entre las definiciones `.md` y lo que OpenCode espera: se mitiga con
  `lemoria agent sync` en el instalador y en CI.
- Cambios de esquema en `opencode.db`: se mitigan con feature detection y un
  reporte degradado legible.
- Si se conecta el MCP y la plataforma no responde, el agente pierde memoria, no
  la capacidad de trabajar.
- API key mal gestionada: se mitiga con `0600` y `{file:...}` (ver
  [../SECURITY.md](../SECURITY.md)).
