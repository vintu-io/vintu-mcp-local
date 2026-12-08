# Diseño local de vintu-mcp-local

El diseño autoritativo, con el modelo de amenazas, la tabla de errores, las
fases y las alternativas, es el del contrato: paraguas
`specs/cross/mcp-local-subida/design.md`. Aquí solo se anota cómo se reparte
en el código y lo que se decidió al construirlo.

## Módulos

| Módulo | Qué hace | Requisitos |
| --- | --- | --- |
| `config.py` | Carpetas (`--carpeta`, `VINTU_MCP_CARPETAS`), clave (`VINTU_API_KEY`), URL base, modo de pruebas y confirmación | R11, R16, R17, R22 |
| `rutas.py` | Política de rutas: forma, contención antes de existencia, ocultos, enlaces, extensión, apertura comprobada, tamaño y firma | R12 a R15 |
| `nombre.py` | Nombre saneado con el algoritmo de `upload.py` de la pasarela | R5, R6 |
| `idempotencia.py` | `Idempotency-Key` derivada `vml1-` | R6, R7 |
| `api.py` | Cliente HTTP: subida con reintentos, consulta de operación, validación de respuestas | R5, R8, R10, R16, R19, R20 |
| `errores.py` | Sobre de error del MCP remoto y códigos locales | R19, R20 |
| `servidor.py` | Servidor MCP stdio con las dos herramientas, cerrojo, *roots* y elicitación | R3, R4, R9, R10, R12, R21, R22 |
| `registro.py` | Registros en la salida de errores | R24 |
| `cli.py` | Orden `vintu-mcp-local`, `--comprobar` y `--version` | R11, R25 |

## Decisiones locales

- **Se envía el nombre ya saneado.** El programa sanea el último componente de
  la ruta real con el mismo algoritmo que la pasarela, hasta un punto fijo, y
  envía ese nombre en el multipart. Así «el nombre que envía» (R6) y el nombre
  saneado de la huella del servidor son el mismo, y la key nunca choca con otra
  solicitud (`409 IDEMPOTENCY_CONFLICT`).
- **El tipo para el saneado sale de la firma**, que reproduce el primer paso de
  `detect` de la pasarela (PDF, PNG, JPG y, si no, XML). Cuando la pasarela
  admite el archivo, detecta el mismo tipo.
- **Los *roots* se piden solo con la revisión 2025-11-25.** En la 2026-07-28 el
  protocolo prohíbe peticiones del servidor a mitad de llamada y los *roots*
  están deprecados (SEP-2577); se usa solo la configuración, que es la autoridad
  (R12). Una lista vacía o sin rutas `file://` utilizables cuenta como ausencia.
- **La confirmación usa los resolutores del SDK** (`Resolve`/`Elicit`), que
  eligen el transporte según la revisión negociada: petición del servidor en
  2025-11-25 e `InputRequiredResult` en 2026-07-28.
- **`INTERNAL_ERROR` (local)** para un fallo propio inesperado, que la tabla del
  contrato no prevé; nunca lleva texto interno.

## Alternativa descartada

**Enviar el nombre original y sanearlo solo para la key.** Funciona mientras el
algoritmo local coincida con el del servidor, pero entonces el nombre enviado y
el de la key difieren, y el contrato pide que la key use «el nombre que envía».
Enviar el saneado elimina esa diferencia y no cambia lo que Vintu guarda, que
ya es el nombre saneado.
