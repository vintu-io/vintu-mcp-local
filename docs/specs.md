# Proceso Spec-Driven Development (interno del servicio)

Mismo formato de tres archivos que en el paraguas, aplicado a features internas.

## Los tres archivos por feature

Cada `specs/<feature>/` contiene exactamente tres archivos.

### `requirements.md` (notación EARS)

Cada requisito se identifica como `R<n>` y sigue una de las plantillas EARS:

| Patrón | Forma |
| --- | --- |
| Ubicuo | El sistema deberá `<acción>`. |
| Por evento | Cuando `<trigger>`, el sistema deberá `<acción>`. |
| Por estado | Mientras `<estado>`, el sistema deberá `<acción>`. |
| Condicional | Si `<condición>`, entonces el sistema deberá `<acción>`. |
| Opcional | Donde `<feature está activa>`, el sistema deberá `<acción>`. |

Si la feature implementa un contrato cross-service, se declara al inicio:

```text
> Implementa: paraguas:specs/cross/auth-billing-tokens/ — R1, R2
```

### `design.md`

Decisiones técnicas locales, con al menos una alternativa descartada. Si una
decisión afecta al portfolio, se eleva como ADR al paraguas.

### `tasks.md`

Checklist discreta. Cada `T<m>` indica el `R<n>` que cubre:

```markdown
- [ ] T1. Implementar middleware de validación (cubre R2).
- [ ] T2. Test: 401 si falta el claim (cubre R2).
```

## Puerta de aprobación humana

Tras escribir los tres archivos, `spec_author` marca la feature como
`spec_ready` en `feature_list.json`. El `leader` se detiene. El humano lee y
aprueba (o pide cambios).

Solo después de "aprobado" el `implementer` empieza a tocar `src/` y `tests/`.

## Estados de una feature

```text
pending → spec_ready → approved → in_progress → done
              ↑              ↑           ↓
              └──── changes_requested ────┘
```

## Trazabilidad obligatoria

Al final de `tasks.md`, una tabla de cobertura:

```markdown
## Cobertura R↔test

| R | Tests |
| --- | --- |
| R1 | test_R1_token_contains_tenant_id |
| R2 | test_R2_rejects_without_tenant_id |
```

El `reviewer` rechaza si un `R<n>` queda sin test.
