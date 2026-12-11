# Lab — comparar el harness de agentes

Laboratorio reproducible para medir **cuánto cuesta una tarea** con el harness
actual y con una variante modificada. Corre en Docker, **solo cuando lo pedís**:
`docker compose run --rm`, sin `restart` y sin dejar servicios levantados.

## Qué mide

Por cada tarea y variante:

| Métrica | De dónde sale |
|---|---|
| éxito | `check.sh` de la tarea (tests/greps) |
| segundos | reloj del runner |
| tokens, costo, sesiones | `lemoria usage --json` sobre el `opencode.db` aislado de esa corrida |
| agentes usados y delegaciones | `byAgent` de la telemetría |
| archivos y líneas | `git diff --numstat` contra el commit inicial |

## Uso

```bash
# una tarea, para validar el circuito (barato)
./lab/lab.sh --tasks 01-one-line

# suite completa, harness actual
./lab/lab.sh

# comparar actual (main) contra una rama con cambios
./lab/lab.sh --variants baseline:main,unhobbled:feat/unhobble
```

Los resultados quedan en `lab/results/<run-id>/` con un `summary.md`, y el
desglose crudo por tarea (`run.jsonl`, `run.err`, `check.log`, `usage.json`,
`result.json`).

Variables: `LAB_MODEL` (default `deepseek/deepseek-flash`), `LAB_TASKS`
(`all` o lista), `LAB_TIMEOUT` (900 s por tarea), `LAB_RUN_ID`.

## Cómo funciona una variante

Una variante es **un ref de git** (`nombre:ref`). Para cada tarea el runner:

1. extrae `<ref>:.opencode/` con `git archive`;
2. escribe un `opencode.json` mínimo (sin MCP, para medir el harness y no la
   memoria);
3. copia el fixture de la tarea y hace un commit inicial;
4. importa las credenciales y corre
   `opencode run --format json --agent orchestrator --auto -m $LAB_MODEL`;
5. ejecuta el `check.sh` y recoge métricas.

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
- `lab/lab.sh` exporta las credenciales de OpenCode a `lab/auth/auth.json`
  (0600), las monta de solo lectura y **las borra al terminar** (`trap`).
  `lab/auth/` y `lab/results/` están en `.gitignore`.
- El contenedor no se queda corriendo: `docker compose run --rm`.
