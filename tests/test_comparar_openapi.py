"""Comparación programada del OpenAPI (T15, R30), probada sin red."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("comparar", RAIZ / "scripts" / "comparar_openapi.py")
comparar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparar)
FIJADO = json.loads((RAIZ / "openapi" / "v1.json").read_text("utf-8"))


def test_R30_sin_diferencias_consigo_mismo(tmp_path):
    archivo = tmp_path / "servido.json"
    archivo.write_text(json.dumps(FIJADO), "utf-8")
    assert comparar.main(["--servido", str(archivo)]) == 0


def test_R30_recorte_incluye_esquemas_transitivos():
    recorte = comparar.recorte(FIJADO)
    assert {"Operation", "OperationLinks", "ErrorEnvelope", "ErrorDetails"} <= set(
        recorte["esquemas"]
    )


def test_R30_detecta_cambios_en_lo_que_se_usa_e_ignora_el_resto(tmp_path, capsys):
    cambiado = copy.deepcopy(FIJADO)
    cambiado["components"]["schemas"]["Operation"]["required"].append("nuevo")
    cambiado["paths"]["/v1/comprobantes"]["post"]["responses"].pop("408")
    archivo = tmp_path / "servido.json"
    archivo.write_text(json.dumps(cambiado), "utf-8")
    assert comparar.main(["--servido", str(archivo)]) == 1
    salida = capsys.readouterr().out
    assert "Operation/required" in salida and "408" in salida

    ajeno = copy.deepcopy(FIJADO)
    ajeno["paths"]["/v1/empresas"] = {}
    archivo.write_text(json.dumps(ajeno), "utf-8")
    assert comparar.main(["--servido", str(archivo)]) == 0


def test_R30_fallo_de_red_sale_con_2_y_no_con_1(monkeypatch, tmp_path):
    import urllib.error

    def sin_red(*_a, **_k):
        raise urllib.error.URLError("sin red")

    monkeypatch.setattr(comparar.urllib.request, "urlopen", sin_red)
    assert comparar.main([]) == 2
    roto = tmp_path / "roto.json"
    roto.write_text("<html>no es json</html>", "utf-8")
    assert comparar.main(["--servido", str(roto)]) == 2
    lista = tmp_path / "lista.json"
    lista.write_text("[]", "utf-8")
    assert comparar.main(["--servido", str(lista)]) == 2
