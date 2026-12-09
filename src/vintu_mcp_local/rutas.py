"""Política de rutas (R12–R15; `design.md` del contrato, «Política de rutas»).

El orden importa: primero se comprueba DÓNDE está la ruta y solo después si existe, para
que una ruta de fuera no sirva de oráculo. Nada aquí abre un archivo hasta que la ruta
pasó la forma, la contención, los ocultos, la extensión, el tipo de archivo y los enlaces
duros; y al abrirlo se comprueba sobre el descriptor que es el mismo archivo.
"""

from __future__ import annotations

import hashlib
import ntpath
import os
import posixpath
import re
import stat
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from . import errores
from .config import ES_WINDOWS, contiene
from .nombre import nombre_a_enviar

MAX_BYTES = 10 * 1024 * 1024
EXTENSIONES = {
    ".pdf": "application/pdf",
    ".xml": "application/xml",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
_PDF = b"%PDF-"
_PNG = b"\x89PNG\r\n\x1a\n"
_JPEG = b"\xff\xd8\xff"
_BOM = b"\xef\xbb\xbf"

# Nombres de dispositivo de Windows: valen con cualquier extensión y con espacios antes
# del punto («NUL.pdf», «nul .xml»).
_SUPERINDICES = ("¹", "²", "³")
RESERVADOS = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", "CLOCK$"}
    | {f"{p}{n}" for p in ("COM", "LPT") for n in [*"0123456789", *_SUPERINDICES]}
)
_INVALIDOS_WINDOWS = set('<>"|?*')
_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]+://")


@dataclass(frozen=True)
class ArchivoValidado:
    real: str
    nombre: str  # último componente de la ruta real
    extension: str
    dev: int
    ino: int


@dataclass(frozen=True)
class ArchivoLeido:
    nombre: str  # el que se envía: saneado igual que la pasarela
    tipo: str
    contenido: bytes
    sha256: str

    @property
    def bytes(self) -> int:
        return len(self.contenido)


def _no_permitida(motivo: str) -> errores.ErrorHerramienta:
    return errores.ruta_no_permitida(motivo)


def es_unc(ruta: str, windows: bool = ES_WINDOWS) -> bool:
    return windows and ruta.replace("/", "\\").startswith("\\\\")


def forma_sospechosa(ruta: str, *, windows: bool, unc_permitido: bool) -> str | None:
    """Motivo si la ruta, tal como llega, tiene una forma que no se admite (paso 3)."""
    if "\x00" in ruta:
        return "forma"
    if _URL.match(ruta):
        return "url"
    if not windows:
        return None
    p = ruta.replace("/", "\\")
    if p.startswith(("\\\\?\\", "\\\\.\\", "\\??\\")):
        return "prefijo_dispositivo"
    if p.startswith("\\\\") and not unc_permitido:
        return "unc"
    unidad, resto = ntpath.splitdrive(p)
    if ":" in resto or (unidad and not unidad.startswith("\\\\") and len(unidad) != 2):
        return "flujo_alternativo"
    if unidad and not unidad.startswith("\\\\") and resto and not resto.startswith("\\"):
        return "relativa_a_unidad"  # «C:factura.pdf»: depende del directorio de esa unidad
    if not unidad and p.startswith("\\"):
        return "relativa_a_unidad"  # «\factura.pdf»: depende de la unidad actual
    for componente in resto.split("\\"):
        if componente in ("", ".", ".."):
            continue
        if any(c in _INVALIDOS_WINDOWS or ord(c) < 32 for c in componente):
            return "caracter_invalido"
        if componente != componente.rstrip(" ."):
            return "punto_o_espacio_final"  # Windows los quita y «x.pdf.» abriría «x.pdf»
        if componente.split(".", 1)[0].rstrip(" ").upper() in RESERVADOS:
            return "dispositivo"
    return None


