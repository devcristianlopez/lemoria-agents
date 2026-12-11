# Cómo trabaja el agente

`lemoria` es el único agente y el `default_agent`. No hay flujo fijo ni
delegación por defecto: recibe la tarea, decide el camino según su tamaño y
carga la skill que aplica. Las skills aportan el método de cada dominio; el
agente aporta el criterio de cuándo usarlas y cómo cerrar.

## Principios

1. **Entender antes de preguntar.** Si la respuesta está en el repo, se lee; al
   usuario solo se le pregunta lo que falta.
2. **Una skill cuando aplica, no todas.** El host lista las skills con nombre y
   descripción; el agente carga la que corresponde a la tarea.
3. **Plan corto para cambios multi-paso.** El plan vive en la respuesta, no en un
   archivo, y se ejecuta en el orden que el agente elige.
4. **Editar directo.** El agente tiene permiso de shell y de edición: no delega
   como paso obligatorio.
5. **Verificar antes de cerrar.** Evidencia antes que afirmaciones.

## El plan corto

Para un cambio chico el plan es mental: se hace, se prueba y se reporta. Para un
feature de varios pasos, el agente escribe un plan breve en la respuesta con
estos campos:

| Campo | Contenido |
|---|---|
| Objetivo | Qué tiene que pasar para que la tarea esté hecha |
| Restricciones | Lo que no se puede tocar y por qué |
| Pasos | Qué se hace, en el orden elegido |
| Verificación | Qué comando o test prueba cada paso |

El plan no se convierte en un artefacto versionado ni en una máquina de estados.
Si el alcance cambia a mitad de camino, se actualiza en la conversación.

## Verificar

- Se corre el comando más angosto que prueba el cambio (un test, un lint, un
  `curl`) y se lee la salida.
- Un check que falla se arregla o se reporta; no se declara éxito sin correrlo.
- Los tests nuevos acompañan al comportamiento nuevo en el mismo cambio.

## Commits y docs

- Conventional commit, atómico, con el alcance real del cambio.
- Si el comportamiento visible cambió, la doc cambia en el mismo commit.
- Si hay memoria conectada, el commit lleva `Lemoria: <memory-id>`.

## Memoria opcional

Si el MCP de Lemoria está conectado, el agente recupera contexto antes de
planificar (`memory_context`) y guarda decisiones y procedimientos después
(`memory_decide`, `memory_store`). Sin MCP el método es el mismo y el contexto
vive solo en la sesión de OpenCode.

## Qué no se hace

- Guardar transcripciones del trabajo ni reasoning intermedio.
- Cargar todas las skills para "estar cubierto".
- Delegar en un subagente como paso por defecto.
- Cerrar con tests rojos o con pasos sin verificar.
