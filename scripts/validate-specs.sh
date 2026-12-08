#!/usr/bin/env bash
# validate-specs.sh — verifica trazabilidad R<n> ↔ T<m> en cada feature del servicio.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

shopt -s nullglob
features=(specs/*/)

if [ ${#features[@]} -eq 0 ]; then
  echo "Sin features que validar."
  exit 0
fi

fail=0

for f in "${features[@]}"; do
  name="$(basename "$f")"
  req="$f/requirements.md"
  tasks="$f/tasks.md"

  if [ ! -f "$req" ] || [ ! -f "$tasks" ]; then
    echo "  [SKIP] $name (faltan archivos)"
    continue
  fi

  reqs=$(grep -oE '^R[0-9]+(\.[0-9]+)?' "$req" | sort -u || true)

  missing=""
  for r in $reqs; do
    if ! grep -qE "cubre[[:space:]]+$r[\.\,\)]" "$tasks"; then
      missing="$missing $r"
    fi
  done

  if [ -n "$missing" ]; then
    echo "  [FAIL] $name — requisitos sin tarea asociada:$missing"
    fail=1
  else
    echo "  [ OK ] $name"
  fi
done

if [ $fail -ne 0 ]; then
  echo
  echo "Validación de specs falló. Revisa los features marcados [FAIL]."
  exit 1
fi
