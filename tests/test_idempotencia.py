"""Idempotency-Key derivada (R6, R7)."""

from __future__ import annotations

import hashlib

from vintu_mcp_local.idempotencia import derivar_key

SHA = hashlib.sha256(b"%PDF-1.4 vector").hexdigest()
RUC = "20000000001"


def test_R6_key_derivada_vector_fijo():
    # Si este vector cambia, cambia la versión del prefijo (vml1- → vml2-).
    canon = (
        '{"archivo_sha256":"' + SHA + '","empresa_ruc":"20000000001","intento":1,'
        '"nombre":"Factura F001-123.pdf","v":1}'
    )
    esperado = "vml1-" + hashlib.sha256(canon.encode("utf-8")).hexdigest()
    assert esperado == "vml1-6d0e8a7aaacf093e92643dd045ae352a5c9a85d00957dfbfe815c0191855b134"
    assert derivar_key(RUC, SHA, "Factura F001-123.pdf", 1) == esperado


def test_R6_key_con_nombre_no_ascii_en_utf8_sin_escapar():
    canon = (
        '{"archivo_sha256":"' + SHA + '","empresa_ruc":"20000000001","intento":1,'
        '"nombre":"Pérez ñandú.xml","v":1}'
    )
    esperado = "vml1-" + hashlib.sha256(canon.encode("utf-8")).hexdigest()
    assert derivar_key(RUC, SHA, "Pérez ñandú.xml") == esperado


def test_R6_key_cumple_el_formato_de_la_api():
    key = derivar_key(RUC, SHA, "x.pdf")
    assert len(key) == 69
    assert all(0x21 <= ord(c) <= 0x7E for c in key)


def test_R6_misma_entrada_misma_key_y_cada_campo_la_cambia():
    base = derivar_key(RUC, SHA, "x.pdf", 1)
    assert derivar_key(RUC, SHA, "x.pdf", 1) == base
    assert derivar_key("20000000002", SHA, "x.pdf", 1) != base
    assert derivar_key(RUC, "0" * 64, "x.pdf", 1) != base
    assert derivar_key(RUC, SHA, "y.pdf", 1) != base


def test_R7_nuevo_intento_cambia_key():
    claves = {derivar_key(RUC, SHA, "x.pdf", n) for n in range(1, 21)}
    assert len(claves) == 20