def ruta_desde_root(uri: str, windows: bool = ES_WINDOWS) -> str | None:
    """Ruta local de un *root* `file://`, o None si no es un archivo local utilizable."""
    try:
        partes = urlsplit(uri)
    except ValueError:
        return None
    if partes.scheme.lower() != "file" or partes.query or partes.fragment:
        return None
    ruta = unquote(partes.path)
    if "\x00" in ruta:
        return None
    host = partes.netloc
    if windows:
        if host and host.lower() != "localhost":
            ruta = "\\\\" + host + ruta.replace("/", "\\")  # file://servidor/recurso → UNC
        else:
            if re.match(r"/[A-Za-z]:", ruta):
                ruta = ruta[1:]
            ruta = ruta.replace("/", "\\")
    elif host and host.lower() != "localhost":
        return None
    return ruta or None


def admisibles(carpetas: Sequence[str], roots: Iterable[str] | None) -> list[str]:
    """Carpetas admisibles: las configuradas, recortadas por los *roots* si los hay (R12).

    `roots` son rutas locales ya resueltas. Un *root* solo restringe: la carpeta admisible
    es la intersección de cada carpeta configurada con cada *root*. Sin *roots* utilizables
    (ausentes, vacíos o que fallaron) manda la configuración.
    """
    raices = list(roots or [])
    if not raices:
        return list(carpetas)
    resultado: list[str] = []
    for carpeta in carpetas:
        for raiz in raices:
            if contiene(raiz, carpeta):
                candidata = carpeta
            elif contiene(carpeta, raiz):
                candidata = raiz
            else:
                continue
            if candidata not in resultado:
                resultado.append(candidata)
    return resultado


def resolver_roots(uris: Iterable[str]) -> list[str]:
    """Rutas reales de los *roots* que son carpetas locales existentes."""
    reales: list[str] = []
    for uri in uris:
        ruta = ruta_desde_root(uri)
        if ruta is None or not os.path.isabs(ruta):
            continue
        try:
            real = os.path.realpath(ruta, strict=True)
        except OSError:
            continue
        if os.path.isdir(real) and real not in reales:
            reales.append(real)
    return reales


def _componentes(relativa: str) -> list[str]:
    return [c for c in re.split(r"[\\/]", relativa) if c not in ("", ".")]


def _oculta(real: str, carpetas: Sequence[str]) -> bool:
    """Algún componente entre la carpeta configurada que la contiene y el archivo empieza
    por `.` (`.ssh`, `.env`, `.git`). Se mide contra la carpeta CONFIGURADA, no contra un
    *root* más estrecho, que podría ser él mismo una carpeta oculta."""
    for carpeta in carpetas:
        if contiene(carpeta, real):
            relativa = os.path.relpath(real, carpeta)
            return any(c.startswith(".") for c in _componentes(relativa))
    return True


def _contenedora(real: str, carpetas: Sequence[str]) -> str | None:
    return next((c for c in carpetas if contiene(c, real)), None)


def _extension(nombre: str) -> str:
    return os.path.splitext(nombre)[1].lower()


def contencion_lexica(ruta: str, prefijos: Sequence[str], *, windows: bool) -> str | None:
    """El prefijo que contiene a `ruta` comparando solo cadenas, sin tocar el disco ni la
    red. `ruta` y los prefijos son absolutos; sin distinguir mayúsculas en Windows."""
    pm = ntpath if windows else posixpath
    normal = pm.normcase(pm.normpath(ruta))
    for prefijo in prefijos:
        base = pm.normcase(pm.normpath(prefijo))
        try:
            if pm.commonpath([base, normal]) == base:
                return prefijo
        except ValueError:  # otra unidad u otro servidor
            continue
    return None


