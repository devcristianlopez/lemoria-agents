# Changelog

All notable changes to Lemoria Agents will be documented in this file.

The format follows Keep a Changelog, and versions follow Semantic Versioning.

## [Unreleased]

### Fixed
- La recolección de telemetría hacía una docena de escaneos de la tabla de
  mensajes (300 MB): ~20 s de CPU y 500 MB de pico **cada minuto** desde el
  timer de Omarchy, que en una máquina de 7 GB se siente como lag. Ahora es un
  solo `GROUP BY` por agente, carpeta, modelo y día: ~2,3 s y ~220 MB. La
  caché de SQLite se limita a 16 MB y el servicio corre con `Nice=10`.


### Changed
- Un solo agente, `lemoria`, en lugar de los ocho anteriores: lee el pedido,
  carga la skill que aplica, edita directo y verifica. Sin flujo fijo y sin
  delegación por defecto.
- Doce skills vendorizadas (superpowers, addyosmani, anthropics y supabase) en
  lugar de ocho propias. `THIRD_PARTY_NOTICES.md` fija origen, commit y licencia
  de cada una.
- `lemoria usage --json` emite `sessionModel` en vez de `orchestratorModel`.

### Fixed
- Sin API key, el instalador ya no escribe el bloque `mcp.lemoria` apuntando a
  un archivo de key inexistente: la memoria queda apagada y se configura al
  volver a correr el instalador. Con una key previa el bloque se mantiene.

### Added
- `lemoria doctor`: chequea config, agente, skills, manifiesto, telemetría y
  MCP; `--online` llama al servidor y cuenta sus tools. La memoria es opcional,
  así que su ausencia es una nota y no un fallo.
- `lemoria uninstall`: saca el agente, las skills y `mcp.lemoria` usando el
  manifiesto, con `--panel`, `--purge`, `--dry-run` y confirmación.
- El panel `lemoria.usage` 0.3.0 muestra el agente actual y los builtins con su
  modelo y tokens (`build`, `plan`, `explore`, `general`), el total histórico,
  hoy, el mes, el costo, los días activos y el rango de fechas. Los ocho agentes
  de 0.1.0 ya no ocupan la tabla, pero sus tokens siguen contando en los totales.
- El agente que está trabajando se marca con un pulso y un aviso
  (`build · deepseek-flash · working now`); se apaga solo cuando no hay sesiones
  activas o el usuario desactivó las animaciones.
- El panel ya no confunde "sesión abierta" con "agente trabajando": una sesión
  cuenta como activa solo si no quedó idle después del último cambio, así el
  pulso se apaga cuando el turno termina. Si hay varios proyectos trabajando a
  la vez, el aviso los nombra a todos (`lemoria + build · working now`).
- El panel muestra solo los agentes que están trabajando ahora; si no hay
  ninguno, lo dice. El histórico sigue en los totales y en `lemoria usage`.
- Aviso sonoro al terminar un turno: `lemoria notify set <archivo>` copia el
  clip a `~/.local/share/lemoria/sounds/agent-finished.mp3`, `lemoria notify
  test` lo prueba y `lemoria omarchy install` deja `lemoria-notify.service`
  escuchando los `time_idle` de opencode (solo sesiones raíz, una vez por
  turno). `uninstall --panel` lo retira.
- El panel lista una fila por agente **y carpeta**: si `lemoria` trabaja en dos
  proyectos, aparecen dos filas con su carpeta y su modelo. La telemetría agrega
  tokens, sesiones, actividad y modelo por proyecto; para no llenar la lista, se
  muestran todas las carpetas con actividad de hoy o en curso y una sola fila
  (la más pesada) para un agente inactivo.
- Cada agente del panel muestra en qué carpeta está trabajando (`lemoria-agents ·
  deepseek-flash`), tomada de su sesión más reciente, y el aviso de actividad
  incluye el proyecto: `lemoria (Lemoria) + build (lemoria-agents) · working now`.
- El panel se refresca solo aunque el collector reemplace el archivo de forma
  atómica: un poll liviano cada 20 s mantiene el total, los agentes y el aviso
  al día sin depender de inotify.
- `lemoria omarchy install` deja además un timer cada 12 horas que corre
  `lemoria doctor --online --quiet`, para que el estado de la memoria del panel
  no quede viejo. `uninstall --panel` lo retira.
- El instalador recuerda qué instaló en `~/.local/state/lemoria/opencode-*.manifest`
  y en cada actualización retira los agentes y skills que ya no se publican. No
  toca lo que instaló otro paquete.

