# Operación multi-IA

Este repo está diseñado para que distintas IAs (Claude Code, Codex CLI, Aider,
Cursor, etc.) puedan trabajar **sobre la misma base** sin pisarse y sin que
nada se pierda al cambiar entre ellas.

## Principio fundacional

> El repositorio ES el sistema.

Toda la memoria operativa vive en disco y bajo Git. Ninguna IA guarda estado
fuera del repo. Por tanto, cuando una IA termina su sesión y otra empieza,
basta con que la nueva lea los mismos archivos.

## Memoria compartida (lo que cualquier IA debe leer al arrancar)

| Archivo | Para qué |
| --- | --- |
| `AGENTS.md` | Reglas de operación. Fuente única de verdad. |
| `CHECKPOINTS.md` | Criterios de "estado correcto". |
| `feature_list.json` | Cola de features y estado actual. |
| `progress/current.md` | Qué se está haciendo ahora mismo. |
| `progress/history.md` | Bitácora durable de sesiones anteriores. |
| `specs/<feature>/` | Requisitos, diseño y tareas de cada feature. |
| `agents/<rol>.md` | Personalidades disponibles. |
| `src/` y `tests/` | Código y tests del servicio. |

No hay nada más. Si una IA pretende "recordar" algo que no está en estos
archivos, está alucinando.

## Por qué `AGENTS.md` es la fuente única

`AGENTS.md` es el estándar abierto que **todas** las herramientas modernas
leen automáticamente (Codex, Aider, Cursor, GitHub Copilot Workspace).
Claude Code prefiere `CLAUDE.md` pero también lee `AGENTS.md`. Para no
duplicar contenido (y arriesgarnos a que diverja), todo vive en `AGENTS.md`
y `CLAUDE.md` se reduce a un puntero corto que dice "lee `AGENTS.md`".

## Personalidades BMAD: una carpeta, dos consumidores

Las personalidades (`leader`, `spec_author`, `implementer`, `reviewer`) viven
en `agents/`, una carpeta neutral en la raíz del repo.

- **Claude Code** tiene subagentes nativos en `.claude/agents/<rol>.md`.
  Esos archivos son **shims** que apuntan a `agents/<rol>.md`. Si actualizas
  un agente, edita el archivo neutral; el shim no se toca.
- **Codex CLI** y **Aider** no tienen subagentes nativos. Operas
  cargando el contenido de `agents/<rol>.md` en el contexto y adoptando ese
  rol. Cambias de rol cargando otro archivo.
- **Cursor** lee `.cursor/rules/` (no creado por defecto). Si quieres
  habilitarlo, añade shims análogos a los de `.claude/agents/`.

## Cómo cambiar de IA en mitad de una feature

Escenario: estás implementando una feature con Claude Code (vas por la task T3),
te quedas sin créditos, abres Codex CLI en la misma carpeta.

1. Codex CLI lee `AGENTS.md` automáticamente.
2. Tú (o Codex) ejecutas `./scripts/init.sh` y confirmas que el repo está sano.
3. Codex lee `progress/current.md` y ve la feature activa.
4. Codex lee `specs/<feature>/tasks.md` y ve qué tareas están en `[x]` y
   cuáles en `[ ]`. La siguiente por hacer es T4.
5. Codex carga `agents/implementer.md` (el rol activo según el estado de la
   sesión) y continúa por T4.

No hace falta migrar nada. El flujo es idéntico porque las reglas duras
(commit message format, no push a main, etc.) están en los hooks de Git, no
en la config de cada IA.

## Hooks de Git: el blindaje común

Las reglas que **no se negocian** (no push a main, formato de commit, integridad
del repo, validación de specs) viven en `.git/hooks/`, instaladas localmente
desde `scripts/git-hooks/` con `./scripts/install-hooks.sh`.

Esto significa que da igual qué IA esté operando: el commit se valida igual,
el push se bloquea igual. Si una IA intenta saltarse el flujo, el hook le
devuelve un error y para.

**Importante**: los hooks viven en `.git/hooks/`, que no se versiona. Cada vez
que clones el repo, ejecuta `./scripts/install-hooks.sh` para instalarlos.
`init.sh` te avisará si faltan.

## Lo que cada IA aporta (y dónde es indiferente)

| Aspecto | Diferente entre IAs | Manejado por |
| --- | --- | --- |
| Modelo (Claude vs GPT, etc.) | Sí | Config propia de cada CLI |
| Permisos de filesystem | Sí | Config propia |
| Subagentes nativos | Solo Claude Code | Shims en `.claude/agents/` |
| Lectura de instrucciones | Casi idéntico | `AGENTS.md` unificado |
| Estado del trabajo | **Idéntico** | Archivos en disco |
| Reglas de Git | **Idéntico** | Hooks en `.git/hooks/` |
| Personalidades BMAD | **Idéntico** | `agents/` neutral |

## Recomendaciones operativas

1. **Cierra siempre con bitácora.** Antes de terminar tu sesión, escribe en
   `progress/history.md` qué hiciste y dónde quedó. La siguiente IA (o tú con
   otra IA) lo lee de primero.
2. **Si dudas, lee.** No supongas el estado: `progress/current.md`,
   `tasks.md`, `feature_list.json` son la verdad.
3. **No edites `agents/*.md` desde una herramienta sin coordinar.** Esos
   archivos los leen todas las IAs. Cambiarlos sin avisar puede romper
   sesiones en curso en otras herramientas.
4. **Si añades una IA nueva**, crea su carpeta de adaptadores (`.aider/`,
   `.cursor/`, etc.) con shims, pero **no dupliques reglas**. Todo apunta a
   `AGENTS.md` y `agents/`.
