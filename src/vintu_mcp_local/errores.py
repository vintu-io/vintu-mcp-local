"""Errores con el mismo sobre que el MCP remoto (R19, R20).

`vintu-api/src/vintu_api/mcp_server.py`, `error_result`: texto JSON
`{"error":{"codigo","mensaje","id_peticion","reintentar_en"?}}`, `isError: true` y sin
`structuredContent` (no cumpliría el `outputSchema` de la herramienta).
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from uuid import uuid4

from mcp_types import CallToolResult, TextContent

MAX_MENSAJE = 300
# Los códigos de la API pasan tal cual (R19), pero solo si tienen forma de código: lo
# que no la tenga es una respuesta que no cumple el esquema (R20).
CODIGO_API = re.compile(r"[A-Z][A-Z0-9_]{2,63}")
ID_PETICION = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)

# Códigos locales (tabla de `design.md` del contrato). Los que coinciden con uno de la
# API (`UNSUPPORTED_MEDIA_TYPE`, `PAYLOAD_TOO_LARGE`, `VALIDATION_ERROR`) significan lo
# mismo; el `id_peticion` `local-…` dice que no llegó a Vintu.
CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
PATH_NOT_ALLOWED = "PATH_NOT_ALLOWED"
FILE_NOT_FOUND = "FILE_NOT_FOUND"
UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
VALIDATION_ERROR = "VALIDATION_ERROR"
PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
USER_DECLINED = "USER_DECLINED"
CONFIRMATION_UNAVAILABLE = "CONFIRMATION_UNAVAILABLE"
NETWORK_ERROR = "NETWORK_ERROR"
UNEXPECTED_RESPONSE = "UNEXPECTED_RESPONSE"
# Fuera de la tabla del contrato: un fallo propio inesperado, sin texto interno.
INTERNAL_ERROR = "INTERNAL_ERROR"


def id_local() -> str:
    return f"local-{uuid4()}"


def limpiar_mensaje(texto: str) -> str:
    """Una línea, sin caracteres de control y recortada a 300 caracteres."""
    limpio = "".join(
        " " if unicodedata.category(c)[0] in ("C", "Z") and c != " " else c for c in texto
    )
    limpio = " ".join(limpio.split())
    return limpio[:MAX_MENSAJE]


@dataclass
class ErrorHerramienta(Exception):
    """Un error que la herramienta devuelve con el sobre. Nunca lleva la ruta, la clave
    ni el contenido del archivo: el mensaje lo escribe este programa o la API."""

    codigo: str
    mensaje: str
    id_peticion: str = ""
    reintentar_en: int | None = None
    http: int | None = None
    # Solo para el registro, de un vocabulario fijo (`fuera`, `oculto`…); nunca sale al sobre.
    motivo: str | None = None

    def __post_init__(self) -> None:
        if not self.id_peticion:
            self.id_peticion = id_local()

    def __str__(self) -> str:  # sin datos: solo el código
        return self.codigo

    def sobre(self) -> dict:
        error: dict = {
            "codigo": self.codigo,
            "mensaje": limpiar_mensaje(self.mensaje),
            "id_peticion": self.id_peticion,
        }
        if self.reintentar_en is not None:
            error["reintentar_en"] = int(self.reintentar_en)
        return {"error": error}

    def resultado(self) -> CallToolResult:
        texto = json.dumps(self.sobre(), ensure_ascii=False)
        return CallToolResult(content=[TextContent(type="text", text=texto)], is_error=True)


def local(codigo: str, mensaje: str) -> ErrorHerramienta:
    return ErrorHerramienta(codigo, mensaje)


def configuracion(mensaje: str) -> ErrorHerramienta:
    return ErrorHerramienta(CONFIGURATION_ERROR, mensaje)


def ruta_no_permitida(motivo: str) -> ErrorHerramienta:
    return ErrorHerramienta(
        PATH_NOT_ALLOWED,
        (
            "La ruta no está permitida. Solo se suben archivos que estén dentro de las "
            "carpetas que el usuario configuró, sin carpetas ocultas ni enlaces. No pruebes "
            "otras rutas: pide al usuario que mueva el archivo a una carpeta permitida."
        ),
        motivo=motivo,
    )


def interno() -> ErrorHerramienta:
    return ErrorHerramienta(
        INTERNAL_ERROR,
        "Fallo inesperado del programa local. Repetir la misma llamada no duplica la subida.",
    )
