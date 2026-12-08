"""Cliente de la API pública: solo `POST /v1/comprobantes` y `GET /v1/operaciones/{id}`.

- La URL se construye solo con la base configurada y valores validados (R10, R16); nunca
  se siguen redirecciones ni `enlaces` de una respuesta.
- La subida reintenta con la MISMA key solo donde lo dice la tabla de errores (R8).
- Una respuesta que no cumple el esquema se convierte en `UNEXPECTED_RESPONSE` sin
  reproducir el cuerpo (R20).
"""

from __future__ import annotations

import ssl
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

import anyio
import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from . import __version__, errores, registro
from .rutas import ArchivoLeido

USER_AGENT = f"vintu-mcp-local/{__version__}"
PLAZO_SUBIDA = 150.0
ESPERAS = (2, 4, 8)
MAX_REINTENTOS = 3
TIMEOUT = httpx.Timeout(connect=10.0, read=60.0, write=60.0, pool=10.0)
FINALES = frozenset({"completada", "rechazada", "fallida"})

# Estados de error que cada operación puede devolver según el OpenAPI fijado.
ERRORES_SUBIDA = frozenset({401, 403, 404, 408, 409, 413, 415, 422, 429, 503})
ERRORES_OPERACION = frozenset({401, 403, 404, 422, 429, 503})
CAMPOS_OPERACION = (
    "id",
    "estado",
    "empresa_id",
    "comprobante_id",
    "motivo",
    "creado_en",
    "actualizado_en",
    "terminado_en",
)


class Operacion(BaseModel):
    """`Operation` del OpenAPI sin `enlaces`, que se ignora. `motivo` es un código
    (`cuota_agotada`, `ilegible`…), nunca texto libre."""

    model_config = ConfigDict(extra="ignore")

    id: UUID
    estado: Literal["pendiente", "en_proceso", "completada", "rechazada", "fallida"]
    empresa_id: UUID
    comprobante_id: UUID | None = None
    motivo: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{0,63}$")
    creado_en: AwareDatetime
    actualizado_en: AwareDatetime
    terminado_en: AwareDatetime | None = None


@dataclass(frozen=True)
class Respuesta:
    operacion: dict[str, Any]  # los valores de la API tal cual, sin `enlaces`
    id_peticion: str
    http: int


def _id_valido(valor: Any) -> str | None:
    if isinstance(valor, str) and errores.ID_PETICION.fullmatch(valor):
        return valor
    return None


def _retry_after(respuesta: httpx.Response) -> int | None:
    valor = respuesta.headers.get("retry-after", "").strip()
    return int(valor) if valor.isdecimal() and len(valor) <= 6 else None


def _inesperada(respuesta: httpx.Response) -> errores.ErrorHerramienta:
    return errores.ErrorHerramienta(
        errores.UNEXPECTED_RESPONSE,
        f"Vintu respondió de forma inesperada (HTTP {respuesta.status_code}). No se "
        "reproduce la respuesta; si se repite, avisa a soporte con el id_peticion.",
        id_peticion=_id_valido(respuesta.headers.get("x-request-id")) or errores.id_local(),
        http=respuesta.status_code,
    )


def interpretar(respuesta: httpx.Response, correcto: int, esperados: frozenset[int]) -> Respuesta:
    """Operación validada, o el error de la API con su código tal cual, o
    `UNEXPECTED_RESPONSE`."""
    estado = respuesta.status_code
    cabecera = _id_valido(respuesta.headers.get("x-request-id"))
    if estado == correcto:
        try:
            datos = respuesta.json()
            Operacion.model_validate(datos)
        except (ValueError, ValidationError):
            raise _inesperada(respuesta) from None
        operacion = {campo: datos.get(campo) for campo in CAMPOS_OPERACION}
        return Respuesta(operacion, cabecera or errores.id_local(), estado)
    if estado not in esperados:
        raise _inesperada(respuesta)
    try:
        cuerpo = respuesta.json()
        error = cuerpo["error"]
        codigo, mensaje = error["codigo"], error["mensaje"]
    except (ValueError, KeyError, TypeError):
        raise _inesperada(respuesta) from None
    if not (
        isinstance(codigo, str)
        and errores.CODIGO_API.fullmatch(codigo)
        and isinstance(mensaje, str)
    ):
        raise _inesperada(respuesta)
    return_id = _id_valido(error.get("id_peticion")) or cabecera or errores.id_local()
    raise errores.ErrorHerramienta(
        codigo,
        mensaje,
        id_peticion=return_id,
        reintentar_en=_retry_after(respuesta),
        http=estado,
    )


