# CHECKPOINTS.md — Criterios de "estado final correcto"

Criterios contra los que el `reviewer` valida cualquier entregable del servicio.
Si uno falla, el entregable se rechaza.

## Para una feature (`specs/<feature>/`)

- [ ] Existen los tres archivos: `requirements.md`, `design.md`, `tasks.md`.
- [ ] `requirements.md` usa notación EARS con identificadores `R1`, `R2`, ...
- [ ] `design.md` documenta decisiones técnicas y al menos una alternativa
      descartada con su razón.
- [ ] `tasks.md` es una checklist de pasos discretos. Cada `T<m>` indica qué
      `R<n>` cubre.
- [ ] Si la feature implementa parte de un contrato cross-service, `requirements.md`
      lo declara: `Implementa: paraguas:specs/cross/<contract>/ — R1, R2`.

## Para una task completada (`[x]` en tasks.md)

- [ ] Hay código en `src/` que la implementa.
- [ ] Hay al menos un test en `tests/` que la ejercita.
- [ ] El test pasa localmente.
- [ ] Si la task cubre `R<n>`, el test menciona ese identificador en su nombre
      o docstring (ej. `test_R1_token_contains_tenant_id`).

## Para una feature cerrada (`done`)

- [ ] Todas las tasks en `tasks.md` están marcadas `[x]`.
- [ ] Todos los `R<n>` de `requirements.md` tienen al menos un test asociado.
- [ ] La cobertura R↔test está documentada al final de `tasks.md`.
- [ ] `progress/history.md` tiene una entrada cerrando la feature.
- [ ] `feature_list.json` marca la feature como `done`.

## Para una PR del servicio

- [ ] Rama nombrada según convención (`feat/`, `fix/`, `refactor/`, etc.).
- [ ] Descripción usa la plantilla en `.github/PULL_REQUEST_TEMPLATE.md`.
- [ ] CI verde.
- [ ] Al menos una aprobación humana antes del merge.
- [ ] No hay cambios fuera del scope declarado en el título.

## Estado global del servicio

- [ ] No hay más de una feature en `in_progress` en `feature_list.json`.
- [ ] `feature_list.json` es JSON válido.
- [ ] `progress/current.md` referencia la feature activa o declara "sin sesión".
