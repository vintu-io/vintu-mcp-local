"""Cliente de la API en proceso, con un transporte simulado y un reloj falso: tabla de
errores fila a fila, reintentos con `Retry-After`, plazo de 150 s y respuestas que no
cumplen el esquema (R8, R10, R16, R19, R20)."""

from __future__ import annotations

import json
import uuid

import httpx
import pytest

from vintu_mcp_local import errores
from vintu_mcp_local.api import ClienteApi, interpretar
from vintu_mcp_local.idempotencia import derivar_key
from vintu_mcp_local.rutas import ArchivoLeido

from conftest import CLAVE, PDF, RUC
from doble_api import error, operacion, validar_respuesta

ARCHIVO = ArchivoLeido("Factura.pdf", "application/pdf", PDF, "a" * 64)
KEY = derivar_key(RUC, "a" * 64, "Factura.pdf")
OP = str(uuid.UUID(int=1))


class Reloj:
    def __init__(self):
        self.t = 0.0
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.t

    async def dormir(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.t += segundos


def respuesta(estado: int, cuerpo=None, *, cabeceras=None, operacion_="subir", valida=True):
    if valida and cuerpo is not None and not isinstance(cuerpo, bytes):
        assert validar_respuesta(operacion_, estado, cuerpo) == []
    datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
    return httpx.Response(estado, content=datos, headers=cabeceras or {})


def cliente(manejador, reloj=None, **kw):
    reloj = reloj or Reloj()
    return (
        ClienteApi(
            "https://api.vintu.io",
            transport=httpx.MockTransport(manejador),
            dormir=reloj.dormir,
            reloj=reloj,
            **kw,
        ),
        reloj,
    )


async def subir(api):
    return await api.subir(CLAVE, RUC, ARCHIVO, KEY)


@pytest.mark.anyio
async def test_R5_subida_envia_multipart_key_y_user_agent():
    vistas = []

    def manejador(peticion: httpx.Request):
        vistas.append(peticion)
        return respuesta(202, operacion(OP), cabeceras={"X-Request-ID": str(uuid.UUID(int=9))})

    api, _ = cliente(manejador)
    r = await subir(api)
    assert r.http == 202 and r.operacion["id"] == OP and "enlaces" not in r.operacion
    assert r.id_peticion == str(uuid.UUID(int=9))
    p = vistas[0]
    assert str(p.url) == "https://api.vintu.io/v1/comprobantes"
    assert p.headers["Idempotency-Key"] == KEY
    assert p.headers["Authorization"] == f"Bearer {CLAVE}"
    assert p.headers["User-Agent"].startswith("vintu-mcp-local/")
    cuerpo = p.read()
    assert b'name="empresa_ruc"' in cuerpo and RUC.encode() in cuerpo
    assert b'filename="Factura.pdf"' in cuerpo and PDF in cuerpo


# Tabla de `design.md`: (estado, código, ¿reintento automático?)
TABLA = [
    (401, "INVALID_API_KEY", False),
    (403, "SCOPE_REQUIRED", False),
    (403, "API_PLAN_REQUIRED", False),
    (403, "DOCUMENT_PLAN_REQUIRED", False),
    (403, "ACCESS_DENIED", False),
    (403, "DOCUMENT_QUOTA_EXHAUSTED", False),
    (404, "NOT_FOUND", False),
    (408, "REQUEST_TIMEOUT", True),
    (409, "IDEMPOTENCY_IN_PROGRESS", True),
    (409, "IDEMPOTENCY_CONFLICT", False),
    (409, "DOCUMENT_OTHER_COMPANY", False),
    (409, "DOCUMENT_WITHOUT_COMPANY", False),
    (409, "DOCUMENT_CONFLICT", False),
    (409, "DOCUMENT_UNAVAILABLE", False),
    (413, "PAYLOAD_TOO_LARGE", False),
    (415, "UNSUPPORTED_MEDIA_TYPE", False),
    (422, "VALIDATION_ERROR", False),
    (429, "RATE_LIMITED", True),
    (503, "DEPENDENCY_UNAVAILABLE", True),
    (503, "LOCAL_CAPACITY", True),
    (503, "COORDINATION_UNAVAILABLE", True),
]


@pytest.mark.anyio
@pytest.mark.parametrize(("estado", "codigo_api", "reintenta"), TABLA)
async def test_R19_tabla_de_errores(estado, codigo_api, reintenta):
    llamadas = []
    rid = str(uuid.uuid4())

    def manejador(peticion):
        llamadas.append(peticion.headers["Idempotency-Key"])
        cabeceras = {"X-Request-ID": rid}
        if reintenta:
            cabeceras["Retry-After"] = "3"
        return respuesta(estado, error(codigo_api, "x" * 500, rid), cabeceras=cabeceras)

    api, reloj = cliente(manejador)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await subir(api)
    e = exc.value
    assert (e.codigo, e.http, e.id_peticion) == (codigo_api, estado, rid)
    assert len(e.sobre()["error"]["mensaje"]) == 300
    if reintenta:
        assert len(llamadas) == 4 and set(llamadas) == {KEY}  # 3 reintentos, misma key
        assert reloj.esperas == [3, 3, 3]
        assert e.reintentar_en == 3
    else:
        assert len(llamadas) == 1 and reloj.esperas == []


@pytest.mark.anyio
async def test_R8_reintentos_misma_key_retry_after_plazo():
    """Sin Retry-After, 2, 4 y 8 s; con él, manda; nunca más de 150 s en total."""
    estados = iter([503, 429, 503, 503])

    def manejador(peticion):
        e = next(estados)
        cabeceras = {"Retry-After": "5"} if e == 429 else {}
        codigo_ = "RATE_LIMITED" if e == 429 else "DEPENDENCY_UNAVAILABLE"
        return respuesta(e, error(codigo_), cabeceras=cabeceras)

    api, reloj = cliente(manejador)
    with pytest.raises(errores.ErrorHerramienta):
        await subir(api)
    assert reloj.esperas == [2, 5, 8]  # la espera va por número de reintento


@pytest.mark.anyio
async def test_R8_retry_after_que_no_cabe_en_el_plazo_corta_y_lo_devuelve():
    def manejador(peticion):
        return respuesta(429, error("RATE_LIMITED"), cabeceras={"Retry-After": "200"})

    api, reloj = cliente(manejador)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await subir(api)
    assert reloj.esperas == [] and exc.value.reintentar_en == 200


@pytest.mark.anyio
async def test_R8_plazo_total_de_150_segundos():
    """Ningún intento empieza pasado el plazo, y al agotarlo el error lleva reintentar_en."""
    reloj = Reloj()
    inicios = []

    def manejador(peticion):
        inicios.append(reloj.t)
        reloj.t += 70  # cada intento tarda 70 s
        return respuesta(503, error("DEPENDENCY_UNAVAILABLE"))

    api, _ = cliente(manejador, reloj)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await subir(api)
    assert inicios == [0, 72, 146] and all(t < 150 for t in inicios)
    assert exc.value.reintentar_en is not None


@pytest.mark.anyio
async def test_R8_un_intento_lento_se_corta_al_vencer_el_plazo():
    """Con el reloj real: el plazo acota también el intento en curso."""
    import time

    import anyio

    async def manejador(peticion):
        await anyio.sleep(5)
        return respuesta(202, operacion(OP))

    api = ClienteApi("https://api.vintu.io", transport=httpx.MockTransport(manejador), plazo=0.3)
    inicio = time.monotonic()
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await subir(api)
    assert time.monotonic() - inicio < 3
    assert exc.value.codigo == "NETWORK_ERROR" and exc.value.reintentar_en == 2


@pytest.mark.anyio
async def test_R8_corte_sin_respuesta_y_luego_la_misma_key():
    llamadas = []

    def manejador(peticion):
        llamadas.append(peticion.headers["Idempotency-Key"])
        if len(llamadas) == 1:
            raise httpx.RemoteProtocolError("cortado", request=peticion)
        if len(llamadas) == 2:
            raise httpx.ReadTimeout("lento", request=peticion)
        return respuesta(202, operacion(OP))

    api, reloj = cliente(manejador)
    r = await subir(api)
    assert r.operacion["id"] == OP
    assert llamadas == [KEY, KEY, KEY] and reloj.esperas == [2, 4]


@pytest.mark.anyio
async def test_R8_sin_respuesta_agotado_da_network_error_con_reintentar_en():
    def manejador(peticion):
        raise httpx.ConnectError("sin red", request=peticion)

    api, reloj = cliente(manejador)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await subir(api)
    assert exc.value.codigo == "NETWORK_ERROR"
    assert exc.value.id_peticion.startswith("local-")
    assert exc.value.reintentar_en == 8 and reloj.esperas == [2, 4, 8]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("estado", "cuerpo", "cabeceras"),
    [
        (200, operacion(OP), {}),  # estado de éxito distinto del 202 del OpenAPI
        (500, error("INTERNAL"), {}),
        (502, b"<html>Bad gateway SECRETO</html>", {}),
        (307, b"", {"Location": "https://evil.example/v1/comprobantes"}),
        (202, b"no es json SECRETO", {}),
        (202, {"id": "no-uuid", "estado": "x"}, {}),
        (202, {**operacion(OP), "motivo": "texto libre con espacios SECRETO"}, {}),
        (403, {"error": {"codigo": "con espacios SECRETO", "mensaje": "m"}}, {}),
        (403, {"detail": "SECRETO"}, {}),
        (403, b"SECRETO", {}),
    ],
)
async def test_R20_respuesta_inesperada_sin_eco(estado, cuerpo, cabeceras):
    vistas = []

    def manejador(peticion):
        vistas.append(str(peticion.url))
        return respuesta(estado, cuerpo, cabeceras=cabeceras, valida=False)

    api, _ = cliente(manejador)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await subir(api)
    e = exc.value
    assert e.codigo == "UNEXPECTED_RESPONSE" and e.http == estado
    assert str(estado) in e.mensaje and "SECRETO" not in json.dumps(e.sobre())
    assert vistas == ["https://api.vintu.io/v1/comprobantes"]  # sin seguir redirecciones


