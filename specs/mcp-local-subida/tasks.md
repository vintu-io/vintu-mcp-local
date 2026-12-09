# Tareas locales de vintu-mcp-local (fase L1)

**Estado:** in_progress (L1: T4 a T14 hechas; T15 y T16 pendientes). Contrato padre aprobado el 2026-12-08. Numeración y
texto del contrato (paraguas `specs/cross/mcp-local-subida/tasks.md`); el
estado de cada tarea se marca aquí y en el contrato.

- [x] T4. Crear el repositorio `vintu-mcp-local` desde `service_modelo/` (sustituir `REEMPLAZAR-CON-NOMBRE-PROYECTO`), con la licencia y la visibilidad de P1; registrarlo en `services-registry.json` sin puerto, con este contrato (cubre R26). Hecha el 2026-12-08: repositorio público `vintu-io/vintu-mcp-local` con Apache-2.0 (commit inicial en `main`); entrada en `services-registry.json` en la PR de VERIFLOW, pendiente de fusión.
- [x] T5. Volver a consultar la especificación MCP y el SDK `mcp` vigentes, como hizo T53 de la API; fijar la versión exacta en el lock, `requires-python >=3.10,<3.14`, `httpx` y `truststore`, y anotar en `design.md` cualquier cambio de stdio, elicitación o *roots* (cubre R12, cubre R22, cubre R25). Hecha el 2026-12-08: `mcp` 2.3.0 es la última de PyPI ese día y queda fijada en `uv.lock`. Cambios anotados en `design.md`: los *roots* solo se piden con la revisión 2025-11-25 (en la 2026-07-28 el protocolo prohíbe peticiones del servidor a mitad de llamada) y la elicitación va por los resolutores del SDK, que sirven a las dos revisiones.
- [x] T6. Implementar la configuración: carpetas (`VINTU_MCP_CARPETAS`, `--carpeta`), rechazo de raíz y carpeta personal, clave de `VINTU_API_KEY` con prefijo `vk_live_`, URL base con `https` obligatorio salvo el modo de pruebas en `localhost`, y la orden `--comprobar` (cubre R11, cubre R16, cubre R17). Hecha: `config.py` y `cli.py` (`tests/test_config.py`, `tests/test_cli.py`).
- [x] T7. Implementar la política de rutas en el orden de `design.md`: forma sospechosa, resolución real, contención antes de existencia, componentes ocultos, archivos no regulares, enlaces duros, extensión, apertura con comprobación de identidad, tamaño, firma, y envío de los mismos bytes; con intersección de *roots* que solo restringe (cubre R12, cubre R13, cubre R14, cubre R15). Hecha: `rutas.py` (`tests/test_rutas.py`).
- [x] T8. Implementar `subir_comprobante`: argumentos, anotaciones, descripción, key derivada `vml1-` con vector de prueba fijo, `nuevo_intento`, multipart con `archivo` y `empresa_ruc`, reintentos con la misma key en 150 s, cerrojo de una subida por proceso, `outputSchema` y resultado sin ruta, contenido, key ni `enlaces` (cubre R3, cubre R4, cubre R5, cubre R6, cubre R7, cubre R8, cubre R9, cubre R21). Hecha: `servidor.py`, `idempotencia.py`, `nombre.py` y `api.py` (`tests/test_stdio.py`, `tests/test_idempotencia.py`, `tests/test_nombre.py`, `tests/test_api.py`).
- [x] T9. Implementar `estado_subida` con UUID validado, URL construida solo desde la base, `enlaces` ignorados, redirecciones desactivadas y `esperar_segundos` con esperas crecientes (cubre R3, cubre R4, cubre R10, cubre R16, cubre R21). Hecha: `servidor.py` y `api.py` (`test_R10_estado_uuid_y_espera`, `test_R16_*`).
- [x] T10. Implementar el sobre de errores y la tabla de `design.md`: códigos de la API tal cual, códigos locales, `id_peticion` de la API, de `X-Request-Id` o `local-<uuid>`, `reintentar_en`, mensaje recortado y `UNEXPECTED_RESPONSE` sin reproducir el cuerpo (cubre R19, cubre R20). Hecha: `errores.py` y `api.py` (`test_R19_tabla_de_errores`, `test_R20_respuesta_inesperada_sin_eco`). Añade `INTERNAL_ERROR` para un fallo propio (desviación anotada en `design.md`).
- [x] T11. Implementar la confirmación opcional por elicitación con `VINTU_MCP_CONFIRMAR=siempre`, que falla cerrada con `CONFIRMATION_UNAVAILABLE` y devuelve `USER_DECLINED` (cubre R22). Hecha: resolutor de confirmación en `servidor.py`, probado en las revisiones 2025-11-25 y 2026-07-28 (`test_R22_*`).
- [x] T12. Implementar los registros en la salida de errores, con salida estándar solo para el protocolo y sin clave, ruta, nombre ni contenido (cubre R24). Hecha: `registro.py` con lista blanca de campos (`tests/test_registro.py`, `test_R24_registros_en_stderr_sin_datos`).
- [x] T13. Pruebas unitarias de la política de rutas en CI con Linux, Windows y macOS, y Python 3.10 a 3.13: `..`, absolutas fuera, enlaces simbólicos y uniones hacia fuera y hacia dentro, enlaces duros, ocultos, flujos alternativos, nombres de dispositivo, `\\?\`, UNC, mayúsculas, FIFO y directorios, 0 bytes, 10 MB y 10 MB + 1, extensión y firma cruzadas, carrera entre validar y abrir, e intersección con *roots*. Más el vector de la key y el rechazo de la carpeta personal (cubre R6, cubre R11, cubre R12, cubre R13, cubre R14, cubre R15, cubre R28). Hecha: 237 pruebas en verde en local con Windows y Linux; la matriz de la CI (Linux, Windows y macOS con Python 3.10 a 3.13) corre en la PR. La comparación del nombre con la función real de la pasarela se ejecuta con `VINTU_API_SRC` (el repositorio de la pasarela es privado).
- [x] T14. Copiar en `openapi/v1.json` el OpenAPI de `vintu-api` con su commit; construir un doble de la API cuyas respuestas se validen contra él, y probar por stdio con el cliente del SDK: lista exacta de herramientas y anotaciones, cada fila de la tabla de errores, `Retry-After`, corte sin respuesta seguido de la misma key, `409 IDEMPOTENCY_IN_PROGRESS`, dos subidas simultáneas serializadas, `nuevo_intento`, redirección no seguida, y que ni la clave ni la ruta ni el contenido aparecen en resultados ni registros (cubre R3, cubre R4, cubre R5, cubre R8, cubre R9, cubre R10, cubre R16, cubre R17, cubre R19, cubre R20, cubre R21, cubre R24, cubre R29). Hecha: doble en `tests/doble_api.py` que valida peticiones y respuestas con `openapi/v1.json` (vintu-api `4649be4`); `tests/test_stdio.py` y `tests/test_simulacro.py` con el cliente del SDK por stdio.
- [ ] T15. Trabajo programado de CI que compare las operaciones `subir_comprobante` y `obtener_operacion` del OpenAPI fijado con el de `https://api.vintu.io/openapi.json` y abra un aviso si difieren (cubre R2, cubre R30). Código hecho, sin cerrar: `scripts/comparar_openapi.py`, su prueba sin red y `.github/workflows/openapi-deriva.yml` (semanal y manual, abre un aviso si difiere). Falta la primera ejecución en GitHub con un aviso de prueba, que necesita la PR fusionada.
- [ ] T16. Revisión independiente (reviewer BMAD) del código y del modelo de amenazas, con los hallazgos corregidos antes de cerrar L1 (cubre R28, cubre R29, cubre R31). Revisión independiente hecha el 2026-12-08; corregidos sus hallazgos 1, 2, 3, 5, 6, 7 y 8; el 4 y el 7b quedan como deuda para L2 (`design.md`). Falta su conformidad final.

