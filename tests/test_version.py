import sys

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    tomllib = None

from pathlib import Path

import pytest

from vintu_mcp_local import __version__


@pytest.mark.skipif(tomllib is None, reason="tomllib llega con Python 3.11")
def test_R25_version_del_paquete_coincide_con_pyproject():
    data = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text("utf-8"))
    assert data["project"]["version"] == __version__
    assert data["project"]["requires-python"] == ">=3.10,<3.14"


@pytest.mark.skipif(tomllib is None, reason="tomllib llega con Python 3.11")
def test_R25_dependencias_directas_exactas_e_iguales_al_lock():
    """Deuda 7b de L2: `uvx vintu-mcp-local@X` no lee uv.lock; las dependencias directas
    publicadas van fijadas a la versión exacta que pasó la CI."""
    raiz = Path(__file__).parents[1]
    proyecto = tomllib.loads((raiz / "pyproject.toml").read_text("utf-8"))["project"]
    bloqueo = tomllib.loads((raiz / "uv.lock").read_text("utf-8"))
    versiones = {p["name"]: p["version"] for p in bloqueo["package"]}
    fijadas = {}
    for requisito in proyecto["dependencies"]:
        nombre, _, version = requisito.partition("==")
        assert version and not any(c in version for c in "<>,;*"), requisito
        fijadas[nombre.strip()] = version.strip()
    assert set(fijadas) == {"mcp", "httpx", "truststore"}
    for nombre, version in fijadas.items():
        assert versiones[nombre] == version, nombre
    assert fijadas["mcp"].startswith("2.3.")  # R25: SDK mcp 2.3.x