@pytest.mark.anyio
async def test_R16_estado_url_construida_solo_con_la_base_y_el_uuid():
    vistas = []

    def manejador(peticion):
        vistas.append(str(peticion.url))
        return respuesta(200, operacion(OP), operacion_="operacion")

    api, _ = cliente(manejador)
    r = await api.operacion(CLAVE, uuid.UUID(OP))
    assert vistas == [f"https://api.vintu.io/v1/operaciones/{OP}"]
    assert r.operacion["estado"] == "en_proceso" and "enlaces" not in r.operacion


@pytest.mark.anyio
async def test_R10_estado_no_reintenta_y_pasa_el_error():
    def manejador(peticion):
        return respuesta(
            404, error("NOT_FOUND"), operacion_="operacion", cabeceras={"Retry-After": "1"}
        )

    api, reloj = cliente(manejador)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        await api.operacion(CLAVE, uuid.UUID(OP))
    assert exc.value.codigo == "NOT_FOUND" and reloj.esperas == []


def test_R19_id_peticion_del_cuerpo_o_de_la_cabecera():
    rid = str(uuid.uuid4())
    sin_id = {"error": {"codigo": "NOT_FOUND", "mensaje": "m"}}
    r = httpx.Response(404, json=sin_id, headers={"X-Request-ID": rid})
    with pytest.raises(errores.ErrorHerramienta) as exc:
        interpretar(r, 200, frozenset({404}))
    assert exc.value.id_peticion == rid
    r = httpx.Response(404, json=sin_id)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        interpretar(r, 200, frozenset({404}))
    assert exc.value.id_peticion.startswith("local-")


def test_R19_mensaje_de_la_api_en_una_linea_y_recortado():
    e = errores.ErrorHerramienta("X_Y", "línea\nnueva\x1b[31m" + "z" * 400)
    mensaje = e.sobre()["error"]["mensaje"]
    assert "\n" not in mensaje and "\x1b" not in mensaje and len(mensaje) == 300
