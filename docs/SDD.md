# Flujo de trabajo del orquestador

El agente `orchestrator` es el único `primary`: recibe la tarea, la convierte en
un plan con criterio de aceptación y delega cada parte al subagente que
corresponde. Los subagentes no re-planifican; ejecutan su tarea y devuelven el
resultado.

El ciclo son 11 pasos agrupados en ocho fases: discovery → plan → implement →
test → review → commit → docs → cierre. No es un slash command ni una máquina de
estados: es el método con el que el orquestador trabaja.

## Las fases

| Fase | Paso | Qué produce | Quién |
|---|---|---|---|
| Discovery | 1. **Entender** | La pregunta correcta: qué existe, qué falta | `orchestrator` |
| Discovery | 2. **Preguntar** | Solo las preguntas cuya respuesta no está en el repo | `orchestrator` |
| Plan | 3. **Decidir** | Cada alternativa evaluada, con rationale y elección | `orchestrator` |
| Plan | 4. **Planificar** | Tareas con criterio de aceptación explícito | `orchestrator` |
| Implement | 5. **Implementar** | Cambios de código, una tarea a la vez | subagentes |
| Test | 6. **Testear** | Suite y verificación del cambio | `testing-agent` |
| Review | 7. **Revisar** | Hallazgos contra el plan y el PRD | `review-agent` |
| Commit | 8. **Commitear** | Conventional commit con el alcance real | `github-agent` |
| Docs | 9. **Documentar** | Docs actualizadas en el mismo cambio | `documentation-agent` |
| Cierre | 10. **Consolidar** | Plan actualizado y estado final de cada tarea | `orchestrator` |
| Cierre | 11. **Checklist** | Nada queda sin test, doc ni commit | `orchestrator` |

## El plan

El plan es un artefacto explícito antes de tocar código: título, objetivo,
restricciones y una lista de tareas. Cada tarea declara qué la cierra.

| Campo | Contenido |
|---|---|
| `title` | `Plan: <feature>` |
| `content` | Objetivo, contexto y restricciones del ciclo |
| `tasks[].title` | Qué hay que hacer |
| `tasks[].status` | `pending` → `in_progress` → `done` |
| `tasks[].acceptance` | Cómo se verifica que está hecha |

Al cerrar, todas las tareas deben quedar en `done` o con un motivo explícito.
El plan no se reescribe desde cero en cada paso: se actualiza.

## Reglas del ciclo

1. **Entender antes de preguntar.** Si la respuesta está en el repo, se lee; al
   usuario solo se le pregunta lo que falta.
2. **Decidir antes de implementar.** Una decisión significativa no se descubre a
   mitad de la implementación.
3. **Una tarea, un subagente.** Cada tarea se delega con contexto acotado: lo que
   necesita, no todo el repo.
4. **Nada se cierra sin test.** El cambio incluye la verificación que lo respalda.
5. **Revisión contra el plan.** `review-agent` compara el resultado con el plan y
   el PRD, no con una idea general de calidad.
6. **Commit con alcance real.** Convencional, atómico, sin archivos ajenos al
   cambio.
7. **Docs en el mismo cambio.** Si el comportamiento cambió, la doc cambió en el
   mismo commit.
8. **Cierre con checklist.** El ciclo termina cuando el checklist está completo,
   no cuando el código compila.

## Qué no se hace

- Guardar transcripciones del ciclo ni reasoning intermedio.
- Crear una tarea por cada archivo tocado.
- Delegar sin criterio de aceptación.
- Cerrar con tests rojos o con tareas en `pending` sin motivo.

## Memoria opcional

Si el MCP de Lemoria está conectado, el plan y las decisiones se guardan allá y
se recuperan al retomar la tarea en otra sesión o máquina. Sin MCP, el flujo es
el mismo y el contexto vive solo en la sesión de OpenCode.