## Cobertura R↔test

| R | Test o evidencia |
| --- | --- |
| R2 | `tests/test_openapi.py`; `tests/test_comparar_openapi.py`; ningún cambio en vintu-api, CPS ni vintu-docs |
| R3 | `test_R3_R4_lista_exacta_de_herramientas_y_anotaciones` (stdio) |
| R4 | `test_R3_R4_lista_exacta_de_herramientas_y_anotaciones` (stdio) |
| R5 | `test_R5_R21_subida_resultado_sin_ruta_ni_contenido`, `test_R5_bytes_enviados_son_los_del_sha`, `test_R5_subida_envia_multipart_key_y_user_agent` |
| R6 | `test_R6_key_derivada_vector_fijo`, `test_R6_mismo_archivo_en_otra_carpeta_misma_key`, `test_R6_coincide_con_la_funcion_real_de_la_pasarela`, `test_R6_R7_repetir_da_la_misma_operacion_y_nuevo_intento_otra` |
| R7 | `test_R7_nuevo_intento_cambia_key`, `test_R6_R7_repetir_da_la_misma_operacion_y_nuevo_intento_otra` |
| R8 | `test_R8_reintentos_misma_key_retry_after_plazo`, `test_R8_plazo_total_de_150_segundos`, `test_R8_corte_retry_after_e_in_progress_con_la_misma_key` |
| R9 | `test_R9_dos_subidas_serializadas` (stdio) |
| R10 | `test_R10_estado_uuid_y_espera` (stdio), `test_R10_estado_no_reintenta_y_pasa_el_error` |
| R11 | `test_R11_*` de `tests/test_config.py` (incluida `test_R11_rechaza_la_raiz_de_un_volumen_montado`), `test_R11_sin_carpetas_validas_configuration_error` (stdio) |
| R12 | `test_R12_roots_solo_restringen`, `test_R12_roots_solo_restringen_y_su_fallo_no_impide` (stdio), `test_R12_con_la_revision_2026_los_roots_no_se_consultan` |
| R13 | `test_R13_contencion_antes_de_existencia`, `test_R13_salir_y_volver_a_entrar_no_es_un_oraculo`, `test_R13_contencion_lexica_sin_tocar_el_disco` y el resto de `test_R13_*`; `tests/test_simulacro.py` |
| R14 | `test_R14_*` (ocultos, ADS, dispositivos, UNC, `test_R14_unc_de_otro_servidor_sin_tocar_la_red`, enlace duro, no regular); `tests/test_simulacro.py` |
| R15 | `test_R15_*` (extensión, tamaño, firma y carreras) |
| R16 | `test_R16_url_base_*`, `test_R16_redireccion_no_seguida_y_respuesta_inesperada_sin_eco` (stdio) |
| R17 | `test_R17_clave_solo_de_entorno_con_prefijo`, `test_R17_sin_clave_configuration_error_sin_llamar` (stdio) |
| R19 | `test_R19_tabla_de_errores`, `test_R19_tabla_de_errores_por_stdio` (incluido el defecto `IDEMPOTENCY_CONFLICT`) |
| R20 | `test_R20_respuesta_inesperada_sin_eco` |
| R21 | `test_R5_R21_subida_resultado_sin_ruta_ni_contenido` (valida contra el `outputSchema`) |
| R22 | `test_R22_elicitacion_acepta_rechaza_y_no_disponible` (dos revisiones), `test_R22_si_el_archivo_cambia_tras_confirmar_no_se_sube` (dos revisiones), `test_R22_sin_elicitacion_en_el_cliente_falla_cerrada` |
| R24 | `test_R24_registros_en_stderr_sin_datos`, `tests/test_registro.py` |
| R25 | `test_R25_version_del_paquete_coincide_con_pyproject`, `test_R25_version_por_subproceso`; `uv.lock` con `mcp` 2.3.0; publicación en L2 |
| R26 | Repositorio creado y registrado; `scripts/init.sh` en verde |
| R28 | CI en Linux, Windows y macOS (`tests/test_rutas.py`) |
| R29 | `tests/test_stdio.py` contra `tests/doble_api.py` validado con el OpenAPI |
| R30 | `tests/test_comparar_openapi.py` (incluido `test_R30_fallo_de_red_sale_con_2_y_no_con_1`); trabajo `openapi-deriva` |