def reintentable(error: errores.ErrorHerramienta) -> bool:
    """Tabla de errores: 408, `409 IDEMPOTENCY_IN_PROGRESS`, 429, 503 y sin respuesta."""
    if error.codigo == errores.NETWORK_ERROR:
        return True
    if error.http in (408, 429, 503):
        return True
    return error.http == 409 and error.codigo == "IDEMPOTENCY_IN_PROGRESS"


def _sin_respuesta() -> errores.ErrorHerramienta:
    return errores.ErrorHerramienta(
        errores.NETWORK_ERROR,
        "No hubo respuesta de Vintu (red, TLS o tiempo agotado). Repetir la misma llamada "
        "no duplica la subida.",
    )


def contexto_tls() -> ssl.SSLContext:
    """Almacén de certificados del sistema (proxys corporativos con inspección TLS)."""
    import truststore

    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


class ClienteApi:
    def __init__(
        self,
        base: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        dormir: Callable[[float], Awaitable[None]] = anyio.sleep,
        reloj: Callable[[], float] = time.monotonic,
        plazo: float = PLAZO_SUBIDA,
        esperas: tuple[int, ...] = ESPERAS,
        max_reintentos: int = MAX_REINTENTOS,
    ) -> None:
        self.base = base.rstrip("/")
        self._transport = transport
        self._dormir = dormir
        self._reloj = reloj
        self._plazo = plazo
        self._esperas = esperas
        self._max_reintentos = max_reintentos

    def _cliente(self) -> httpx.AsyncClient:
        verify: ssl.SSLContext | bool = contexto_tls() if self.base.startswith("https://") else True
        return httpx.AsyncClient(
            follow_redirects=False,
            timeout=TIMEOUT,
            verify=verify,
            transport=self._transport,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )

    async def subir(
        self, clave: str, empresa_ruc: str, archivo: ArchivoLeido, key: str
    ) -> Respuesta:
        url = self.base + "/v1/comprobantes"
        cabeceras = {"Authorization": f"Bearer {clave}", "Idempotency-Key": key}
        inicio = self._reloj()
        intento = 0
        sha = archivo.sha256[:8]
        async with self._cliente() as cliente:
            while True:
                restante = self._plazo - (self._reloj() - inicio)
                try:
                    with anyio.fail_after(max(restante, 0.001)):
                        respuesta = await cliente.post(
                            url,
                            headers=cabeceras,
                            data={"empresa_ruc": empresa_ruc},
                            files={"archivo": (archivo.nombre, archivo.contenido, archivo.tipo)},
                        )
                    return interpretar(respuesta, 202, ERRORES_SUBIDA)
                except errores.ErrorHerramienta as exc:
                    if not reintentable(exc):
                        raise
                    ultimo = exc
                except httpx.DecodingError:
                    raise errores.ErrorHerramienta(
                        errores.UNEXPECTED_RESPONSE,
                        "Vintu respondió de forma inesperada (cuerpo ilegible).",
                    ) from None
                except (httpx.TransportError, TimeoutError):
                    ultimo = _sin_respuesta()
                espera = (
                    ultimo.reintentar_en
                    if ultimo.reintentar_en is not None
                    else self._esperas[min(intento, len(self._esperas) - 1)]
                )
                transcurrido = self._reloj() - inicio
                if intento >= self._max_reintentos or transcurrido + espera > self._plazo:
                    ultimo.reintentar_en = espera
                    raise ultimo
                intento += 1
                registro.evento(
                    "subida_reintento",
                    sha=sha,
                    intento=intento,
                    codigo=ultimo.codigo,
                    http=ultimo.http,
                    espera=espera,
                )
                await self._dormir(espera)

    async def operacion(self, clave: str, id_operacion: UUID) -> Respuesta:
        # La URL sale de la base configurada y del UUID ya validado, en su forma canónica.
        url = f"{self.base}/v1/operaciones/{UUID(str(id_operacion))}"
        async with self._cliente() as cliente:
            try:
                respuesta = await cliente.get(url, headers={"Authorization": f"Bearer {clave}"})
            except httpx.DecodingError:
                raise errores.ErrorHerramienta(
                    errores.UNEXPECTED_RESPONSE,
                    "Vintu respondió de forma inesperada (cuerpo ilegible).",
                ) from None
            except httpx.TransportError:
                raise _sin_respuesta() from None
        return interpretar(respuesta, 200, ERRORES_OPERACION)
