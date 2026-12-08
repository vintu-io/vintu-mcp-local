# Convenciones

## Markdown

- Encabezados ATX (`#`, `##`), sentence case.
- Líneas ≤ 100 caracteres salvo bloques de código o tablas.
- Listas con guion.
- Bloques de código con lenguaje declarado.
- Sin emojis.

## Tests

- Nombres incluyen el `R<n>` que cubren cuando el stack lo permita
  (ej. `test_R1_token_contains_tenant_id`).
- Estructura de `tests/` espejo de `src/`.
- Cada test tiene un `assert` claro; nada de tests que solo "no explotan".

## Naming

- Features en `specs/`: kebab-case (`jwt-tenant-id`).
- Ramas: `<tipo>/<resumen-corto>` (ver `docs/git-workflow.md`).

## Commits

```text
<tipo>(<scope>): <resumen, ≤72 chars>

<cuerpo opcional>

Refs: R<n>, #issue, etc.
```

## Mensajes para agentes IA

- Tono profesional, español neutral.
- Al reportar trabajo terminado, usar pasado o pasivo.
- Rutas siempre relativas al repo.
