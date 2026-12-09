"""Compara el OpenAPI fijado con el que sirve la API, solo en lo que usa este programa (T15, R30).

Uso:
    python scripts/comparar_openapi.py                       # contra https://api.vintu.io
    python scripts/comparar_openapi.py --servido otro.json   # contra un archivo

Compara las operaciones `subir_comprobante` y `obtener_operacion` y los esquemas a los que
remiten, de forma canónica. Sale con 1 y una lista de diferencias si no coinciden, y
con 2 si no pudo obtener o leer el OpenAPI servido. Solo
descarga el OpenAPI público: no usa ninguna clave.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

URL = "https://api.vintu.io/openapi.json"
OPERACIONES = {
    "subir_comprobante": ("/v1/comprobantes", "post"),
    "obtener_operacion": ("/v1/operaciones/{id}", "get"),
}
FIJADO = Path(__file__).resolve().parents[1] / "openapi" / "v1.json"


def _referencias(nodo, encontradas: set[str]) -> None:
    if isinstance(nodo, dict):
        ref = nodo.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            encontradas.add(ref.rsplit("/", 1)[-1])
        for valor in nodo.values():
            _referencias(valor, encontradas)
    elif isinstance(nodo, list):
        for valor in nodo:
            _referencias(valor, encontradas)


def recorte(documento: dict) -> dict:
    """Las dos operaciones y el cierre transitivo de los esquemas que usan."""
    resultado: dict = {"operaciones": {}, "esquemas": {}}
    for nombre, (ruta, metodo) in OPERACIONES.items():
        resultado["operaciones"][nombre] = documento.get("paths", {}).get(ruta, {}).get(metodo)
    pendientes: set[str] = set()
    _referencias(resultado["operaciones"], pendientes)
    esquemas = documento.get("components", {}).get("schemas", {})
    vistos: set[str] = set()
    while pendientes:
        nombre = pendientes.pop()
        if nombre in vistos:
            continue
        vistos.add(nombre)
        esquema = esquemas.get(nombre)
        resultado["esquemas"][nombre] = esquema
        nuevos: set[str] = set()
        _referencias(esquema, nuevos)
        pendientes |= nuevos - vistos
    return resultado


def diferencias(fijado: dict, servido: dict, prefijo: str = "") -> list[str]:
    if isinstance(fijado, dict) and isinstance(servido, dict):
        salida = []
        for clave in sorted(set(fijado) | set(servido)):
            ruta = f"{prefijo}/{clave}"
            if clave not in servido:
                salida.append(f"falta en el servido: {ruta}")
            elif clave not in fijado:
                salida.append(f"nuevo en el servido: {ruta}")
            else:
                salida += diferencias(fijado[clave], servido[clave], ruta)
        return salida
    if fijado != servido:
        return [f"distinto: {prefijo or '/'}"]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--servido", help="archivo con el OpenAPI servido (por omisión, la URL)")
    args = parser.parse_args(argv)
    fijado = json.loads(FIJADO.read_text("utf-8"))
    try:
        if args.servido:
            servido = json.loads(Path(args.servido).read_text("utf-8"))
        else:
            peticion = urllib.request.Request(URL, headers={"User-Agent": "vintu-mcp-local-ci"})
            with urllib.request.urlopen(peticion, timeout=30) as respuesta:  # noqa: S310
                servido = json.loads(respuesta.read().decode("utf-8"))
        if not isinstance(servido, dict):
            raise ValueError("el OpenAPI servido no es un objeto JSON")
    except (OSError, ValueError) as exc:
        # Red, TLS, HTTP o JSON ilegible: no se pudo comparar, que no es lo mismo que
        # «difiere». Código 2, para que la CI no abra un aviso falso.
        print(f"No se pudo obtener el OpenAPI servido: {type(exc).__name__}", file=sys.stderr)
        return 2
    lista = diferencias(recorte(fijado), recorte(servido))
    if lista:
        print("El OpenAPI servido difiere del fijado en las operaciones que usa el programa:")
        for linea in lista:
            print(f"- {linea}")
        return 1
    print("Sin diferencias en subir_comprobante y obtener_operacion.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
