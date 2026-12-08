"""Registros: lista blanca de campos y una línea por evento (R24)."""

from __future__ import annotations

import pytest

from vintu_mcp_local import registro


def test_R24_lista_blanca_de_campos():
    for prohibido in ("ruta", "nombre", "clave", "contenido", "archivo", "mensaje"):
        assert prohibido not in registro.CAMPOS
        with pytest.raises(ValueError):
            registro.linea("x", **{prohibido: "valor"})


def test_R24_una_linea_sin_saltos_ni_comillas():
    linea = registro.linea("x", motivo='a\nb"c', codigo="PATH_NOT_ALLOWED", http=None)
    assert "\n" not in linea and linea.count('"') == 2
    assert "http=" not in linea
    assert linea.startswith("evento=x ")
