"""Configuración explícita (R11, R16, R17, R22).

- Carpetas: `--carpeta` (repetible) o, si no se pasa ninguna, `VINTU_MCP_CARPETAS`
  (separadas por `os.pathsep`). Nunca de un argumento de herramienta ni de los *roots*.
- Clave: solo `VINTU_API_KEY`, leída en cada llamada y nunca guardada en ningún sitio.
- URL base: `VINTU_API_URL`, `https://api.vintu.io` por omisión; `http` solo hacia
  `127.0.0.1` o `localhost` con `VINTU_MCP_MODO_PRUEBAS=1`.
- Confirmación: `VINTU_MCP_CONFIRMAR=siempre` pide elicitación antes de cada subida.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import errores

URL_POR_OMISION = "https://api.vintu.io"
ENV_CLAVE = "VINTU_API_KEY"
ENV_CARPETAS = "VINTU_MCP_CARPETAS"
ENV_URL = "VINTU_API_URL"
ENV_MODO_PRUEBAS = "VINTU_MCP_MODO_PRUEBAS"
ENV_CONFIRMAR = "VINTU_MCP_CONFIRMAR"

CLAVE = re.compile(r"vk_live_[\x21-\x7e]+")
HOSTS_PRUEBAS = frozenset({"127.0.0.1", "localhost"})
ES_WINDOWS = os.name == "nt"


@dataclass(frozen=True)
class CarpetaRechazada:
    """Por qué no vale una carpeta configurada. Se identifica por su posición, no por su
    ruta: los registros no llevan rutas (R24)."""

    indice: int
    motivo: str


@dataclass(frozen=True)
class Config:
    # Carpetas tal como se configuraron (expandidas). Se vuelven a resolver en cada llamada.
    carpetas: tuple[str, ...]
    origen_carpetas: str  # "argumentos", "entorno" o "ninguno"
    api_url: str | None
    error_url: str | None
    modo_pruebas: bool
    confirmar: str | None  # "siempre", "nunca" o None si el valor no es válido

    def carpetas_vigentes(self) -> tuple[list[str], list[CarpetaRechazada]]:
        """Rutas reales de las carpetas admisibles ahora mismo, y las rechazadas."""
        return resolver_carpetas(self.carpetas)

    def carpetas_y_prefijos(self) -> tuple[list[str], list[str]]:
        """Carpetas admisibles (reales) y los prefijos para la contención léxica: cada
        carpeta válida tal como se escribió y como ruta real (un enlace o `/var` frente a
        `/private/var` en macOS no deben rechazar una ruta legítima)."""
        validas: list[str] = []
        prefijos: list[str] = []
        for cruda in self.carpetas:
            try:
                real = validar_carpeta(cruda)
            except ValueError:
                continue
            escrita = os.path.normpath(os.path.expanduser(cruda.strip()))
            for prefijo in (escrita, real):
                if prefijo not in prefijos:
                    prefijos.append(prefijo)
            if real not in validas:
                validas.append(real)
        return validas, prefijos


def _carpeta_personal() -> str | None:
    home = os.path.expanduser("~")
    if home == "~":
        return None
    try:
        return os.path.realpath(home, strict=True)
    except OSError:
        return os.path.realpath(home)


def es_raiz(real: str) -> bool:
    """`/`, `C:\\`, la raíz de un recurso UNC (su padre es ella misma) o la raíz de un
    volumen montado (`/mnt/d`, `/Volumes/Disco`, `/media/usb`, una unidad montada en una
    carpeta de NTFS)."""
    return os.path.dirname(real) == real or os.path.ismount(real)


def contiene(carpeta: str, ruta: str) -> bool:
    """`ruta` está dentro de `carpeta` (o es ella). Ambas reales y absolutas. Sin
    distinguir mayúsculas en Windows (`normcase`)."""
    a, b = os.path.normcase(carpeta), os.path.normcase(ruta)
    try:
        return os.path.commonpath([a, b]) == a
    except ValueError:  # unidades distintas, o absoluta frente a relativa
        return False


def validar_carpeta(cruda: str) -> str:
    """Ruta real de una carpeta configurada, o ValueError con el motivo."""
    ruta = os.path.expanduser(cruda.strip())
    if not ruta:
        raise ValueError("está vacía")
    if ES_WINDOWS and ruta.replace("/", "\\").startswith(("\\\\?\\", "\\\\.\\", "\\??\\")):
        raise ValueError("usa un prefijo de dispositivo")
    if not os.path.isabs(ruta) or (ES_WINDOWS and not os.path.splitdrive(ruta)[0]):
        raise ValueError("no es una ruta absoluta")
    try:
        real = os.path.realpath(ruta, strict=True)
    except OSError:
        raise ValueError("no existe o no se puede leer") from None
    if not os.path.isdir(real):
        raise ValueError("no es una carpeta")
    if es_raiz(real):
        raise ValueError("es la raíz de una unidad o de un sistema de archivos")
    personal = _carpeta_personal()
    if personal is not None and contiene(real, personal):
        raise ValueError("es la carpeta personal del usuario o la contiene")
    return real


def resolver_carpetas(carpetas: Sequence[str]) -> tuple[list[str], list[CarpetaRechazada]]:
    validas: list[str] = []
    rechazadas: list[CarpetaRechazada] = []
    for indice, cruda in enumerate(carpetas, start=1):
        try:
            real = validar_carpeta(cruda)
        except ValueError as exc:
            rechazadas.append(CarpetaRechazada(indice, str(exc)))
            continue
        if real not in validas:
            validas.append(real)
    return validas, rechazadas


def validar_url(cruda: str, modo_pruebas: bool) -> str:
    """URL base sin barra final, o ValueError con el motivo (R16)."""
    try:
        partes = urlsplit(cruda.strip())
        host = partes.hostname
        _ = partes.port  # un puerto no numérico lanza ValueError
    except ValueError:
        raise ValueError("no es una URL válida") from None
    esquema = partes.scheme.lower()
    if esquema not in ("https", "http") or not host:
        raise ValueError("debe ser https://<host>")
    if partes.username is not None or partes.password is not None:
        raise ValueError("no puede llevar usuario ni contraseña")
    if partes.query or partes.fragment or partes.path not in ("", "/"):
        raise ValueError("debe ser solo esquema, host y puerto")
    if esquema == "http" and not (modo_pruebas and host.lower() in HOSTS_PRUEBAS):
        raise ValueError("http solo se admite hacia 127.0.0.1 o localhost en modo de pruebas")
    return f"{esquema}://{partes.netloc}"


def cargar(argumentos_carpeta: Sequence[str] | None, env: Mapping[str, str]) -> Config:
    if argumentos_carpeta:
        carpetas, origen = tuple(argumentos_carpeta), "argumentos"
    elif env.get(ENV_CARPETAS, "").strip():
        partes = env[ENV_CARPETAS].split(os.pathsep)
        carpetas, origen = tuple(p for p in partes if p.strip()), "entorno"
    else:
        carpetas, origen = (), "ninguno"
    modo_pruebas = env.get(ENV_MODO_PRUEBAS, "").strip() == "1"
    api_url: str | None
    error_url: str | None = None
    try:
        api_url = validar_url(env.get(ENV_URL) or URL_POR_OMISION, modo_pruebas)
    except ValueError as exc:
        api_url, error_url = None, str(exc)
    confirmar_crudo = env.get(ENV_CONFIRMAR, "").strip().lower()
    confirmar = {"": "nunca", "nunca": "nunca", "siempre": "siempre"}.get(confirmar_crudo)
    return Config(carpetas, origen, api_url, error_url, modo_pruebas, confirmar)


def leer_clave(env: Mapping[str, str] | None = None) -> str:
    """La clave de `VINTU_API_KEY`, o CONFIGURATION_ERROR sin decir nada de su valor."""
    valor = (os.environ if env is None else env).get(ENV_CLAVE, "")
    if not valor:
        raise errores.configuracion(
            "Falta la clave de API: configura la variable de entorno VINTU_API_KEY con una "
            "clave dedicada que solo tenga el permiso de subir comprobantes."
        )
    if not CLAVE.fullmatch(valor):
        raise errores.configuracion(
            "La variable VINTU_API_KEY no tiene el formato de una clave de Vintu (vk_live_…)."
        )
    return valor


def comprobar_base(config: Config) -> str:
    """URL base o CONFIGURATION_ERROR."""
    if config.api_url is None:
        raise errores.configuracion(
            "La variable VINTU_API_URL no es válida: " + (config.error_url or "revísala") + "."
        )
    return config.api_url
