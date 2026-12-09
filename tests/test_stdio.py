"""Extremo a extremo por stdio, con el cliente del SDK, contra el doble de la API validado
con el OpenAPI fijado (T14, R29). Cada prueba lanza el programa real como subproceso."""

from __future__ import annotations

import hashlib
import json
import uuid

import anyio
import jsonschema
import pytest
from mcp_types import ElicitResult, ErrorData, ListRootsResult, Root

from vintu_mcp_local.idempotencia import derivar_key
from vintu_mcp_local.servidor import DESCRIPCION_SUBIR

from conftest import CLAVE, JPG, PDF, PNG, RUC, XML, cliente_stdio, registro, sobre
from doble_api import Respuesta, error, operacion

MARCA = b"CONTENIDO-SECRETO-DEL-COMPROBANTE"


def textos(resultados) -> str:
    return "\n".join(c.text for r in resultados for c in r.content)


def assert_sin_fugas(entorno, resultados, *rutas):
    """Ni la clave, ni la ruta, ni el nombre, ni el contenido en resultados ni registros."""
    salida = textos(resultados)
    log = registro(entorno)
    prohibidos = [CLAVE, MARCA.decode(), str(entorno.carpeta), entorno.carpeta.name]
    for ruta in rutas:
        prohibidos += [str(ruta), ruta.name]
    for prohibido in prohibidos:
        assert prohibido not in log, f"fuga en el registro: {prohibido!r}"
    for prohibido in prohibidos[:4] + [str(r) for r in rutas]:
        assert prohibido not in salida, f"fuga en el resultado: {prohibido!r}"


@pytest.mark.anyio
async def test_R3_R4_lista_exacta_de_herramientas_y_anotaciones(entorno, doble):
    async with cliente_stdio(entorno, doble) as c:
        herramientas = {t.name: t for t in (await c.list_tools()).tools}
    assert set(herramientas) == {"subir_comprobante", "estado_subida"}
    subir, estado = herramientas["subir_comprobante"], herramientas["estado_subida"]
    a = subir.annotations
    assert (a.read_only_hint, a.destructive_hint, a.idempotent_hint, a.open_world_hint) == (
        False,
        False,
        True,
        False,
    )
    a = estado.annotations
    assert (a.read_only_hint, a.destructive_hint, a.idempotent_hint, a.open_world_hint) == (
        True,
        False,
        True,
        False,
    )
    assert subir.description == DESCRIPCION_SUBIR
    assert "cuenta de Vintu" in subir.description and "consume cuota" in subir.description
    assert "nuevo_intento" in subir.description and "fallida" in subir.description
    assert set(subir.input_schema["properties"]) == {"ruta", "empresa_ruc", "nuevo_intento"}
    assert set(subir.input_schema["required"]) == {"ruta", "empresa_ruc"}
    assert set(estado.input_schema["properties"]) == {"id_operacion", "esperar_segundos"}
    assert subir.output_schema and estado.output_schema
    assert doble.peticiones == []


@pytest.mark.anyio
@pytest.mark.parametrize("modo", ["legacy", "auto"])
async def test_R5_R21_subida_resultado_sin_ruta_ni_contenido(entorno, doble, modo):
    archivos = {
        "Factura Cliente Pérez.pdf": PDF + MARCA,
        "recibo.xml": XML.replace(b"F001-1", MARCA),
        "foto.png": PNG,
        "foto.JPEG": JPG,
    }
    rutas = [entorno.archivo(n, c) for n, c in archivos.items()]
    resultados = []
    async with cliente_stdio(entorno, doble, modo=modo) as c:
        esquema = next(
            t.output_schema for t in (await c.list_tools()).tools if t.name == "subir_comprobante"
        )
        for ruta in rutas:
            r = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
            resultados.append(r)
            assert r.is_error is False, r.content[0].text
            jsonschema.validate(r.structured_content, esquema)
            assert json.loads(r.content[0].text) == r.structured_content
            assert set(r.structured_content) == {"operacion", "archivo"}
            assert "enlaces" not in r.structured_content["operacion"]
    assert doble.violaciones == []
    subidas = doble.subidas()
    assert len(subidas) == 4
    for ruta, r, peticion in zip(rutas, resultados, subidas, strict=True):
        contenido = ruta.read_bytes()
        archivo = r.structured_content["archivo"]
        assert peticion.archivo["contenido"] == contenido  # los bytes leídos y comprobados
        assert archivo["sha256"] == hashlib.sha256(contenido).hexdigest()
        assert archivo["bytes"] == len(contenido)
        assert peticion.archivo["nombre"] == archivo["nombre"]
        assert peticion.cabeceras["idempotency-key"] == derivar_key(
            RUC, archivo["sha256"], archivo["nombre"], 1
        )
        assert peticion.cabeceras["user-agent"].startswith("vintu-mcp-local/")
    assert [r.structured_content["archivo"]["tipo"] for r in resultados] == [
        "application/pdf",
        "application/xml",
        "image/png",
        "image/jpeg",
    ]
    assert resultados[3].structured_content["archivo"]["nombre"] == "foto.jpg"
    assert_sin_fugas(entorno, resultados, *rutas)


