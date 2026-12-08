# Requisitos federados de vintu-mcp-local

Implementa: paraguas:specs/cross/mcp-local-subida/ — R2 a R17, R19 a R22, R24
a R26 y R28 a R30. Contrato aprobado por Ernesto el 2026-12-08, con las
decisiones al final de su `design.md` (P1 a P9). Esta rebanada conserva el
texto y la numeración del contrato y no abre otra puerta de aprobación. Los
requisitos de gobierno, guía, clientes y prueba real (los números 1, 18, 23,
27, 31 y 32) se cumplen fuera de este repositorio.

R2. El MCP remoto `mcp.vintu.io` deberá seguir ofreciendo solo herramientas de lectura, y este contrato deberá cumplirse sin cambiar `vintu-api`, CPS ni vintu-docs; si una fase necesita un cambio en el servidor, el equipo deberá detenerla y ampliar este contrato antes de hacerlo.

R3. Cuando un cliente MCP pida la lista de herramientas, el programa local deberá ofrecer exactamente `subir_comprobante` y `estado_subida`, sin ninguna que liste directorios, lea, mueva, renombre o borre archivos, ni que devuelva el contenido de un archivo.

R4. El programa deberá anotar `subir_comprobante` con `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true` y `openWorldHint=false`, y `estado_subida` con `readOnlyHint=true`, `destructiveHint=false`, `idempotentHint=true` y `openWorldHint=false`, y describir en `subir_comprobante` que envía el archivo a la cuenta de Vintu y que un PDF o una imagen puede consumir cuota.

R5. Cuando se invoque `subir_comprobante` con `ruta` y `empresa_ruc`, el programa deberá enviar a `POST /v1/comprobantes` exactamente los bytes leídos y comprobados del archivo, con su nombre y el RUC, y devolver la operación de la API más el nombre, el tamaño, el tipo y el SHA-256 del archivo, sin devolver nunca su contenido ni la ruta completa.

R6. Cuando el programa prepare una subida, deberá derivar la `Idempotency-Key` como `vml1-` seguido del SHA-256 hexadecimal de un JSON canónico con el RUC, el SHA-256 del archivo, el nombre que envía y el número de intento, de modo que el mismo archivo, con el mismo nombre y para la misma empresa, produzca siempre la misma key.

R7. Si el usuario pide expresamente volver a subir un archivo cuya operación terminó `fallida` o `rechazada`, entonces `subir_comprobante` deberá aceptar un `nuevo_intento` entero de 2 a 20 que cambie la key derivada, y la descripción deberá decir que solo se usa en ese caso.

R8. Si la API no responde o responde 408, `409 IDEMPOTENCY_IN_PROGRESS`, 429 o 503, entonces el programa deberá reintentar con la misma key, esperando lo que diga `Retry-After` (o 2 s, 4 s y 8 s si no lo dice), hasta tres reintentos y un plazo total de 150 s. Agotado el plazo, deberá devolver el último error con `reintentar_en`, y nunca reintentar con otra key.

R9. Mientras una subida esté en vuelo, el programa deberá retener cualquier otra llamada a `subir_comprobante` del mismo proceso hasta que la primera termine, de modo que haya como máximo una subida en curso por proceso.

R10. Cuando se invoque `estado_subida` con `id_operacion`, el programa deberá validar localmente que sea un UUID y consultar `GET /v1/operaciones/{id}` con una URL construida solo a partir de la base configurada y ese UUID. Si se pasa `esperar_segundos` (de 0 a 60), deberá repetir la consulta con esperas crecientes desde 2 s hasta que la operación sea final o venza ese plazo.

R11. El programa deberá leer las carpetas permitidas solo de la configuración explícita (`VINTU_MCP_CARPETAS` o los argumentos `--carpeta`). Sin ninguna carpeta válida, `subir_comprobante` deberá responder `CONFIGURATION_ERROR` sin tocar el disco. Al arrancar, deberá rechazar como carpeta la raíz de un sistema de archivos o de una unidad y la carpeta personal del usuario.

R12. Donde el cliente ofrezca *roots* MCP, el programa deberá usarlos solo para restringir: una ruta será admisible si está dentro de una carpeta configurada **y** de un *root*. Los *roots* nunca deberán ampliar la configuración, y su ausencia o su fallo nunca deberán impedir el uso de la configuración explícita.

R13. Cuando se reciba una ruta, el programa deberá resolverla a su ruta real (siguiendo `..`, enlaces simbólicos y, en Windows, uniones y puntos de montaje) y comprobar que queda dentro de la ruta real de una carpeta admisible **antes** de consultar si existe. Fuera de ellas, deberá responder `PATH_NOT_ALLOWED` sin revelar si el archivo existe. En Windows, la comparación deberá hacerse sin distinguir mayúsculas.

