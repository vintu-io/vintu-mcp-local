# Flujo Git canónico

Idéntico al del paraguas. Cualquier desviación se rechaza en code review.

## Principios

1. `main` es sagrada. Solo se actualiza vía PR aprobada con CI verde.
2. Una rama, un propósito.
3. Commits pequeños y frecuentes.
4. Push temprano a tu rama (es tu backup).

## El ciclo

```bash
# 1. Sincroniza main
git checkout main
git pull origin main

# 2. Crea rama
git checkout -b feat/<feature>

# 3. Trabaja con commits chicos
git add <archivos específicos>
git commit -m "feat(<scope>): <resumen> (cubre R<n>)"

# 4. Sube tu rama
git push -u origin feat/<feature>

# 5. Abre la PR
gh pr create --base main --head feat/<feature> --fill
```

## Tipos de rama

`feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `spec`.

## Si main avanzó

```bash
git fetch origin
git rebase origin/main
# resuelves conflictos
git push --force-with-lease
```

Nunca `--force` puro. Está prohibido.

## Hooks locales de Git

Antes de empezar a trabajar en un clon recién hecho, instala los hooks que
enforcean el flujo:

```bash
./scripts/install-hooks.sh
```

Los hooks aplican a humanos y a cualquier IA. Cubren:

- `pre-commit`: corre `init.sh` y `validate-specs.sh`; aborta si fallan.
- `pre-push`: bloquea push directo a `main` o `master`.
- `commit-msg`: exige formato Conventional Commits.

Si saltas el paso, `init.sh` te avisa con un warning cada vez que lo corres.

## Reglas de protección de `main` en GitHub

- Require a pull request before merging
- Require approvals: 1 mínimo
- Dismiss stale approvals when new commits are pushed
- Require status checks: `ci`
- Require branches to be up to date before merging
- Require conversation resolution before merging
- Do not allow bypassing the above settings
- Allow force pushes: desactivado
- Allow deletions: desactivado

## Para agentes IA

- Nunca `git push origin main` directo.
- Nunca `git push --force` puro. Usa `--force-with-lease`.
- Nunca mergees tu propia PR.
- Antes de cualquier comando destructivo (`reset --hard`, `clean -fd`),
  describe lo que vas a hacer y espera confirmación.
