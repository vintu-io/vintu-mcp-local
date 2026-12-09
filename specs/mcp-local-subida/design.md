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

## Precisiones sobre el contrato

Decisiones donde el contrato no entra en detalle, o se aplica de forma más
estricta. Ninguna amplía lo que el programa puede leer ni cambia el servidor.

- **Contención léxica antes de tocar el disco o la red** (hallazgos 1 y 2 de
  T16). La ruta pedida no puede llevar ningún componente `..`, y su forma
  normalizada tiene que estar dentro de una carpeta configurada (tal como se
  escribió o como ruta real) **antes** de cualquier `realpath`, `stat` u `open`.
  Así una ruta que sale y vuelve a entrar no sirve de oráculo de existencia, y
  una UNC de otro servidor no provoca una conexión SMB o WebDAV. Después siguen
  la resolución real, la contención real y el resto de comprobaciones.
- **Raíz de un volumen montado** (`/mnt/d`, `/Volumes/Disco`): se rechaza como
  carpeta con `os.path.ismount`, igual que la raíz del sistema.
- **La pregunta de confirmación lleva un prefijo del SHA-256** (hallazgo 3 de
  T16). Con la revisión 2026-07-28 el SDK solo acepta la respuesta si la
  pregunta se repite idéntica en la ronda siguiente; si el contenido cambió,
  aunque no el tamaño, se vuelve a preguntar.
- **`409 IDEMPOTENCY_CONFLICT`** se registra como defecto
  (`evento=defecto_idempotencia`, nivel ERROR) y el mensaje sugiere
  `nuevo_intento`, como pide la tabla del contrato.
- **Carpeta personal:** se rechaza también cualquier carpeta que la **contenga**
  (`/home`, `C:\Users`), no solo `~`; si no, `~/.ssh` quedaría dentro.
- **`--carpeta` sustituye a `VINTU_MCP_CARPETAS`**: si se pasa alguna, la
  variable se ignora (no se suman).
- **Componentes ocultos medidos contra la carpeta configurada**, no contra el
  *root* que la recorta: un *root* que sea él mismo una carpeta oculta no la
  hace admisible.
- **Formas de Windows añadidas:** además de las del contrato, se rechazan los
  componentes que acaban en punto o espacio (Windows los quita: `x.pdf.` abriría
  `x.pdf`), los caracteres no válidos en Windows y las rutas relativas a una
  unidad (`C:x.pdf`, `\x.pdf`).
- **macOS distingue mayúsculas en la comparación** aunque su sistema de archivos
  no lo haga: una ruta con otra capitalización se rechaza (falla cerrada).
- **Herramienta desconocida:** `NOT_FOUND`, como el MCP remoto.
- **`INTERNAL_ERROR` (local)** para un fallo propio; con la confirmación activa,
  cualquier fallo durante la subida responde `CONFIRMATION_UNAVAILABLE`.
- **Código de error de la API:** se acepta cualquier código con forma
  `[A-Z][A-Z0-9_]+`, no solo la enumeración del OpenAPI fijado, para no romper
  el programa si la API añade uno; la deriva la avisa el trabajo semanal.
- **`motivo`** de la operación se exige con forma de código (`[a-z][a-z0-9_]*`);
  un texto libre se trata como respuesta inesperada (R21).
- **La operación se devuelve con los valores de la API tal cual** (sin
  reformatear instantes), sin `enlaces` y con los campos opcionales a `null`.
- **Plazo de cada intento:** el plazo total de 150 s también corta el intento en
  curso; cada intento tiene además límites de conexión (10 s) y de lectura y
  escritura (60 s).
- **La confirmación lee el archivo dos veces** (al preguntar y al subir) y
  queda ligada a su SHA-256: con la revisión 2025-11-25, si el archivo cambia
  entre la pregunta y la subida no se sube (`CONFIRMATION_UNAVAILABLE`); con la
  2026-07-28 se vuelve a preguntar con la huella nueva.
- **Comparación del OpenAPI:** no poder descargarlo o leerlo sale con código 2 y
  no abre aviso; solo una diferencia real (código 1) lo abre.

## Deuda conocida (para L2)

- **Carrera con un directorio padre** sustituido por un enlace entre
  `realpath(strict)` y la apertura (caso A3, que exige un agente con shell en el
  equipo). La comprobación de la ruta real del descriptor tras abrir queda para
  L2.
- ~~`uvx vintu-mcp-local@0.1.0` resuelve los rangos de `pyproject.toml`, no el
  lock.~~ Resuelto en L2; ver «Publicación (L2)».

## Publicación (L2)

- **Dependencias directas fijadas a la versión exacta** del lock: `mcp==2.3.0`,
  `httpx==0.29.0` y `truststore==0.10.5` (deuda 7b). `uvx` no lee `uv.lock`, así que
  con un rango una versión nueva de cualquiera de las tres correría en el equipo
  del contador, con acceso a sus carpetas y a su clave, sin haber pasado por la
  CI. Son las tres que tocan la superficie sensible: el protocolo, el cliente
  HTTP y la verificación TLS. `tests/test_version.py` exige que coincidan con el
  lock. Como `uvx` aísla cada herramienta en su propio entorno, fijar las
  versiones no provoca conflictos con otros paquetes del usuario.
- **Las transitivas no se fijan** (pydantic, anyio, starlette, uvicorn, pyjwt,
  cryptography…): quedan con los rangos que declara cada paquete. Fijar el árbol
  entero en los metadatos, con marcadores por plataforma, obligaría a publicar
  una versión cada vez que cambia una dependencia indirecta y acopla el paquete
  a la resolución de un solo momento. **Riesgo asumido (A7):** una versión
  maliciosa de una transitiva, publicada después de la nuestra, entraría en una
  instalación nueva. La mitigación que puede documentar la guía (L3) para quien
  quiera reproducibilidad total es `uvx --exclude-newer <fecha> vintu-mcp-local@0.1.0`,
  que no instala nada publicado después de esa fecha. Se revisa en cada versión.
- **Publicación de confianza** desde `.github/workflows/publicar.yml`:
  - lo lanza una etiqueta `vX.Y.Z` o se lanza a mano;
  - comprueba que el commit esté en `main` y que la versión coincida con la etiqueta y
    con `__version__`; pasa las pruebas y construye;
  - el trabajo de publicación solo tiene `id-token: write`, espera la aprobación del
    entorno `pypi` y publica con `pypa/gh-action-pypi-publish` fijado por SHA, con
    atestaciones PEP 740.
  - Sin secretos. Pasos para el humano en `docs/publicacion.md`.

## Alternativa descartada

**Enviar el nombre original y sanearlo solo para la key.** Funciona mientras el
algoritmo local coincida con el del servidor, pero entonces el nombre enviado y
el de la key difieren, y el contrato pide que la key use «el nombre que envía».
Enviar el saneado elimina esa diferencia y no cambia lo que Vintu guarda, que
ya es el nombre saneado.
