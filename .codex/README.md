# .codex/

Configuración específica de Codex CLI. Las reglas de operación del repo viven
en `AGENTS.md` (raíz), que Codex lee automáticamente.

Este directorio solo contiene `config.toml` con ajustes propios del CLI
(modelo, modo de aprobación, etc.). Cualquier regla que deba aplicar a todas
las IAs (Claude, Codex, Aider, Cursor) va en `AGENTS.md` y en los hooks de
Git (`scripts/git-hooks/`), no aquí.
