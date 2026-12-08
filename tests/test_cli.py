"""Orden `vintu-mcp-local`: `--version` y `--comprobar` (R11, R17, R25)."""

from __future__ import annotations

import io
import subprocess
import sys

from vintu_mcp_local import __version__, cli, config

from conftest import CLAVE


def test_R25_version_por_subproceso():
    salida = subprocess.run(
        [sys.executable, "-m", "vintu_mcp_local", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert salida.stdout.strip() == f"vintu-mcp-local {__version__}"


def test_R11_R17_comprobar_sin_mostrar_la_clave(entorno, doble, monkeypatch):
    monkeypatch.setenv("VINTU_API_KEY", CLAVE)
    env = {config.ENV_URL: doble.url, config.ENV_MODO_PRUEBAS: "1"}
    cfg = config.cargar([str(entorno.carpeta), str(entorno.home)], env)
    salida = io.StringIO()
    assert cli.comprobar(cfg, salida) == 0
    texto = salida.getvalue()
    assert "Clave (VINTU_API_KEY): presente" in texto and CLAVE not in texto
    assert "admitida:" in texto and "rechazada (n.º 2)" in texto
    assert "API: responde (GET /health 200)" in texto
    assert doble.violaciones == []


def test_R11_comprobar_sin_clave_ni_carpetas_falla(entorno, monkeypatch):
    monkeypatch.delenv("VINTU_API_KEY", raising=False)
    cfg = config.cargar(None, {config.ENV_URL: "http://127.0.0.1:9", config.ENV_MODO_PRUEBAS: "1"})
    salida = io.StringIO()
    assert cli.comprobar(cfg, salida) == 1
    texto = salida.getvalue()
    assert "Clave (VINTU_API_KEY): falta" in texto
    assert "ninguna carpeta admitida" in texto
    assert "API: no responde" in texto
