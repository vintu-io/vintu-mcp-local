"""Registros en la salida de errores (R24).

La salida estándar es el canal del protocolo. Cada evento es una línea `evento=… clave=…`
con una LISTA BLANCA de campos: nunca la clave, la ruta, el nombre ni el contenido del
archivo (el nombre de un comprobante suele llevar el de un cliente del contador).
"""

from __future__ import annotations

import logging
import re
import sys

LOGGER = logging.getLogger("vintu_mcp_local")

CAMPOS = frozenset(
    {
        "version",
        "carpetas_validas",
        "carpetas_rechazadas",
        "origen",
        "indice",
        "motivo",
        "sha",
        "bytes",
        "tipo",
        "operacion",
        "id_peticion",
        "http",
        "codigo",
        "intento",
        "espera",
        "estado",
        "herramienta",
        "protocolo",
        "roots",
        "excepcion",
    }
)
_SEGURO = re.compile(r"[A-Za-z0-9_.:/+\-]{1,80}")


def configurar(nivel: int = logging.INFO) -> None:
    if any(getattr(h, "_vintu", False) for h in LOGGER.handlers):
        return
    manejador = logging.StreamHandler(sys.stderr)
    manejador._vintu = True  # type: ignore[attr-defined]
    manejador.setFormatter(logging.Formatter("vintu-mcp-local %(levelname)s %(message)s"))
    LOGGER.addHandler(manejador)
    LOGGER.setLevel(nivel)
    LOGGER.propagate = False


def _valor(valor: object) -> str:
    texto = str(valor)
    if _SEGURO.fullmatch(texto):
        return texto
    # Solo vocabulario fijo de este programa llega aquí (motivos con espacios); por si
    # acaso, sin comillas ni saltos de línea y acotado.
    limpio = re.sub(r"[^\w .,:/+\-áéíóúñ]", "_", texto)[:120]
    return '"' + limpio + '"'


def linea(evento: str, **campos: object) -> str:
    partes = [f"evento={evento}"]
    for clave, valor in campos.items():
        if clave not in CAMPOS:
            raise ValueError(f"campo de registro no permitido: {clave}")
        if valor is None:
            continue
        partes.append(f"{clave}={_valor(valor)}")
    return " ".join(partes)


def evento(nombre: str, nivel: int = logging.INFO, **campos: object) -> None:
    LOGGER.log(nivel, linea(nombre, **campos))
