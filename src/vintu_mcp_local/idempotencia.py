"""`Idempotency-Key` derivada (R6, R7; `design.md` del contrato, «Idempotency-Key derivada»).

    canon = json.dumps({"v":1,"empresa_ruc":ruc,"archivo_sha256":sha,"nombre":nombre,
                        "intento":n}, sort_keys=True, separators=(",",":"), ensure_ascii=False)
    key   = "vml1-" + sha256(canon.encode("utf-8")).hexdigest()

Sin estado: el mismo archivo, con el mismo nombre y para la misma empresa, da siempre la
misma key, aunque se reinstale o reinicie el programa. Si cambia el vector de prueba de
`tests/test_idempotencia.py`, cambia la versión del prefijo.
"""

from __future__ import annotations

import hashlib
import json

PREFIJO = "vml1-"
INTENTO_POR_OMISION = 1
INTENTO_MIN = 2
INTENTO_MAX = 20


def derivar_key(empresa_ruc: str, archivo_sha256: str, nombre: str, intento: int = 1) -> str:
    canon = json.dumps(
        {
            "v": 1,
            "empresa_ruc": empresa_ruc,
            "archivo_sha256": archivo_sha256,
            "nombre": nombre,
            "intento": intento,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return PREFIJO + hashlib.sha256(canon.encode("utf-8")).hexdigest()
