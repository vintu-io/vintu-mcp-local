"""Nombre saneado igual que la pasarela (R5, R6)."""

from __future__ import annotations

import importlib.util
import os
import random
import sys
import unicodedata
from pathlib import Path

import pytest

from vintu_mcp_local.nombre import EXTENSION, nombre_a_enviar, sanitize_name

TIPOS = list(EXTENSION)

# Vectores fijados a mano a partir de `upload.py` de vintu-api (4649be4).
VECTORES = [
    ("Factura Cliente Pérez.pdf", "application/pdf", "Factura Cliente Pérez.pdf"),
    ("C:\\Users\\yo\\F001-123.PDF", "application/pdf", "F001-123.pdf"),
    ("a/b/recibo.xml", "application/xml", "recibo.xml"),
    ("foto.jpeg", "image/jpeg", "foto.jpg"),
    ("fact?ura*<1>.png", "image/png", "fact_ura__1_.png"),
    ("", "application/pdf", "comprobante.pdf"),
    ("...", "application/xml", "comprobante.xml"),
    ("sin extension", "application/pdf", "sin extension.pdf"),
    ("Pe\u0301rez.pdf", "application/pdf", "Pérez.pdf"),  # NFD de macOS → NFC
    ("con\x00control\x1f.pdf", "application/pdf", "concontrol.pdf"),
    ("  .oculto.pdf  ", "application/pdf", "oculto.pdf"),
]


@pytest.mark.parametrize(("original", "tipo", "esperado"), VECTORES)
def test_R6_vectores_del_nombre_saneado(original, tipo, esperado):
    assert sanitize_name(original, tipo) == esperado
    assert nombre_a_enviar(original, tipo) == esperado


def _corpus(semilla: int = 2026, cantidad: int = 400) -> list[str]:
    azar = random.Random(semilla)
    alfabeto = 'abcXYZ019 ._-()ñáÉü/\\:*?"<>|\t\x00\x7f\u200b\u202e\ufeff€漢字🙂' + "".join(
        chr(c) for c in range(0x300, 0x310)
    )
    nombres = [
        "a" * 109 + " .pdf",
        "a" * 110 + " b.pdf",
        "a" * 109 + ". x.xml",
        "🙂" * 120 + ".png",
        "漢" * 200 + ".jpg",
        " . . .pdf",
        ".pdf",
        "x" * 300,
    ]
    for _ in range(cantidad):
        largo = azar.randint(0, 140)
        nombres.append("".join(azar.choice(alfabeto) for _ in range(largo)))
    return nombres


@pytest.mark.parametrize("tipo", TIPOS)
def test_R6_el_nombre_enviado_es_un_punto_fijo(tipo):
    """Al sanear lo que recibe, el servidor obtiene exactamente el nombre enviado."""
    for original in _corpus():
        enviado = nombre_a_enviar(original, tipo)
        assert sanitize_name(enviado, tipo) == enviado
        assert enviado.endswith(EXTENSION[tipo])
        assert unicodedata.is_normalized("NFC", enviado)
        assert "/" not in enviado and "\\" not in enviado


def test_R6_hay_nombres_que_no_son_idempotentes_en_una_pasada():
    """Por eso existe el punto fijo: un recorte a 110 deja un espacio final."""
    original = "a" * 109 + " b.pdf"
    una = sanitize_name(original, "application/pdf")
    assert sanitize_name(una, "application/pdf") != una
    assert nombre_a_enviar(original, "application/pdf") == "a" * 109 + ".pdf"


def _sanitize_de_la_pasarela():
    origen = os.environ.get("VINTU_API_SRC")
    if not origen:
        return None
    paquete = Path(origen) / "src" / "vintu_api"
    sys.modules.setdefault("vintu_api", type(sys)("vintu_api"))
    sys.modules["vintu_api"].__path__ = [str(paquete)]  # type: ignore[attr-defined]
    for nombre in ("errors", "upload"):
        spec = importlib.util.spec_from_file_location(
            f"vintu_api.{nombre}", paquete / f"{nombre}.py"
        )
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[f"vintu_api.{nombre}"] = modulo
        spec.loader.exec_module(modulo)
    return sys.modules["vintu_api.upload"].sanitize_name


@pytest.mark.skipif(
    not os.environ.get("VINTU_API_SRC"),
    reason="VINTU_API_SRC no apunta a un checkout de vintu-api (repositorio privado)",
)
@pytest.mark.parametrize("tipo", TIPOS)
def test_R6_coincide_con_la_funcion_real_de_la_pasarela(tipo):
    real = _sanitize_de_la_pasarela()
    for original in _corpus(semilla=7, cantidad=2000) + [v[0] for v in VECTORES]:
        assert sanitize_name(original, tipo) == real(original, tipo)
        enviado = nombre_a_enviar(original, tipo)
        assert real(enviado, tipo) == enviado
