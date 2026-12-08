"""El OpenAPI fijado y las constantes del cliente coinciden (R2, R29, R30)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from vintu_mcp_local.api import CAMPOS_OPERACION, ERRORES_OPERACION, ERRORES_SUBIDA

RAIZ = Path(__file__).parents[1]
OPENAPI = json.loads((RAIZ / "openapi" / "v1.json").read_text("utf-8"))
FUENTE = json.loads((RAIZ / "openapi" / "source.json").read_text("utf-8"))


def test_R29_copia_fijada_con_su_procedencia():
    datos = (RAIZ / "openapi" / "v1.json").read_bytes()
    assert hashlib.sha256(datos).hexdigest() == FUENTE["sha256_archivo"]
    assert FUENTE["repositorio"] == "vintu-io/vintu-api" and len(FUENTE["sha"]) == 40


def _respuestas(ruta, metodo):
    return {int(k) for k in OPENAPI["paths"][ruta][metodo]["responses"]}


def test_R2_operaciones_y_estados_del_cliente_salen_del_openapi():
    subir = OPENAPI["paths"]["/v1/comprobantes"]["post"]
    obtener = OPENAPI["paths"]["/v1/operaciones/{id}"]["get"]
    assert (subir["operationId"], obtener["operationId"]) == (
        "subir_comprobante",
        "obtener_operacion",
    )
    assert _respuestas("/v1/comprobantes", "post") == ERRORES_SUBIDA | {202}
    assert _respuestas("/v1/operaciones/{id}", "get") == ERRORES_OPERACION | {200}
    campos = set(OPENAPI["components"]["schemas"]["Operation"]["properties"])
    assert campos == set(CAMPOS_OPERACION) | {"enlaces"}
    parametro = subir["parameters"][0]
    assert parametro["name"] == "Idempotency-Key" and parametro["required"] is True
    cuerpo = subir["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert set(cuerpo["required"]) == {"archivo", "empresa_ruc"}
