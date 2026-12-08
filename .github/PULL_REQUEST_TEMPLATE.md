# Pull Request

## Tipo de cambio

- [ ] feat — implementación de nueva feature
- [ ] fix — corrección de bug
- [ ] refactor — reorganización sin cambio de comportamiento
- [ ] test — solo tests
- [ ] docs — solo documentación
- [ ] chore — mantenimiento (CI, deps, scripts)
- [ ] spec — spec nueva o modificada

## Feature asociada

- Carpeta: `specs/<feature>/`
- Estado anterior: pending / spec_ready / approved / in_progress
- Estado tras esta PR: spec_ready / in_progress / done

## R<n> cubiertos por esta PR

| R | Test |
| --- | --- |
| R1 | test_R1_... |
| R2 | test_R2_... |

## Descripción

Explica el "por qué", no solo el "qué".

## Checklist (de CHECKPOINTS.md)

- [ ] `./scripts/init.sh` termina verde.
- [ ] `./scripts/validate-specs.sh` pasa.
- [ ] Si toqué `tasks.md`, todas las marcadas `[x]` tienen su test pasando.
- [ ] Si la feature pasa a `done`, la tabla R↔test al final de `tasks.md` está completa.
- [ ] Rama con prefijo válido (`feat/`, `fix/`, etc.).
- [ ] Commits siguen Conventional Commits.

## Aprobación humana

- [ ] Aprobador asignado: ____________________

## Cómo se verificó

```text
$ ./scripts/init.sh
(salida)

$ ./scripts/validate-specs.sh
(salida)

$ <comando de tests del stack>
(salida)
```
