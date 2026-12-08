#!/usr/bin/env bash
# init.sh — verificación del repo de servicio.
# Pensado para correr con cualquier IA o humano: valida las reglas del repo,
# no las de una herramienta concreta.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

ok()   { printf "  \033[32m✓\033[0m %s\n" "$1"; }
warn() { printf "  \033[33m!\033[0m %s\n" "$1"; }
fail() { printf "  \033[31m✗\033[0m %s\n" "$1"; exit 1; }
info() { printf "\n\033[1m%s\033[0m\n" "$1"; }

info "Verificando estructura mínima"
for d in docs specs progress src tests agents .github/workflows scripts scripts/git-hooks; do
  [ -d "$d" ] || fail "Falta carpeta: $d"
done
ok "Carpetas base presentes"

for f in README.md AGENTS.md CLAUDE.md CHECKPOINTS.md CONTRIBUTING.md feature_list.json; do
  [ -f "$f" ] || fail "Falta archivo: $f"
done
ok "Archivos raíz presentes"

info "Verificando fuente única de verdad (AGENTS.md)"
if ! grep -q "Fuente única de verdad" AGENTS.md; then
  warn "AGENTS.md no parece ser la fuente única. Revisa docs/multi-agent.md."
fi
ok "AGENTS.md presente"

info "Validando feature_list.json"
if command -v jq >/dev/null 2>&1; then
  jq empty feature_list.json >/dev/null || fail "JSON inválido en feature_list.json"
else
  python3 -c "import json; json.load(open('feature_list.json'))" \
    || fail "JSON inválido en feature_list.json"
fi
ok "JSON válido"

info "Verificando una-feature-a-la-vez"
if command -v jq >/dev/null 2>&1; then
  in_progress=$(jq '[.features[] | select(.status=="in_progress")] | length' feature_list.json)
else
  in_progress=$(python3 -c "import json; print(sum(1 for f in json.load(open('feature_list.json')).get('features',[]) if f.get('status')=='in_progress'))")
fi
if [ "$in_progress" -gt 1 ]; then
  fail "Hay $in_progress features en in_progress. Solo una a la vez."
fi
ok "Features en in_progress: $in_progress"

info "Verificando features registradas vs carpetas en specs/"
if command -v jq >/dev/null 2>&1; then
  registered=$(jq -r '.features[].name' feature_list.json)
else
  registered=$(python3 -c "import json; [print(f['name']) for f in json.load(open('feature_list.json')).get('features',[])]")
fi

for f in $registered; do
  if [ ! -d "specs/$f" ]; then
    fail "Feature '$f' está en feature_list.json pero no existe specs/$f/"
  fi
  for file in requirements.md design.md tasks.md; do
    [ -f "specs/$f/$file" ] || fail "Falta specs/$f/$file"
  done
  ok "Feature completa: $f"
done

[ -z "$registered" ] && ok "Sin features todavía (OK para repo nuevo)"

info "Verificando progress/"
for f in current.md history.md; do
  [ -f "progress/$f" ] || fail "Falta progress/$f"
done
ok "progress/ presente"

info "Verificando agentes neutrales"
for a in leader spec_author implementer reviewer; do
  [ -f "agents/$a.md" ] || fail "Falta agente neutral: agents/$a.md"
done
ok "Agentes BMAD presentes en agents/"

if [ -d .claude/agents ]; then
  for a in leader spec_author implementer reviewer; do
    if [ -f ".claude/agents/$a.md" ]; then
      if ! grep -q "agents/$a.md" ".claude/agents/$a.md"; then
        warn "Shim .claude/agents/$a.md no apunta a agents/$a.md"
      fi
    fi
  done
  ok "Shims de Claude Code presentes"
else
  ok "Sin shims de Claude Code (OK si no usas Claude Code)"
fi

info "Verificando hooks de Git locales"
if [ -d .git ]; then
  missing=0
  for h in pre-commit pre-push commit-msg; do
    if [ ! -x ".git/hooks/$h" ]; then
      missing=$((missing + 1))
    fi
  done
  if [ "$missing" -gt 0 ]; then
    warn "$missing hook(s) de Git no instalados. Ejecuta: ./scripts/install-hooks.sh"
  else
    ok "Hooks de Git instalados"
  fi
else
  ok "No es un clon de Git todavía (OK para template)"
fi

info "TODO VERDE"