R14. Si la ruta resuelta tiene un componente oculto (empieza por `.`), un flujo alternativo de NTFS, un nombre de dispositivo reservado o un prefijo `\\?\` o `\\.\`, o es una ruta UNC cuando la carpeta admisible no lo es, o no es un archivo regular, o tiene más de un enlace duro, entonces el programa deberá rechazarla con `PATH_NOT_ALLOWED` sin leerla.

R15. Cuando una ruta sea admisible, el programa deberá aceptar solo las extensiones `.pdf`, `.xml`, `.jpg`, `.jpeg` y `.png` (sin distinguir mayúsculas) antes de abrir el archivo; abrirlo y comprobar sobre el descriptor que es el mismo archivo validado; rechazar antes de leerlo un archivo vacío (`VALIDATION_ERROR`) o de más de 10 MB (`PAYLOAD_TOO_LARGE`); leer como máximo 10 MB más un byte, y rechazar con `UNSUPPORTED_MEDIA_TYPE` si la firma del contenido no corresponde a la extensión.

R16. El programa deberá tomar la URL base solo de su configuración (`https://api.vintu.io` por omisión; `http` únicamente hacia `127.0.0.1` o `localhost` con el modo de pruebas activado) y nunca seguir una ruta, una URL o un enlace que llegue en una respuesta de Vintu ni en un argumento distinto de `ruta`.

R17. El programa deberá leer la clave solo de la variable de entorno `VINTU_API_KEY` y no deberá aceptarla como argumento de herramienta, escribirla en ningún archivo ni incluirla en registros, resultados o errores. Si falta o no empieza por `vk_live_`, deberá responder `CONFIGURATION_ERROR` sin llamar a la API.

R19. Cuando falle una llamada a una herramienta, el programa deberá devolver `{"error":{"codigo","mensaje","id_peticion","reintentar_en"?}}` como texto JSON, con `isError: true` y sin `structuredContent`. Los códigos de la API deberán pasar tal cual. El `id_peticion` deberá ser el de la API si lo hay y, en un error local, `local-` seguido de un UUID. Los códigos locales y el tratamiento de cada estado HTTP deberán seguir la tabla de `design.md`.

R20. Si la API devuelve un cuerpo que no es JSON, que no cumple el esquema de operación o de error, o un estado no previsto, entonces el programa deberá responder `UNEXPECTED_RESPONSE` con el estado HTTP y sin reproducir el cuerpo recibido.

R21. Cuando una herramienta termine bien, el programa deberá devolver `structuredContent` conforme a su `outputSchema` y el mismo JSON serializado en un `TextContent`, sin texto libre extraído del comprobante.

R22. Donde el usuario active `VINTU_MCP_CONFIRMAR=siempre`, el programa deberá pedir confirmación por elicitación antes de cada subida, mostrando el nombre del archivo, su tamaño y el RUC. Si el usuario no acepta, deberá responder `USER_DECLINED`. Si el cliente no admite elicitación, deberá negarse a subir con `CONFIRMATION_UNAVAILABLE`.

R24. Mientras el programa corra, deberá reservar la salida estándar para el protocolo y escribir sus registros en la salida de errores, con identificadores técnicos estables y sin la clave, la ruta, el nombre del archivo ni su contenido. Solo deberá registrar el prefijo del SHA-256, el tamaño, el tipo, el id de operación, el `id_peticion` y el estado.

R25. El programa deberá distribuirse como paquete Python `vintu-mcp-local` en PyPI, ejecutable con `uvx vintu-mcp-local@<versión>`. Deberá usar el SDK `mcp` 2.3.x, con la versión exacta fijada en el lock, y declarar `requires-python >=3.10,<3.14`. Deberá publicarse desde CI con publicación de confianza, enviar `User-Agent: vintu-mcp-local/<versión>` y documentarse siempre con una versión fijada.

R26. El código deberá vivir en un repositorio nuevo `vintu-mcp-local`, copiado de `service_modelo/` y registrado en `services-registry.json` sin puerto, con este contrato como referencia.

R28. Cuando se construya el programa, el equipo deberá probar la política de rutas con pruebas unitarias en Linux, Windows y macOS: recorrido con `..`, rutas absolutas fuera, enlaces simbólicos y uniones que salen o que se quedan dentro, enlaces duros, componentes ocultos, flujos alternativos, nombres de dispositivo, UNC, mayúsculas, archivos no regulares, tamaños límite, extensión y firma, e intersección con *roots*.

R29. Cuando se construya el programa, el equipo deberá probarlo de extremo a extremo por stdio, con el cliente del SDK, contra un doble de la API cuyas respuestas se validen con el OpenAPI fijado de `vintu-api`. Deberá cubrir cada fila de la tabla de errores, los reintentos con `Retry-After`, la misma key tras un corte, la serialización de subidas y la ausencia de clave, ruta y contenido en resultados y registros.

R30. Mientras el paquete esté publicado, un trabajo programado de CI deberá comparar el OpenAPI fijado con el servido por `https://api.vintu.io/openapi.json` en las operaciones `subir_comprobante` y `obtener_operacion`, y avisar cuando difieran.
