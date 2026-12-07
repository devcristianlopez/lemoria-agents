# Security Policy

Lemoria Agents conecta OpenCode con la memoria de la plataforma Lemoria. No
almacena la memoria localmente; lo sensible es la credencial y lo que se decide
escribir en la memoria.

## La API key

- Vive en `~/.config/lemoria/agents.key`, con permisos `0600`.
- Nunca se versiona ni se copia a un repositorio. Si aparece en un commit, rotala
  de inmediato.
- La configuración de OpenCode la referencia como `{file:~/.config/lemoria/agents.key}`;
  el valor no queda escrito en `opencode.json`.
- El project id opcional vive en `~/.config/lemoria/agents.project`.
- Rotar la key es reemplazar el contenido del archivo y reiniciar OpenCode.

## Qué datos ve la plataforma

Los agentes envían a `https://mcp.lemoria.org/mcp` el contenido que decide
guardar: hechos, procedimientos, eventos, decisiones y el contexto de la tarea.
Viajan autenticados con la key y el project id. Este repo no tiene un almacén
local ni telemetría propia hacia la plataforma.

No guardes en memoria secretos, claves, tokens, datos personales ni dumps. La
memoria está pensada para conocimiento del proyecto, no para credenciales. La
telemetría de `lemoria usage` se calcula localmente desde `opencode.db` y no se
envía a Lemoria.

## Aprobación de decisiones

`memory_decide` solo puede crear decisiones en estado `proposed`. Aprobar es una
acción humana en la plataforma; un agente no puede autoaprobarse. Si un flujo
intenta `status="accepted"`, la tool falla: es el comportamiento esperado, no un
bug.

## Reportar una vulnerabilidad

Reportá en privado con un GitHub Security Advisory en
`https://github.com/devcristianlopez/lemoria-agents/security/advisories`, o por
correo al maintainer de `pyproject.toml`. No incluyas keys, prompts privados ni
contenido de memoria en issues públicos.