### Removed
- Los siete subagentes (`implementation`, `frontend`, `db`, `testing`, `review`,
  `github`, `documentation`) y las skills propias `lemoria`, `frontend`,
  `backend`, `database`, `testing`, `git-workflow`, `code-review` y
  `documentation`.

## [0.1.0] - 2026-12-07

Primera versión como **Lemoria Agents**. El paquete `lemoria` 0.3.0 se dividió en
dos: la memoria pasó a la plataforma Lemoria y este repositorio quedó con los
agentes, las skills, el instalador y la telemetría.

### Added
- 8 agentes y 8 skills migrados al MCP de Lemoria: `memory_context`,
  `memory_search`, `memory_store`, `memory_decide`, `memory_propose` y 8 tools
  más. Las tareas de un feature se guardan en una sola memoria de plan con
  `structured_data.tasks`.
- Instalador de 8 pasos: instala el CLI, copia agentes y skills, valida los
  `.md` con `lemoria agent sync` y conecta el MCP remoto con la API key en
  `~/.config/lemoria/agents.key` (`0600`).
- `lemoria agent sync` valida el frontmatter de los agentes y sale con error si
  alguno no parsea.
- Los 8 agentes y las 8 skills viajan dentro del wheel (`lemoria/bundled/`), así
  que instalar el paquete no requiere clonar el repo.
- `lemoria install-agents [--dir] [--dry-run]` despliega esas definiciones en
  `~/.config/opencode` (o el directorio indicado) y sobrescribe la copia vieja al
  actualizar.
- CI: matriz 3.11–3.14, `ruff check`, `ruff format --check`, `shellcheck`,
  cobertura con gate en 75% y un job que construye el wheel, verifica que lleve
  los 8 agentes y 8 skills, y lo instala en un venv limpio.
- `release.yml`: un tag `v*` construye sdist y wheel, publica en PyPI con trusted
  publishing y crea el GitHub Release con la sección del CHANGELOG.
- Landing de `agents.lemoria.org` rediseñado con la identidad de `lemoria.org`:
  mismos tokens de color, Inter, órbitas, cards, banda CTA y FAQ. Conmutador
  ES/EN que también responde a `?lang=en`.

### Changed
- El paquete pasa de `lemoria` 0.3.0 a `lemoria-agents` 0.1.0. El comando
  `lemoria` se mantiene; se agrega `lemoria-agents`.
- README, INSTALL, SECURITY, ARCHITECTURE, PRD, SDD, ROADMAP, ROADMAP-1.0,
  AGENT-MANAGEMENT, CONTRIBUTING y el landing se reescribieron para el nuevo
  alcance. El landing pasa a `agents.lemoria.org`.
- Las decisiones se registran con `memory_decide` y quedan en `proposed`: la
  aprobación es humana y ocurre en la plataforma.

### Removed
- `database/`, `alembic.ini`, `docker-compose.yml` y `Dockerfile`.
- Los módulos de memoria: `core`, `database`, `memory`, `vault`, `flow`,
  `project`, `orchestrator`, `git_service` y `git_history`.
- Los comandos `init`, `project`, `conv`, `flow`, `task`, `commit`, `decision`,
  `spec`, `error`, `context` y `vault`.
- El vault de Obsidian y su sincronización.
- `.env.example`: ya no hay credenciales de base que configurar.

## [Sin publicar — línea 0.3.x, previa a la separación]

> Trabajo de la etapa anterior (memoria local con PostgreSQL). Ese código ya no
> forma parte de este paquete; se conserva como historial.

### Added
- `docs/ROADMAP-1.0.md`: auditoría de estabilidad del 2026-11-30 y contrato de
  salida de 1.0 (checklist verificable, fases, riesgos y proceso de release).
  Las 17 tareas INVEST del roadmap quedan registradas en la base de datos de
  Lemoria (proyecto `Lemoria`, PRD `68517027-8fd5-4434-8533-b86bacaa3795`), junto
  con 6 ADR que documentan las decisiones de distribución, migraciones, CI real
  contra PostgreSQL, semver, desacople del core y ciclo de vida de la DB local.
- `lemoria commit sync` registra ahora en `files` los archivos que toca cada
  commit (path, status, líneas añadidas y borradas), de forma idempotente: una
  segunda corrida escribe cero filas. El diff se calcula contra el primer
  padre (un commit raíz cuenta todo como `added`) y los conteos salen de
  `commit.stats`. `--no-files` desactiva el registro para repos grandes.