def validar_ruta(
    ruta: str,
    admitidas: Sequence[str],
    configuradas: Sequence[str],
    *,
    prefijos: Sequence[str] | None = None,
    windows: bool = ES_WINDOWS,
) -> ArchivoValidado:
    """Comprueba la ruta sin abrir el archivo. `admitidas` (reales) son las carpetas
    configuradas recortadas por los *roots*; `configuradas` (reales), las de la
    configuración, contra las que se miden los componentes ocultos; `prefijos`, las
    carpetas configuradas tal como se escribieron y como rutas reales, para la contención
    léxica previa a cualquier acceso al disco."""
    if not isinstance(ruta, str) or not ruta.strip():
        raise errores.ErrorHerramienta(errores.VALIDATION_ERROR, "Falta la ruta del archivo.")
    pm = ntpath if windows else posixpath
    unc_permitido = any(es_unc(c, windows) for c in admitidas)
    motivo = forma_sospechosa(ruta, windows=windows, unc_permitido=unc_permitido)
    if motivo is None and ruta.startswith("~"):
        ruta = os.path.expanduser(ruta)  # solo lee el entorno
        motivo = forma_sospechosa(ruta, windows=windows, unc_permitido=unc_permitido)
    if motivo is not None:
        raise _no_permitida(motivo)
    # Un `..` permite salir y volver a entrar («P/../fuera/x/../../P/a.xml»), y resolverlo
    # obligaría a mirar en el disco lo que hay fuera. Un comprobante no lo necesita.
    if ".." in re.split(r"[\\/]" if windows else r"/", ruta):
        raise _no_permitida("recorrido")

    if not pm.isabs(ruta):
        if len(admitidas) != 1:
            raise errores.ErrorHerramienta(
                errores.VALIDATION_ERROR,
                "Hay varias carpetas permitidas: pasa la ruta absoluta del archivo.",
            )
        ruta = pm.join(admitidas[0], ruta)

    # 4. Contención ANTES de tocar el disco o la red: solo con cadenas. Una ruta de fuera
    # (también una UNC de otro servidor) se rechaza sin `realpath`, `stat` ni `open`, y la
    # respuesta es la misma exista o no.
    lexica = pm.normpath(ruta)
    prefijo = contencion_lexica(lexica, list(prefijos or configuradas), windows=windows)
    if prefijo is None:
        raise _no_permitida("fuera")
    relativa = pm.relpath(pm.normcase(lexica), pm.normcase(pm.normpath(prefijo)))
    if any(c.startswith(".") for c in _componentes(relativa)):
        raise _no_permitida("oculto")
    if _extension(pm.basename(lexica)) not in EXTENSIONES:
        raise _extension_no_admitida()

    # Desde aquí solo se mira dentro de una carpeta configurada (sin `..`), y lo de fuera
    # solo se alcanza por un enlace que ya está dentro.
    try:
        real = os.path.realpath(ruta, strict=True)
    except (FileNotFoundError, NotADirectoryError):
        # Un enlace de dentro hacia fuera no debe servir de oráculo: si la ruta resuelta
        # sale, se responde lo mismo que si existiera.
        laxa = os.path.realpath(ruta)
        if _contenedora(laxa, admitidas) is None:
            raise _no_permitida("fuera") from None
        if _oculta(laxa, configuradas):
            raise _no_permitida("oculto") from None
        raise errores.ErrorHerramienta(
            errores.FILE_NOT_FOUND,
            "No hay ningún archivo en esa ruta dentro de las carpetas permitidas; pide al "
            "usuario la ruta correcta.",
        ) from None
    except OSError:  # bucle de enlaces, permiso denegado…
        raise _no_permitida("no_resoluble") from None

    if _contenedora(real, admitidas) is None:
        raise _no_permitida("fuera")
    if _oculta(real, configuradas):
        raise _no_permitida("oculto")
    nombre = os.path.basename(real)
    extension = _extension(nombre)
    if extension not in EXTENSIONES:
        raise _extension_no_admitida()

    try:
        info = os.lstat(real)
    except OSError:
        raise _no_permitida("no_resoluble") from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise _no_permitida("no_regular")
    if info.st_nlink > 1:
        raise errores.ErrorHerramienta(
            errores.PATH_NOT_ALLOWED,
            "El archivo tiene más de un enlace duro y no se sube por seguridad. Pide al "
            "usuario que haga una copia normal del archivo en la carpeta permitida.",
            motivo="enlace_duro",
        )
    return ArchivoValidado(real, nombre, extension, info.st_dev, info.st_ino)


