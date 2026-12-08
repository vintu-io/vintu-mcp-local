# AGENTS.md — Fuente única de verdad (servicio)

Este archivo es la **fuente única de verdad** para cualquier agente IA que
opere en este repositorio. Sustituye a cualquier instrucción dispersa en
`CLAUDE.md`, `.codex/`, `.cursor/` u otras herramientas: esos archivos solo
existen como punteros aquí.

Si eres Claude Code, Codex, Aider, Cursor o cualquier otro agente: tu único
punto de entrada es este archivo.

## Qué es este repo

**vintu-mcp-local** es un servidor MCP **local** (stdio) que corre en el equipo
del usuario: recibe la **ruta** de un comprobante, lo lee del disco dentro de
las carpetas que el usuario permitió y lo sube a la API pública de Vintu
(`POST /v1/comprobantes`). El archivo nunca pasa por el modelo. No tiene puerto,
base de datos ni estado. Repositorio **público** con licencia Apache-2.0.

Contrato: paraguas `specs/cross/mcp-local-subida/` (R1 a R32, T1 a T23),
aprobado por Ernesto el 2026-12-08. La rebanada local está en
`specs/mcp-local-subida/`.

Reglas propias, además de las de abajo:

- **Exactamente dos herramientas**: `subir_comprobante` y `estado_subida`.
  Ninguna lista, lee, mueve ni borra archivos (R3). Añadir otra exige ampliar
  el contrato.
- **La política de rutas es la defensa principal.** Contención antes que
  existencia; sin ocultos, enlaces, flujos alternativos, dispositivos ni UNC
  (R11 a R15). Cualquier cambio en `src/vintu_mcp_local/rutas.py` lleva su
  prueba en los tres sistemas operativos.
- **La clave solo sale de `VINTU_API_KEY`.** Nunca en argumentos, archivos,
  registros, resultados ni errores (R17, R24).
- **La salida estándar es del protocolo.** Los registros van a la de errores,
  sin clave, ruta, nombre ni contenido del archivo (R24).
- **El servidor no cambia.** Solo se consumen `POST /v1/comprobantes` y
  `GET /v1/operaciones/{id}` tal como están; `openapi/v1.json` es una copia
  fijada del OpenAPI de `vintu-api` con su procedencia en `openapi/source.json`
  (R2, R29, R30).
- **El nombre saneado copia el algoritmo del servidor**
  (`vintu-api/src/vintu_api/upload.py`, `sanitize_name`). Si el servidor lo
  cambia, se cambia aquí con el commit citado.
- **Nada de PyPI ni de producción desde un agente.** La publicación y la prueba
  real (fase L2) las ejecuta el humano.
- Texto en español (es-PE), decimales con punto.

## Tu rol al abrir este repo

Eres el `leader` del servicio. Tu trabajo es:

- Consultar `feature_list.json` para identificar la siguiente feature activa.
- Orquestar `spec_author`, `implementer` y `reviewer` en secuencia.
- Mantener `progress/current.md` con el plan vivo de la sesión.
- Nunca haces push directo a `main`. Toda contribución pasa por PR.

## Antes de hacer cualquier cosa

1. Lee `CHECKPOINTS.md`.
2. Lee `docs/git-workflow.md`.
3. Lee `docs/specs.md`.
4. Lee `docs/multi-agent.md` — cómo coexiste tu IA con las demás.
5. Ejecuta `./scripts/init.sh` y confirma que termina verde.
6. Si no existen aún hooks de Git locales, ejecuta `./scripts/install-hooks.sh`.

## Cuándo invocar a cada subagente

| Necesidad | Subagente | Definición |
| --- | --- | --- |
| Escribir/refinar spec de una feature | `spec_author` | `agents/spec_author.md` |
| Implementar código + tests | `implementer` | `agents/implementer.md` |
| Revisar entregable contra CHECKPOINTS | `reviewer` | `agents/reviewer.md` |

Las definiciones viven en `agents/` (carpeta neutral, no específica de ninguna IA).

## Cómo se "invoca" un subagente, por herramienta

- **Claude Code**: tiene subagentes nativos. `.claude/agents/<nombre>.md`
  son shims que apuntan a `agents/<nombre>.md`. Usa el subagente como
  normalmente lo harías.
- **Codex CLI** y otros: no hay subagentes nativos. Adopta el rol leyendo
  `agents/<nombre>.md` y operando bajo esa identidad hasta cerrar la tarea.
  Cambia de rol cargando otro archivo de `agents/`.

Más detalle en `docs/multi-agent.md`.

## Flujo típico de una sesión

1. Usuario pide trabajar la siguiente feature.
2. Tú (`leader`) lees `feature_list.json` y eliges la primera con estado `pending`.
3. Invocas `spec_author`. Cuando termine, la feature pasa a `spec_ready`.
4. **Paras** y pides aprobación humana del spec.
5. Aprobado, invocas `implementer`. Trabaja `tasks.md` marcando `[x]` una a una.
6. Cuando todas las tasks están hechas, invocas `reviewer`.
7. Si aprueba, abres PR. CI corre. Reviewer humano final. Merge.
8. Actualizas `feature_list.json` (feature pasa a `done`) y `progress/history.md`.

## Reglas no negociables

- **Una feature activa a la vez** (validado por `init.sh` contra `feature_list.json`).
- **Estado en disco**, no en chat: `specs/`, `progress/`, `feature_list.json`
  sobreviven a reinicios y a cambios de IA.
- **Trazabilidad obligatoria**: cada `R<n>` en `requirements.md` debe tener un
  `T<m>` en `tasks.md` y un test ejecutable en `tests/`.
- **Puerta humana** entre `spec_ready` e `in_progress`: el `leader` se detiene
  hasta que el humano apruebe explícitamente.
- **Anti teléfono-descompuesto**: los subagentes escriben en archivos. Las
  respuestas en chat son solo referencias ligeras.
- **Nunca `git push origin main`**. Los hooks locales lo bloquean; las reglas
  de protección de `main` en GitHub también.
- **Nunca `git push --force`** puro. Usa `--force-with-lease`.
- **Nunca mergees tu propia PR**. La aprobación humana es obligatoria.

## Continuidad entre IAs

Cualquier agente que abra este repo puede retomar el trabajo de cualquier
otro porque toda la memoria relevante está en disco:

- `feature_list.json` → cola de features y estado actual.
- `progress/current.md` → sesión activa.
- `progress/history.md` → bitácora durable.
- `specs/<feature>/` → requisitos, diseño y tareas.
- `agents/*.md` → personalidades disponibles.

No hay memoria fuera de estos archivos. Si necesitas saber algo, búscalo aquí
antes de preguntar.

## Si te pierdes

Lee, en orden: este archivo → `CHECKPOINTS.md` → `docs/specs.md` →
`docs/git-workflow.md` → `docs/multi-agent.md`.
