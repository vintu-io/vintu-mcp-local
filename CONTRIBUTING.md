# Cómo contribuir

Flujo Git estricto: ramas, PRs y revisión humana antes de cada merge. Nunca
push directo a `main`.

## Flujo en una página

```text
1. git checkout main && git pull origin main
2. git checkout -b <tipo>/<resumen-corto>
3. trabajas (preferiblemente sobre una feature ya en spec_ready)
4. commits frecuentes con mensaje claro
5. git push -u origin <tipo>/<resumen-corto>
6. abres PR contra main
7. CI verde + reviewer humano aprueba
8. squash & merge; borras la rama
```

## Naming de ramas

| Prefijo | Para qué | Ejemplo |
| --- | --- | --- |
| `feat/` | Implementación de nueva feature | `feat/jwt-tenant-id` |
| `fix/` | Corrección de bug | `fix/jwks-refresh-timeout` |
| `refactor/` | Reorganización sin cambio de comportamiento | `refactor/extract-token-validator` |
| `test/` | Solo tests | `test/jwt-validation-edge-cases` |
| `docs/` | Solo documentación | `docs/update-specs-readme` |
| `chore/` | Mantenimiento (CI, deps, scripts) | `chore/bump-ci-actions` |
| `spec/` | Spec nueva o modificada | `spec/jwt-tenant-id` |

## Convención de commits

```text
<tipo>(<scope>): <resumen en presente, ≤72 chars>

<cuerpo opcional, en español>

Refs: <R<n> que cubre, issue, PR>
```

Ejemplos:

- `feat(jwt): añade claim tenant_id al payload (cubre R1)`
- `test(jwt): test 401 sin tenant_id (cubre R2)`
- `spec(jwt): formaliza requirements en EARS`

## Antes de abrir el PR

```bash
./scripts/init.sh
./scripts/validate-specs.sh
# y los comandos de test que aplique el stack que se elija
```

## La PR

Usa la plantilla en `.github/PULL_REQUEST_TEMPLATE.md`. Incluye:

- Tipo de cambio.
- Feature asociada (carpeta `specs/<feature>/` y archivo `feature_list.json`).
- Lista de `R<n>` cubiertos y sus tests.
- Checklist de `CHECKPOINTS.md`.
- Aprobación humana requerida (sí/no y de quién).

## Tras el merge

El `leader` actualiza `feature_list.json` y `progress/history.md`.

## Reglas de protección de `main` en GitHub

Settings → Branches → Branch protection rule:

- Require a pull request before merging
- Require approvals: 1 mínimo
- Dismiss stale approvals when new commits are pushed
- Require status checks: `ci`
- Require branches to be up to date before merging
- Require conversation resolution before merging
- Do not allow bypassing the above settings
- Allow force pushes: desactivado
- Allow deletions: desactivado