@pytest.mark.anyio
async def test_R6_R7_repetir_da_la_misma_operacion_y_nuevo_intento_otra(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    args = {"ruta": str(ruta), "empresa_ruc": RUC}
    async with cliente_stdio(entorno, doble) as c:
        uno = await c.call_tool("subir_comprobante", args)
        dos = await c.call_tool("subir_comprobante", args)
        tres = await c.call_tool("subir_comprobante", {**args, "nuevo_intento": 2})
        fuera = [
            await c.call_tool("subir_comprobante", {**args, "nuevo_intento": n})
            for n in (1, 21, "dos")
        ]
        ruc_malo = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": "123"})
        ruc_unicode = await c.call_tool(
            "subir_comprobante", {"ruta": str(ruta), "empresa_ruc": "٢" * 11}
        )
    ids = [r.structured_content["operacion"]["id"] for r in (uno, dos, tres)]
    assert ids[0] == ids[1] != ids[2]
    keys = [p.cabeceras["idempotency-key"] for p in doble.subidas()]
    assert keys[0] == keys[1] != keys[2] and len(keys) == 3
    for r in [*fuera, ruc_malo, ruc_unicode]:
        assert sobre(r)["codigo"] == "VALIDATION_ERROR"
        assert sobre(r)["id_peticion"].startswith("local-")


# Filas de la tabla de errores que llegan de la API: (estado, código, reintenta).
FILAS_API = [
    (401, "INVALID_API_KEY", False),
    (403, "SCOPE_REQUIRED", False),
    (403, "DOCUMENT_QUOTA_EXHAUSTED", False),
    (404, "NOT_FOUND", False),
    (408, "REQUEST_TIMEOUT", True),
    (409, "IDEMPOTENCY_CONFLICT", False),
    (409, "DOCUMENT_OTHER_COMPANY", False),
    (413, "PAYLOAD_TOO_LARGE", False),
    (415, "UNSUPPORTED_MEDIA_TYPE", False),
    (422, "VALIDATION_ERROR", False),
    (429, "RATE_LIMITED", True),
    (503, "LOCAL_CAPACITY", True),
]


@pytest.mark.anyio
async def test_R19_tabla_de_errores_por_stdio(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    args = {"ruta": str(ruta), "empresa_ruc": RUC}
    async with cliente_stdio(entorno, doble) as c:
        for estado, codigo, reintenta in FILAS_API:
            rid = str(uuid.uuid4())
            veces = 4 if reintenta else 1
            cabeceras = {"Retry-After": "0"} if reintenta else {}
            for _ in range(veces):
                doble.encolar("subir", Respuesta(estado, error(codigo, id_peticion=rid), cabeceras))
            antes = len(doble.subidas())
            e = sobre(await c.call_tool("subir_comprobante", args))
            assert (e["codigo"], e["id_peticion"]) == (codigo, rid)
            assert len(doble.subidas()) - antes == veces
            if reintenta:
                assert e["reintentar_en"] == 0
            if codigo == "IDEMPOTENCY_CONFLICT":  # tabla: defecto y sugerir nuevo_intento
                assert "nuevo_intento" in e["mensaje"] and "defecto" in e["mensaje"]
        # Estado: cada error de la API pasa tal cual, sin reintentos.
        doble.encolar("operacion", Respuesta(404, error("NOT_FOUND")))
        e = sobre(await c.call_tool("estado_subida", {"id_operacion": str(uuid.uuid4())}))
        assert e["codigo"] == "NOT_FOUND"
    assert doble.colas == {"subir": [], "operacion": []}
    assert doble.violaciones == []
    log = registro(entorno)
    assert log.count("evento=defecto_idempotencia") == 1
    assert "ERROR evento=defecto_idempotencia" in log


@pytest.mark.anyio
async def test_R8_corte_retry_after_e_in_progress_con_la_misma_key(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    args = {"ruta": str(ruta), "empresa_ruc": RUC}
    doble.encolar("subir", Respuesta(0, cortar=True))
    doble.encolar(
        "subir",
        Respuesta(409, error("IDEMPOTENCY_IN_PROGRESS"), {"Retry-After": "1"}),
    )
    async with cliente_stdio(entorno, doble) as c:
        inicio = anyio.current_time()
        r = await c.call_tool("subir_comprobante", args)
        transcurrido = anyio.current_time() - inicio
    assert r.is_error is False, r.content[0].text
    keys = [p.cabeceras["idempotency-key"] for p in doble.subidas()]
    assert len(keys) == 3 and len(set(keys)) == 1
    assert transcurrido >= 3  # 2 s tras el corte + 1 s de Retry-After
    assert "evento=subida_reintento" in registro(entorno)
    assert doble.violaciones == []


@pytest.mark.anyio
async def test_R9_dos_subidas_serializadas(entorno, doble):
    a = entorno.archivo("a.pdf", PDF + b"a")
    b = entorno.archivo("b.pdf", PDF + b"b")
    doble.demora_subida = 1.0
    resultados = {}
    async with cliente_stdio(entorno, doble) as c:

        async def subir(nombre, ruta):
            resultados[nombre] = await c.call_tool(
                "subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC}
            )

        async with anyio.create_task_group() as tg:
            tg.start_soon(subir, "a", a)
            tg.start_soon(subir, "b", b)
    assert all(r.is_error is False for r in resultados.values())
    assert len(doble.subidas()) == 2
    assert doble.max_en_curso == 1


@pytest.mark.anyio
async def test_R10_estado_uuid_y_espera(entorno, doble):
    id_ = str(uuid.uuid4())
    async with cliente_stdio(entorno, doble) as c:
        r = await c.call_tool("estado_subida", {"id_operacion": id_})
        assert r.structured_content["estado"] == "en_proceso"
        assert "enlaces" not in r.structured_content
        doble.encolar("operacion", Respuesta(200, operacion(id_, "en_proceso")))
        doble.encolar(
            "operacion",
            Respuesta(
                200,
                operacion(
                    id_,
                    "completada",
                    comprobante_id=str(uuid.uuid4()),
                    terminado_en="2026-11-10T14:33:00+00:00",
                ),
            ),
        )
        inicio = anyio.current_time()
        r = await c.call_tool("estado_subida", {"id_operacion": id_, "esperar_segundos": 30})
        transcurrido = anyio.current_time() - inicio
        assert r.structured_content["estado"] == "completada"
        assert 2 <= transcurrido < 10
        malos = [
            await c.call_tool("estado_subida", {"id_operacion": "../../v1/cuenta"}),
            await c.call_tool("estado_subida", {"id_operacion": id_, "esperar_segundos": 61}),
            await c.call_tool("estado_subida", {"id_operacion": id_, "esperar_segundos": -1}),
        ]
        desconocida = await c.call_tool("listar_archivos", {"carpeta": "/"})
    for m in malos:
        assert sobre(m)["codigo"] == "VALIDATION_ERROR"
    assert sobre(desconocida)["codigo"] == "NOT_FOUND"
    rutas = [p.ruta for p in doble.peticiones]
    assert rutas == [f"/v1/operaciones/{id_}"] * 3
    assert doble.violaciones == []


@pytest.mark.anyio
async def test_R16_redireccion_no_seguida_y_respuesta_inesperada_sin_eco(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    args = {"ruta": str(ruta), "empresa_ruc": RUC}
    doble.encolar(
        "subir",
        Respuesta(307, {}, {"Location": doble.url + "/robado"}, valida=False),
    )
    doble.encolar("subir", Respuesta(502, crudo=b"<html>proxy SECRETO</html>", valida=False))
    doble.encolar("operacion", Respuesta(200, {"id": "x", "SECRETO": 1}, valida=False))
    async with cliente_stdio(entorno, doble) as c:
        r1 = await c.call_tool("subir_comprobante", args)
        r2 = await c.call_tool("subir_comprobante", args)
        r3 = await c.call_tool("estado_subida", {"id_operacion": str(uuid.uuid4())})
    for r, http in ((r1, 307), (r2, 502), (r3, 200)):
        e = sobre(r)
        assert e["codigo"] == "UNEXPECTED_RESPONSE" and str(http) in e["mensaje"]
        assert "SECRETO" not in r.content[0].text
    assert all(p.ruta != "/robado" for p in doble.peticiones)
    assert doble.violaciones == []


@pytest.mark.anyio
async def test_R17_sin_clave_configuration_error_sin_llamar(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    async with cliente_stdio(entorno, doble, quitar_env=("VINTU_API_KEY",)) as c:
        r1 = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
        r2 = await c.call_tool("estado_subida", {"id_operacion": str(uuid.uuid4())})
    async with cliente_stdio(entorno, doble, env={"VINTU_API_KEY": "sk_otra_cosa"}) as c:
        r3 = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
    for r in (r1, r2, r3):
        assert sobre(r)["codigo"] == "CONFIGURATION_ERROR"
    assert "sk_otra_cosa" not in textos([r3]) + registro(entorno)
    assert doble.peticiones == []


@pytest.mark.anyio
async def test_R11_sin_carpetas_validas_configuration_error(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    async with cliente_stdio(entorno, doble, carpetas=[]) as c:
        r1 = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
    async with cliente_stdio(entorno, doble, carpetas=[entorno.home]) as c:
        r2 = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
    for r in (r1, r2):
        assert sobre(r)["codigo"] == "CONFIGURATION_ERROR"
    log = registro(entorno)
    assert "evento=carpeta_rechazada indice=1" in log
    assert str(entorno.home) not in log
    assert doble.peticiones == []


@pytest.mark.anyio
async def test_R12_roots_solo_restringen_y_su_fallo_no_impide(entorno, doble):
    entorno.archivo("cliente-a/x.pdf", PDF)
    otro = entorno.archivo("cliente-b/y.pdf", PDF + b"y")
    dentro = entorno.carpeta / "cliente-a" / "x.pdf"
    modo = {"roots": "estrecho"}

    async def roots(_ctx):
        if modo["roots"] == "falla":
            return ErrorData(code=-32603, message="sin roots")
        if modo["roots"] == "amplio":
            return ListRootsResult(roots=[Root(uri=entorno.raiz.as_uri())])
        return ListRootsResult(roots=[Root(uri=(entorno.carpeta / "cliente-a").as_uri())])

    async with cliente_stdio(entorno, doble, list_roots_callback=roots) as c:
        ok = await c.call_tool("subir_comprobante", {"ruta": str(dentro), "empresa_ruc": RUC})
        fuera_root = await c.call_tool("subir_comprobante", {"ruta": str(otro), "empresa_ruc": RUC})
        modo["roots"] = "amplio"  # un root más amplio no amplía la configuración
        amplio = await c.call_tool(
            "subir_comprobante", {"ruta": str(entorno.home / "z.pdf"), "empresa_ruc": RUC}
        )
        modo["roots"] = "falla"
        sin_roots = await c.call_tool("subir_comprobante", {"ruta": str(otro), "empresa_ruc": RUC})
    assert ok.is_error is False
    assert sobre(fuera_root)["codigo"] == "PATH_NOT_ALLOWED"
    assert sobre(amplio)["codigo"] == "PATH_NOT_ALLOWED"
    assert sin_roots.is_error is False
    assert "evento=roots_fallidos" in registro(entorno)
    assert len(doble.subidas()) == 2


@pytest.mark.anyio
async def test_R12_con_la_revision_2026_los_roots_no_se_consultan(entorno, doble):
    otro = entorno.archivo("cliente-b/y.pdf", PDF)
    llamadas = []

    async def roots(_ctx):
        llamadas.append(1)
        return ListRootsResult(roots=[Root(uri=(entorno.carpeta / "cliente-a").as_uri())])

    async with cliente_stdio(entorno, doble, modo="auto", list_roots_callback=roots) as c:
        assert c.protocol_version >= "2026-07-28"
        r = await c.call_tool("subir_comprobante", {"ruta": str(otro), "empresa_ruc": RUC})
    assert r.is_error is False and llamadas == []
    assert "evento=roots_no_consultados" in registro(entorno)


@pytest.mark.anyio
@pytest.mark.parametrize("modo", ["legacy", "auto"])
async def test_R22_elicitacion_acepta_rechaza_y_no_disponible(entorno, doble, modo):
    ruta = entorno.archivo("Factura.pdf", PDF)
    args = {"ruta": str(ruta), "empresa_ruc": RUC}
    respuesta = {"r": ElicitResult(action="accept", content={"confirmar": True})}
    mensajes = []

    async def elicitar(_ctx, params):
        mensajes.append(params.message)
        return respuesta["r"]

    env = {"VINTU_MCP_CONFIRMAR": "siempre"}
    async with cliente_stdio(
        entorno, doble, modo=modo, env=env, elicitation_callback=elicitar
    ) as c:
        acepta = await c.call_tool("subir_comprobante", args)
        respuesta["r"] = ElicitResult(action="decline")
        rechaza = await c.call_tool("subir_comprobante", args)
        respuesta["r"] = ElicitResult(action="accept", content={"confirmar": False})
        desmarca = await c.call_tool("subir_comprobante", args)
        respuesta["r"] = ElicitResult(action="cancel")
        cancela = await c.call_tool("subir_comprobante", args)
        fuera = await c.call_tool(
            "subir_comprobante", {"ruta": str(entorno.home / "x.pdf"), "empresa_ruc": RUC}
        )
    assert acepta.is_error is False, acepta.content[0].text
    for r in (rechaza, desmarca, cancela):
        assert sobre(r)["codigo"] == "USER_DECLINED"
    assert sobre(fuera)["codigo"] == "PATH_NOT_ALLOWED"
    assert len(mensajes) == 4  # una ruta rechazada no llega a preguntarse
    assert "Factura.pdf" in mensajes[0] and RUC in mensajes[0] and "KB" in mensajes[0]
    assert hashlib.sha256(PDF).hexdigest()[:16] in mensajes[0]
    assert len(doble.subidas()) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("modo", ["legacy", "auto"])
async def test_R22_si_el_archivo_cambia_tras_confirmar_no_se_sube(entorno, doble, modo):
    """Hallazgo 3 de T16: el contenido cambia durante la confirmación SIN cambiar el
    tamaño. En 2025-11-25 la subida se niega; en 2026-07-28 la pregunta (que lleva la
    huella) cambia y se vuelve a preguntar, y solo se sube lo que el usuario confirmó."""
    original = PDF + b"AAAAAAAA"
    cambiado = PDF + b"BBBBBBBB"
    ruta = entorno.archivo("x.pdf", original)
    mensajes = []

    async def elicitar(_ctx, params):
        mensajes.append(params.message)
        if len(mensajes) == 1:
            ruta.write_bytes(cambiado)
        return ElicitResult(action="accept", content={"confirmar": True})

    env = {"VINTU_MCP_CONFIRMAR": "siempre"}
    async with cliente_stdio(
        entorno, doble, modo=modo, env=env, elicitation_callback=elicitar
    ) as c:
        r = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
    sha_a = hashlib.sha256(original).hexdigest()[:16]
    sha_b = hashlib.sha256(cambiado).hexdigest()[:16]
    assert sha_a in mensajes[0]
    if modo == "legacy":
        assert sobre(r)["codigo"] == "CONFIRMATION_UNAVAILABLE"
        assert doble.subidas() == [] and len(mensajes) == 1
    else:
        assert r.is_error is False, r.content[0].text
        assert len(mensajes) == 2 and sha_b in mensajes[1]
        assert [p.archivo["contenido"] for p in doble.subidas()] == [cambiado]


@pytest.mark.anyio
async def test_R22_sin_elicitacion_en_el_cliente_falla_cerrada(entorno, doble):
    ruta = entorno.archivo("x.pdf", PDF)
    env = {"VINTU_MCP_CONFIRMAR": "siempre"}
    async with cliente_stdio(entorno, doble, env=env) as c:
        r = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})

    async def falla(_ctx, _params):
        return ErrorData(code=-32603, message="no")

    async with cliente_stdio(entorno, doble, env=env, elicitation_callback=falla) as c:
        r2 = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
    async with cliente_stdio(entorno, doble, env={"VINTU_MCP_CONFIRMAR": "a veces"}) as c:
        r3 = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
    assert sobre(r)["codigo"] == "CONFIRMATION_UNAVAILABLE"
    assert sobre(r2)["codigo"] == "CONFIRMATION_UNAVAILABLE"
    assert sobre(r3)["codigo"] == "CONFIGURATION_ERROR"
    assert doble.subidas() == []


@pytest.mark.anyio
async def test_R24_registros_en_stderr_sin_datos(entorno, doble):
    ruta = entorno.archivo("Nómina Cliente Rodríguez.pdf", PDF + MARCA)
    async with cliente_stdio(entorno, doble) as c:
        r = await c.call_tool("subir_comprobante", {"ruta": str(ruta), "empresa_ruc": RUC})
        e = await c.call_tool(
            "subir_comprobante", {"ruta": str(entorno.home / "x.pdf"), "empresa_ruc": RUC}
        )
    log = registro(entorno)
    sha = r.structured_content["archivo"]["sha256"]
    assert f"sha={sha[:8]} " in log and sha not in log
    assert "evento=subida_admitida" in log and "evento=subida_rechazada" in log
    assert "motivo=fuera" in log
    for linea in log.splitlines():
        assert linea.startswith("vintu-mcp-local ") or "Warning" in linea, linea
    assert_sin_fugas(entorno, [r, e], ruta, entorno.home / "x.pdf")