### Changed
- Docs: README, INSTALL, SECURITY, ARCHITECTURE, PRD, SDD, ROADMAP y el landing
  reescritos para el repo de agentes; la memoria ya no se documenta acá.
- **El instalador ya no configura infraestructura de memoria.** Deja de
  detectar/levantar PostgreSQL y Docker, de crear el vault y de correr
  `lemoria init`. Ahora instala el comando, copia agentes y skills, valida las
  definiciones con `lemoria agent sync` y conecta el MCP `lemoria` con la API
  key del usuario (escrita en la config de OpenCode, permisos 0600, sin pisar
  una key existente). `installer/lib.sh` pierde `resolve_db_port`,
  `detect_postgres`, `detect_docker`, `provide_postgres`, `print_db_stop_hint`,
  `print_postgres_setup_guide` y `env_value`; gana `ensure_lemoria_mcp`.
- Se elimina `.env.example`: ya no hay credenciales de base que configurar.
- **El flujo es 100 % agente-driven**: abrís OpenCode en el proyecto y describís
  la feature en el prompt; el orquestador crea proyecto, conversación, PRD y
  tareas, ejecuta los comandos de Lemoria y delega en los subagentes. El humano
  ya no corre `lemoria project create`, `lemoria flow start` ni ningún slash
  command.
- La configuración global de OpenCode (`~/.config/opencode/opencode.json`) define
  `default_agent: orchestrator`, así que abrir OpenCode en cualquier proyecto
  arranca el orquestador.
- El modelo y effort del orquestador son de sesión y se eligen con `/models` y
  `/variants` de OpenCode. Los subagentes se siguen pineando por CLI con
  `lemoria agent model <agente> <provider/model> --effort <effort>`, que escribe
  `model: provider/model#variant` en el `.md`; los agentes sin pinear heredan el
  modelo de la sesión del orquestador.
- El instalador ahora limpia los artefactos del menú anterior en modo global y
  de proyecto: `plugins/lemoria-menu/`, `commands/lemoria.md` (y el directorio
  `commands/` si queda vacío) y la entrada `lemoria-menu` de `cli.json`,
  preservando el resto de plugins y dejando respaldos `.bak` de los JSON que
  modifica.
- `ensure_global_default_agent` crea la config global si no existe o agrega
  `default_agent: orchestrator` a una existente sin pisar otras claves. Si ya
  hay otro `default_agent`, lo respeta y solo advierte.

### Removed
- Plugin del TUI que agregaba el grupo **Lemoria** a la paleta **Ctrl+P**
  (`~/.config/opencode/plugins/lemoria-menu/`), junto con su registro en
  `cli.json`.
- Slash command `/lemoria` (`.opencode/commands/`) y los cuatro comandos JSON de
  `opencode.jsonc`; el archivo ya no tiene la clave `commands`.
- `install.sh` ya no copia `.opencode/commands/` ni instala o registra el plugin
  del menú Ctrl+P.

### Fixed
- `ruff check --fix database/` corrigió 25 errores auto-fixables en 16 archivos
  de `database/models/`: 16 de orden de imports, 5 de imports sin usar, 3 de
  `datetime.timezone.utc` → `datetime.UTC` y 1 de `__all__` desordenado. Sin
  cambios de comportamiento.
- CI: el paso **Lint** ya no ejecuta `pip install ruff` (que pisaba el
  `ruff==0.17.2` fijado en dev extras) y ahora corre `ruff check .` en vez de
  `ruff check lemoria/`, cubriendo también `database/` y `tests/`. Verificación:
  `ruff check .` sin errores y 252 tests pasando.

## [0.3.0] - 2026-09-30

### Added
- `lemoria commit add/list/sync` for commit traceability.
- Historical commit backfill from `Task: <task-id>` trailers.
- Installer logic extracted to a testable shell library with installer tests.
- Support for `uv -> venv -> pip` installation order.
- Community docs: contributing and security policy.

### Changed
- Docker detection now checks the daemon with `docker info`, not only the Compose
  plugin version.
- PostgreSQL native is treated as the preferred path; Docker remains optional.
- Vault `commits.md` now lists registered commits and links them to tasks.
- Omarchy panel changes are included with the contract test that requires them.

### Fixed
- CI failure caused by committing the panel contract test before the matching
  `Panel.qml` implementation.
- `lemoria task create -a` now accepts agent names or UUIDs and fails with a
  readable error instead of a foreign-key traceback.
- `print_db_stop_hint` now handles every database provider state explicitly.
