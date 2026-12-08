# Verificación del servicio

Cómo demostrar que el servicio está sano.

## Verificación rápida

```bash
./scripts/init.sh
```

## Qué valida `init.sh`

1. Estructura mínima de carpetas presente.
2. `feature_list.json` es JSON válido.
3. No hay más de una feature en `in_progress`.
4. Cada `specs/<feature>/` referenciada en `feature_list.json` tiene los tres archivos.
5. `progress/current.md` y `progress/history.md` existen.

## Verificación de trazabilidad

```bash
./scripts/validate-specs.sh
```

Falla si algún `R<n>` queda sin tarea asociada en `tasks.md`.

## Verificación de CI (en cada PR)

`.github/workflows/ci.yml` corre:

- `markdownlint-cli2` sobre todos los `.md`.
- Validación de JSON sobre `feature_list.json`.
- `scripts/init.sh` y `scripts/validate-specs.sh`.
- Hook reservado para los tests del stack (pendiente de definir).

## Verificación manual antes de merge

El reviewer humano confirma checks de `CHECKPOINTS.md` aplicables.
