# Spec Driven Development

SDD en Lemoria es un ciclo de 11 pasos que el orquestador ejecuta y registra en
la memoria de la plataforma. No es un slash command ni una máquina de estados con
tabla propia: el plan es una memoria `procedural`.

## Los 11 pasos

| # | Paso | Artefacto | Tool |
|---|---|---|---|
| 1 | **Recall** | Contexto de decisiones, restricciones y hechos | `memory_context`, `memory_project_brief` |
| 2 | **Discovery** | Solo las preguntas que el contexto no responde | — |
| 3 | **Decisiones** | Una decisión por alternativa, con rationale | `memory_decide` |
| 4 | **Plan INVEST** | UNA memoria `procedural` con `structured_data.tasks` | `memory_store` |
| 5 | **Implement** | Cambios de código delegados por tarea | subagentes |
| 6 | **Test** | Suite y verificación del cambio | `testing-agent` |
| 7 | **Review** | Hallazgos contra el plan y el PRD | `review-agent` |
| 8 | **Commit** | Conventional commit + `Lemoria: <memory-id>` | `github-agent` |
| 9 | **Document** | Docs actualizadas en el mismo cambio | `documentation-agent` |
| 10 | **Consolidate** | Plan actualizado + evento del ciclo | `memory_update`, `memory_store` |
| 11 | **Closing checklist** | Verificación de que nada quedó sin registrar | orquestador |

## El artefacto de plan

El plan es **una sola** memoria `procedural`:

```json
{
  "type": "procedural",
  "title": "Plan: <feature>",
  "content": "Objetivo, contexto y restricciones del ciclo.",
  "structured_data": {
    "tasks": [
      {"title": "...", "status": "pending", "acceptance": "..."},
      {"title": "...", "status": "pending", "acceptance": "..."}
    ]
  }
}
```

Las tareas se actualizan con `memory_update` sobre esa misma memoria, no creando
una nueva por tarea. Al cerrar, todas deben quedar en `done` o con un motivo
explícito.

## Reglas de memoria

1. **Recall antes de preguntar.** Si `memory_context` ya trae la respuesta, no se
   vuelve a preguntar al usuario.
2. **Decidir antes de implementar.** Cada decisión significativa va con
   `memory_decide`; entra como `proposed` y la aprueba una persona.
3. **Sin autoaprobación.** `memory_decide(status="accepted")` falla. No se
   reintenta con otro estado para forzarla.
4. **Hechos verificables.** `semantic` es para lo comprobado; `episodic` para lo
   que pasó; `procedural` para cómo se hace; `decision` para lo elegido.
5. **Pocas memorias, alto valor.** No se guardan transcripciones ni reasoning
   temporal.
6. **Trazabilidad.** El commit referencia la memoria del plan con
   `Lemoria: <memory-id>`.

## Qué se persiste

- El plan y su estado por tarea.
- Las decisiones con alternativas y rationale.
- Restricciones y procedimientos reutilizables.
- Un evento episódico al cerrar el ciclo.

## Qué no se persiste

- Saludos, reasoning intermedio o borradores descartados.
- Secretos, tokens, claves o datos personales.
- Contenido que ya vive en el repo (código, docs): se enlaza, no se duplica.
- Una memoria por cada paso del flujo.

## Retomar tras perder contexto

```text
memory_search("plan <feature>")
```

Eso devuelve la memoria del plan. `memory_history` muestra qué cambió y
`memory_project_brief` da el estado reciente del proyecto. El contexto se
reconstruye desde la plataforma, no desde la sesión anterior.
