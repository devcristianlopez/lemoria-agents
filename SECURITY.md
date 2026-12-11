# Security Policy

Lemoria Agents es un paquete local: un agente en markdown, skills vendorizadas,
un CLI y telemetría que se calcula desde `opencode.db`. No almacena datos en
ningún servidor propio. Lo sensible es la credencial de la dependencia externa
opcional (el MCP de Lemoria) y lo que se decide escribir en ella.

## La API key (opcional)

- Es una key de **Lemoria**, no de este paquete. Solo existe si conectás el MCP
  para tener memoria persistente; sin key el agente funciona igual.
- Vive en `~/.config/lemoria/agents.key`, con permisos `0600`.
- Nunca se versiona ni se copia a un repositorio. Si aparece en un commit, rotala
  de inmediato.
- La configuración de OpenCode la referencia como
  `{file:~/.config/lemoria/agents.key}`; el valor no queda escrito en
  `opencode.json`.
- El project id opcional vive en `~/.config/lemoria/agents.project`.
- Rotar la key es reemplazar el contenido del archivo y reiniciar OpenCode.

```bash
chmod 600 ~/.config/lemoria/agents.key
```

## Qué se envía afuera

Nada, salvo que conectes el MCP. En ese caso el agente envía a Lemoria lo que
decide guardar (decisiones, procedimientos, hechos), autenticado con la key. Qué
datos ve la plataforma y cómo los trata es responsabilidad de Lemoria: ver el
[SECURITY de la plataforma](https://platform.lemoria.org) y
<https://lemoria.org>.

La telemetría de `lemoria usage` y el panel de Omarchy se calculan localmente
desde `opencode.db` y no se envían a Lemoria.

En este repo no guardes secretos, claves, tokens, datos personales ni dumps: ni
en el `.md` del agente, ni en las skills, ni en los tests.

## Reportar una vulnerabilidad

Reportá en privado con un GitHub Security Advisory en
`https://github.com/devcristianlopez/lemoria-agents/security/advisories`, o por
correo al maintainer de `pyproject.toml`. No incluyas keys, prompts privados ni
contenido de memoria en issues públicos.
