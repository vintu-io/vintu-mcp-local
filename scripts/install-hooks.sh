#!/usr/bin/env bash
# install-hooks.sh — instala los hooks de Git locales que enforcean el flujo
# del arnés. Aplica a cualquier IA o humano que opere en este clon.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d .git ]; then
  echo "Este script debe ejecutarse desde un clon de Git (no se encontró .git/)."
  exit 1
fi

SRC_DIR="scripts/git-hooks"
DST_DIR=".git/hooks"

if [ ! -d "$SRC_DIR" ]; then
  echo "No existe $SRC_DIR. Repo mal formado."
  exit 1
fi

installed=0
for hook in pre-commit pre-push commit-msg; do
  src="$SRC_DIR/$hook"
  dst="$DST_DIR/$hook"
  if [ -f "$src" ]; then
    cp "$src" "$dst"
    chmod +x "$dst"
    echo "  ✓ instalado: $hook"
    installed=$((installed + 1))
  fi
done

if [ "$installed" -eq 0 ]; then
  echo "  No había hooks en $SRC_DIR/. Nada que instalar."
  exit 1
fi

echo
echo "[install-hooks] $installed hook(s) instalado(s)."
echo "                Para desinstalar: rm .git/hooks/{pre-commit,pre-push,commit-msg}"
