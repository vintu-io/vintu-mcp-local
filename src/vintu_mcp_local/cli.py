"""Orden `vintu-mcp-local`: arranca el servidor stdio o, con `--comprobar`, diagnostica la
instalación para el humano (no es una herramienta: el modelo no la ve)."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

import httpx

from . import __version__, config, errores, registro


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vintu-mcp-local",
        description=(
            "Servidor MCP local (stdio) para subir comprobantes a Vintu desde carpetas "
            "permitidas. La clave se lee de la variable de entorno VINTU_API_KEY."
        ),
    )
    parser.add_argument(
        "--carpeta",
        action="append",
        metavar="RUTA",
        help="carpeta desde la que se puede subir (repetible); sustituye a VINTU_MCP_CARPETAS",
    )
    parser.add_argument(
        "--comprobar",
        action="store_true",
        help="dice si hay clave, qué carpetas quedan admitidas y si la API responde, y sale",
    )
    parser.add_argument("--version", action="version", version=f"vintu-mcp-local {__version__}")
    return parser


def comprobar(cfg: config.Config, salida=None) -> int:
    salida = salida or sys.stdout
    bien = True

    def decir(texto: str) -> None:
        print(texto, file=salida)

    decir(f"vintu-mcp-local {__version__}")
    try:
        config.leer_clave()
        decir("Clave (VINTU_API_KEY): presente")
    except errores.ErrorHerramienta:
        estado = "falta" if not os.environ.get(config.ENV_CLAVE) else "formato no válido"
        decir(f"Clave (VINTU_API_KEY): {estado}")
        bien = False

    validas, rechazadas = cfg.carpetas_vigentes()
    decir(f"Carpetas (origen: {cfg.origen_carpetas}):")
    for real in validas:
        decir(f"  admitida: {real}")
    for rechazada in rechazadas:
        decir(f"  rechazada (n.º {rechazada.indice}): {rechazada.motivo}")
    if not validas:
        decir("  ninguna carpeta admitida: subir_comprobante responderá CONFIGURATION_ERROR")
        bien = False

    if cfg.confirmar is None:
        decir("Confirmación (VINTU_MCP_CONFIRMAR): valor no válido; solo «siempre»")
        bien = False
    else:
        decir(f"Confirmación (VINTU_MCP_CONFIRMAR): {cfg.confirmar}")

    if cfg.api_url is None:
        decir(f"URL de la API (VINTU_API_URL): no válida ({cfg.error_url})")
        return 1
    decir(f"URL de la API: {cfg.api_url}")
    try:
        from .api import USER_AGENT, contexto_tls

        verify = contexto_tls() if cfg.api_url.startswith("https://") else True
        with httpx.Client(
            follow_redirects=False,
            timeout=10.0,
            verify=verify,
            headers={"User-Agent": USER_AGENT},
        ) as cliente:
            respuesta = cliente.get(cfg.api_url + "/health")
        if respuesta.status_code == 200:
            decir("API: responde (GET /health 200)")
        else:
            decir(f"API: respuesta inesperada (GET /health {respuesta.status_code})")
            bien = False
    except httpx.HTTPError as exc:
        decir(f"API: no responde ({type(exc).__name__})")
        bien = False
    return 0 if bien else 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    cfg = config.cargar(args.carpeta, os.environ)
    if args.comprobar:
        return comprobar(cfg)

    registro.configurar()
    validas, rechazadas = cfg.carpetas_vigentes()
    registro.evento(
        "arranque",
        version=__version__,
        origen=cfg.origen_carpetas,
        carpetas_validas=len(validas),
        carpetas_rechazadas=len(rechazadas),
    )
    for rechazada in rechazadas:
        registro.evento("carpeta_rechazada", indice=rechazada.indice, motivo=rechazada.motivo)
    if cfg.api_url is None:
        registro.evento("url_no_valida", motivo=cfg.error_url)

    from .servidor import crear_servidor

    crear_servidor(cfg).run("stdio")
    return 0