def _extension_no_admitida() -> errores.ErrorHerramienta:
    return errores.ErrorHerramienta(
        errores.UNSUPPORTED_MEDIA_TYPE,
        "Solo se suben archivos PDF, XML, JPG o PNG.",
        motivo="extension",
    )


def tipo_por_firma(extension: str, cabeza: bytes) -> str | None:
    """Tipo si la firma del contenido corresponde a la extensión (paso 8). Reproduce el
    primer paso de `detect` de la pasarela, que sigue siendo la autoridad."""
    if extension == ".pdf":
        return "application/pdf" if cabeza.startswith(_PDF) else None
    if extension == ".png":
        return "image/png" if cabeza.startswith(_PNG) else None
    if extension in (".jpg", ".jpeg"):
        return "image/jpeg" if cabeza.startswith(_JPEG) else None
    if extension == ".xml":
        limpia = cabeza.removeprefix(_BOM).lstrip(b" \t\r\n")
        return "application/xml" if limpia.startswith(b"<") else None
    return None


_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_BINARY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
    # Si alguien cambiara el archivo por un FIFO, abrirlo no se queda esperando.
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_NOCTTY", 0)
    | getattr(os, "O_CLOEXEC", 0)
)


def _mismo_archivo(validado: ArchivoValidado, info: os.stat_result) -> bool:
    return (info.st_dev, info.st_ino) == (validado.dev, validado.ino)


def leer_comprobado(validado: ArchivoValidado) -> ArchivoLeido:
    """Abre, comprueba sobre el descriptor que es el mismo archivo, mide y lee como mucho
    10 MB + 1 byte (paso 7); después, la firma (paso 8). Los bytes leídos son los que se
    envían (paso 9)."""
    try:
        fd = os.open(validado.real, _FLAGS)
    except FileNotFoundError:
        raise errores.ErrorHerramienta(
            errores.FILE_NOT_FOUND, "El archivo ya no está en esa ruta."
        ) from None
    except OSError:
        raise _no_permitida("apertura") from None
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or not _mismo_archivo(validado, info)
            or info.st_nlink > 1
        ):
            raise _no_permitida("cambio")
        if info.st_size == 0:
            raise _vacio()
        if info.st_size > MAX_BYTES:
            raise _grande()
        partes: list[bytes] = []
        leidos = 0
        while leidos <= MAX_BYTES:
            trozo = os.read(fd, min(1024 * 1024, MAX_BYTES + 1 - leidos))
            if not trozo:
                break
            partes.append(trozo)
            leidos += len(trozo)
    finally:
        os.close(fd)
    contenido = b"".join(partes)
    if len(contenido) > MAX_BYTES:
        raise _grande()
    if not contenido:
        raise _vacio()
    tipo = tipo_por_firma(validado.extension, contenido[:1024])
    if tipo is None:
        raise errores.ErrorHerramienta(
            errores.UNSUPPORTED_MEDIA_TYPE,
            "El contenido del archivo no corresponde a su extensión; solo se suben PDF, XML, "
            "JPG o PNG.",
            motivo="firma",
        )
    return ArchivoLeido(
        nombre=nombre_a_enviar(validado.nombre, tipo),
        tipo=tipo,
        contenido=contenido,
        sha256=hashlib.sha256(contenido).hexdigest(),
    )


def _vacio() -> errores.ErrorHerramienta:
    return errores.ErrorHerramienta(errores.VALIDATION_ERROR, "El archivo está vacío.")


def _grande() -> errores.ErrorHerramienta:
    return errores.ErrorHerramienta(
        errores.PAYLOAD_TOO_LARGE, "El archivo supera 10 MB; pide uno más pequeño."
    )
