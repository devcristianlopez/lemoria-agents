# Lab — comparar variantes del harness

Laboratorio reproducible para medir **cuánto cuesta una tarea** con distintas
estructuras de agentes. Corre en Docker, **solo cuando lo pedís**:
`docker compose run --rm`, sin `restart` y sin dejar servicios levantados.

Todo lo del lab vive en `lab/`: imagen, tareas, variantes y resultados. La raíz
del repo solo tiene el paquete.

## Qué mide

Por cada tarea y variante:

| Métrica | De dónde sale |
|---|---|
| éxito | `check.sh` de la tarea (tests/greps) |
| segundos | reloj del runner |
| tokens, costo, sesiones | `lemoria usage --json` sobre el `opencode.db` aislado de esa corrida |
| agentes usados y delegaciones | `byAgent` de la telemetría, contra el agente de entrada |
| archivos y líneas | `git diff --numstat` contra el commit inicial |

## Uso

```bash
# una tarea, para validar el circuito (barato)
./lab/lab.sh --tasks 01-one-line

# el harness actual (8 agentes y un orquestador)
./lab/lab.sh --variants baseline:main

# comparar 8 agentes contra un solo agente con skills y tools
./lab/lab.sh --variants baseline:main,solo:lab/variants/solo

# comparar contra una rama con cambios
./lab/lab.sh --variants baseline:main,unhobbled:feat/unhobble
```

Resultados en `lab/results/<run-id>/`: `summary.md` y el crudo por tarea
(`run.jsonl`, `run.err`, `check.log`, `usage.json`, `result.json`).

Variables: `LAB_MODEL` (default `deepseek/deepseek-flash`), `LAB_TASKS`,
`LAB_TIMEOUT` (900 s por tarea), `LAB_RUN_ID`, `LAB_SKILLS_REF` (default `main`).

## Variantes

Una variante es `nombre:valor`, donde `valor` es:

- **un ref de git** (`baseline:main`): se extraen sus agentes con
  `git archive`; por eso una rama con un harness distinto se prueba sin copiar
  nada;
- **un directorio del repo** (`solo:lab/variants/solo`): contiene `agents/` y un
  `lab.json` opcional con `{"agent": "<agente de entrada>"}`.

**Las skills son iguales para todas las variantes**: se toman de
`LAB_SKILLS_REF` (por defecto `main`). Así el único cambio entre variantes es la
estructura de agentes y delegación, no el criterio.

### Las dos variantes de la comparación

| Variante | Qué es |
|---|---|
| `baseline:main` | el harness actual: orquestador + 7 subagentes, flujo SDD completo |
| `solo:lab/variants/solo` | un solo agente con edición directa y las mismas 8 skills, sin delegación fija |

## Tareas

| Tarea | Qué prueba |
|---|---|
| `01-one-line` | bug de una línea: mide la ceremonia mínima |
| `02-small-feature` | función chica con spec y tests |
| `03-bugfix` | intención clara, pocos archivos |
| `04-multifile` | código, tests y README |
| `05-docs` | solo documentación |

Para agregar una: creá `lab/tasks/<nombre>/` con `prompt.md`, `files/` y
`check.sh` (exit 0 = éxito).

## Costo y seguridad

- Cada tarea es una llamada real al modelo. Empezá con una sola y mirá el
  `summary.md` antes de correr la suite completa.
- `lab/lab.sh` construye el wheel en `lab/dist/`, exporta las credenciales de
  OpenCode a `lab/auth/auth.json` (0600), las monta de solo lectura y **las borra
  al terminar** (`trap`). `lab/auth/`, `lab/dist/` y `lab/results/` están en
  `.gitignore`.
- El contenedor no se queda corriendo: `docker compose run --rm`.
