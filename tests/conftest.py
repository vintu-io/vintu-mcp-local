from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from doble_api import DobleApi  # noqa: E402

CLAVE = "vk_live_PRUEBA_noesreal_7f3a9c"
RUC = "20000000001"  # ficticio: dígito verificador inválido

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
XML = b'<?xml version="1.0" encoding="UTF-8"?>\n<Invoice><ID>F001-1</ID></Invoice>\n'
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16 + b"\x00\x00\x00\x00IEND\xaeB`\x82"
JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"

ES_WINDOWS = os.name == "nt"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@dataclass
class Entorno:
    raiz: Path
    home: Path
    carpeta: Path  # la carpeta permitida, con nombre de cliente para cazar fugas

    def archivo(self, nombre: str, contenido: bytes, en: Path | None = None) -> Path:
        destino = (en or self.carpeta) / nombre
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)
        return destino


@pytest.fixture
def entorno(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Entorno:
    home = tmp_path / "home"
    carpeta = tmp_path / "Comprobantes para Vintu"
    home.mkdir()
    carpeta.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return Entorno(tmp_path, home, carpeta)


@pytest.fixture
def doble():
    api = DobleApi().arrancar()
    yield api
    api.parar()


def env_servidor(entorno: Entorno, doble: DobleApi | None, **extra: str) -> dict[str, str]:
    env = {
        "HOME": str(entorno.home),
        "USERPROFILE": str(entorno.home),
        "VINTU_API_KEY": CLAVE,
        "VINTU_MCP_MODO_PRUEBAS": "1",
        "VINTU_API_URL": doble.url if doble else "http://127.0.0.1:9",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
    }
    env.update(extra)
    return {k: v for k, v in env.items() if v is not None}


@asynccontextmanager
async def cliente_stdio(
    entorno: Entorno,
    doble: DobleApi | None,
    *,
    carpetas: list[Path] | None = None,
    env: dict[str, str] | None = None,
    quitar_env: tuple[str, ...] = (),
    modo: str = "legacy",
    **opciones,
):
    """El servidor real, lanzado como subproceso y hablado por stdio con el cliente del
    SDK. La salida de errores queda en `entorno.raiz / "stderr.log"`."""
    from mcp import Client, StdioServerParameters

    argumentos = ["-m", "vintu_mcp_local"]
    for carpeta in carpetas if carpetas is not None else [entorno.carpeta]:
        argumentos += ["--carpeta", str(carpeta)]
    variables = env_servidor(entorno, doble, **(env or {}))
    for nombre in quitar_env:
        variables.pop(nombre, None)
    parametros = StdioServerParameters(
        command=sys.executable, args=argumentos, env=variables, cwd=str(entorno.raiz)
    )
    with open(entorno.raiz / "stderr.log", "a", encoding="utf-8") as errlog:
        from mcp.client.stdio import stdio_client

        async with Client(stdio_client(parametros, errlog=errlog), mode=modo, **opciones) as c:
            yield c


def registro(entorno: Entorno) -> str:
    ruta = entorno.raiz / "stderr.log"
    return ruta.read_text("utf-8") if ruta.exists() else ""


def sobre(resultado) -> dict:
    """El sobre de error de un resultado: texto JSON, isError y sin structuredContent."""
    assert resultado.is_error is True
    assert resultado.structured_content is None
    assert len(resultado.content) == 1
    datos = json.loads(resultado.content[0].text)
    assert set(datos) == {"error"}
    assert set(datos["error"]) <= {"codigo", "mensaje", "id_peticion", "reintentar_en"}
    assert {"codigo", "mensaje", "id_peticion"} <= set(datos["error"])
    return datos["error"]
