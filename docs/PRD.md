# PRD — Lemoria Agents

## Problema

OpenCode arranca con un solo agente generalista: sin roles, cada tarea compite
por el mismo contexto y el mismo conjunto de permisos. El resultado es
predecible:

- El agente escribe código, tests, commits y docs con el mismo criterio,
  sin especialización por dominio.
- No hay un punto que planifique antes de implementar ni que revise el resultado.
- Cada proyecto rearma a mano las instrucciones, las convenciones y los permisos
  de cada rol.
- El consumo de tokens no se mide: no se sabe qué agente cuesta qué.

## Solución

Este repo distribuye, como paquete instalable, las definiciones que le dan a
OpenCode roles y criterio acotado:

- Ocho agentes con roles acotados: un orquestador que planifica y delega, y siete
  subagentes con permisos propios.
- Ocho skills que aportan el criterio de cada dominio, cargables por tarea.
- Un instalador de 8 pasos con modos global y por proyecto.
- Un CLI (`lemoria agent ...`, `install-agents`, `usage`, `budget`,
  `omarchy ...`) para mantener las definiciones y medir el consumo.
- Telemetría local del consumo de OpenCode, calculada desde `opencode.db`.

La memoria persistente es una dependencia externa opcional: si se conecta el MCP
de Lemoria, el plan y las decisiones se guardan allá. Sin esa conexión, los
agentes funcionan igual y no recuerdan entre sesiones.

## Alcance

Incluye:

- Definiciones de agentes y skills versionadas como markdown.
- Instalación global o por proyecto, con `uv`, venv o `pip`.
- Modelo y esfuerzo por agente, persistidos en el frontmatter del `.md`.
- Validación de las definiciones con `lemoria agent sync`.
- CLI para listar, validar, fijar modelo y consultar consumo.
- Panel de Omarchy y presupuesto mensual en tokens.
- Empaquetado del wheel con agentes y skills como package-data.

No incluye:

- Servidor de memoria, API, esquema, migraciones o almacenamiento local.
- Base de datos propia, contenedores o servicios que administrar.
- Interfaz web de la plataforma.
- Ejecución remota de agentes: cada uno corre dentro de OpenCode.

## Métricas

| Métrica | Objetivo |
|---|---|
| Instalación en limpio | `./install.sh` sin pasos manuales |
| Instalación sin clonar | `lemoria install-agents` deja los 8 agentes y las 8 skills |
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
