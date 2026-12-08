# Tareas locales de vintu-mcp-local (fase L1)

**Estado:** in_progress. Contrato padre aprobado el 2026-12-08. Numeración y
texto del contrato (paraguas `specs/cross/mcp-local-subida/tasks.md`); el
estado de cada tarea se marca aquí y en el contrato.

- [ ] T4. Crear el repositorio `vintu-mcp-local` desde `service_modelo/` (sustituir `REEMPLAZAR-CON-NOMBRE-PROYECTO`), con la licencia y la visibilidad de P1; registrarlo en `services-registry.json` sin puerto, con este contrato (cubre R26).
- [ ] T5. Volver a consultar la especificación MCP y el SDK `mcp` vigentes, como hizo T53 de la API; fijar la versión exacta en el lock, `requires-python >=3.10,<3.14`, `httpx` y `truststore`, y anotar en `design.md` cualquier cambio de stdio, elicitación o *roots* (cubre R12, cubre R22, cubre R25).
- [ ] T6. Implementar la configuración: carpetas (`VINTU_MCP_CARPETAS`, `--carpeta`), rechazo de raíz y carpeta personal, clave de `VINTU_API_KEY` con prefijo `vk_live_`, URL base con `https` obligatorio salvo el modo de pruebas en `localhost`, y la orden `--comprobar` (cubre R11, cubre R16, cubre R17).
- [ ] T7. Implementar la política de rutas en el orden de `design.md`: forma sospechosa, resolución real, contención antes de existencia, componentes ocultos, archivos no regulares, enlaces duros, extensión, apertura con comprobación de identidad, tamaño, firma, y envío de los mismos bytes; con intersección de *roots* que solo restringe (cubre R12, cubre R13, cubre R14, cubre R15).
- [ ] T8. Implementar `subir_comprobante`: argumentos, anotaciones, descripción, key derivada `vml1-` con vector de prueba fijo, `nuevo_intento`, multipart con `archivo` y `empresa_ruc`, reintentos con la misma key en 150 s, cerrojo de una subida por proceso, `outputSchema` y resultado sin ruta, contenido, key ni `enlaces` (cubre R3, cubre R4, cubre R5, cubre R6, cubre R7, cubre R8, cubre R9, cubre R21).
- [ ] T9. Implementar `estado_subida` con UUID validado, URL construida solo desde la base, `enlaces` ignorados, redirecciones desactivadas y `esperar_segundos` con esperas crecientes (cubre R3, cubre R4, cubre R10, cubre R16, cubre R21).
- [ ] T10. Implementar el sobre de errores y la tabla de `design.md`: códigos de la API tal cual, códigos locales, `id_peticion` de la API, de `X-Request-Id` o `local-<uuid>`, `reintentar_en`, mensaje recortado y `UNEXPECTED_RESPONSE` sin reproducir el cuerpo (cubre R19, cubre R20).
- [ ] T11. Implementar la confirmación opcional por elicitación con `VINTU_MCP_CONFIRMAR=siempre`, que falla cerrada con `CONFIRMATION_UNAVAILABLE` y devuelve `USER_DECLINED` (cubre R22).
- [ ] T12. Implementar los registros en la salida de errores, con salida estándar solo para el protocolo y sin clave, ruta, nombre ni contenido (cubre R24).
- [ ] T13. Pruebas unitarias de la política de rutas en CI con Linux, Windows y macOS, y Python 3.10 a 3.13: `..`, absolutas fuera, enlaces simbólicos y uniones hacia fuera y hacia dentro, enlaces duros, ocultos, flujos alternativos, nombres de dispositivo, `\\?\`, UNC, mayúsculas, FIFO y directorios, 0 bytes, 10 MB y 10 MB + 1, extensión y firma cruzadas, carrera entre validar y abrir, e intersección con *roots*. Más el vector de la key y el rechazo de la carpeta personal (cubre R6, cubre R11, cubre R12, cubre R13, cubre R14, cubre R15, cubre R28).
- [ ] T14. Copiar en `openapi/v1.json` el OpenAPI de `vintu-api` con su commit; construir un doble de la API cuyas respuestas se validen contra él, y probar por stdio con el cliente del SDK: lista exacta de herramientas y anotaciones, cada fila de la tabla de errores, `Retry-After`, corte sin respuesta seguido de la misma key, `409 IDEMPOTENCY_IN_PROGRESS`, dos subidas simultáneas serializadas, `nuevo_intento`, redirección no seguida, y que ni la clave ni la ruta ni el contenido aparecen en resultados ni registros (cubre R3, cubre R4, cubre R5, cubre R8, cubre R9, cubre R10, cubre R16, cubre R17, cubre R19, cubre R20, cubre R21, cubre R24, cubre R29).
- [ ] T15. Trabajo programado de CI que compare las operaciones `subir_comprobante` y `obtener_operacion` del OpenAPI fijado con el de `https://api.vintu.io/openapi.json` y abra un aviso si difieren (cubre R2, cubre R30).
- [ ] T16. Revisión independiente (reviewer BMAD) del código y del modelo de amenazas, con los hallazgos corregidos antes de cerrar L1 (cubre R28, cubre R29, cubre R31).

## Cobertura R↔test

| R | Test o evidencia |
| --- | --- |
| — | Se completa con las pruebas de L1 |
