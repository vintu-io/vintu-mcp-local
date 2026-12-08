#!/usr/bin/env bash
# new-feature.sh — crea la estructura de una nueva feature y la añade a feature_list.json.
# Uso: ./scripts/new-feature.sh <nombre-en-kebab-case>

set -euo pipefail

if [ $# -ne 1 ]; then
  echo "Uso: $0 <nombre-en-kebab-case>"
  echo "Ejemplo: $0 jwt-tenant-id"
  exit 2
fi

NAME="$1"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$ROOT/specs/$NAME"

if [ -d "$DIR" ]; then
  echo "Ya existe: specs/$NAME"
  exit 1
fi

mkdir -p "$DIR"

cat > "$DIR/requirements.md" <<EOF
# Requirements: $NAME

> Notación EARS. Ver docs/specs.md.
> Si esta feature implementa un contrato cross-service del paraguas, declarar aquí:
> Implementa: paraguas:specs/cross/<contract>/ — R<n>, R<m>

## Requisitos

R1. (escribe aquí el primer requisito en patrón EARS)
EOF

cat > "$DIR/design.md" <<EOF
# Design: $NAME

## Contexto

(2-3 párrafos sobre el problema)

## Decisión

(la solución elegida, una frase clara)

## Detalle técnico

- Módulos afectados:
- Estructura de datos:
- Interacciones externas:

## Alternativas consideradas

### Alternativa 1: <nombre>

- Pros:
- Contras:
- Por qué se descartó:

## Consecuencias

- Positivas:
- Negativas (deuda asumida):
- Trabajo derivado:
EOF

cat > "$DIR/tasks.md" <<EOF
# Tasks: $NAME

> Cada T<m> indica entre paréntesis qué R<n> cubre.

- [ ] T1. (descripción) (cubre R1).
- [ ] T2. Test: (descripción del test) (cubre R1).

## Cobertura R↔test

| R | Tests esperados |
| --- | --- |
| R1 | test_R1_... |
EOF

# Añadir a feature_list.json
python3 <<PY
import json
from pathlib import Path

p = Path("feature_list.json")
data = json.loads(p.read_text())
if any(f["name"] == "$NAME" for f in data.get("features", [])):
    print("Ya estaba registrada en feature_list.json.")
else:
    data.setdefault("features", []).append({
        "name": "$NAME",
        "status": "pending",
        "branch": None,
        "pr": None
    })
    p.write_text(json.dumps(data, indent=2) + "\n")
    print("Añadida a feature_list.json con status=pending.")
PY

echo "Creado: specs/$NAME/"
echo "Siguiente paso: rellenar los tres archivos. Cuando spec_author termine,"
echo "cambia el status a 'spec_ready' en feature_list.json y pide aprobación humana."
