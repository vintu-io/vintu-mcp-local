# Arquitectura del servicio

Visión técnica del servicio. Vive aquí, no en el paraguas.

## Stack

- Python `>=3.10,<3.14`, gestionado con `uv` (`uv.lock` con versiones exactas).
- SDK `mcp` 2.3.x (`MCPServer`, transporte stdio), `httpx` y `truststore`.
- Sin puerto, sin base de datos y sin estado en disco: el programa lo lanza el
  cliente MCP con `uvx vintu-mcp-local@<versión>` y habla por stdin/stdout.

## Capas

- `src/vintu_mcp_local/` — el programa (módulos descritos en
  `specs/mcp-local-subida/design.md`).
- `tests/` — pruebas unitarias y de integración por stdio contra un doble de la
  API validado con `openapi/v1.json`.

## Contratos hacia afuera

- Consume la API pública de Vintu: `POST /v1/comprobantes` y
  `GET /v1/operaciones/{id}`, tal como están en producción. Copia fijada del
  OpenAPI en `openapi/v1.json` (procedencia en `openapi/source.json`).
- Contrato cross-service: paraguas `specs/cross/mcp-local-subida/`.
- Errores con el mismo sobre que el MCP remoto (`mcp.vintu.io`):
  `{"error":{"codigo","mensaje","id_peticion","reintentar_en"?}}`.

## Decisiones técnicas

Las decisiones locales se documentan en cada `specs/<feature>/design.md`. Las
decisiones que impactan al portfolio entero se elevan al paraguas como ADR.
