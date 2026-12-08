"""Doble de la API pública para las pruebas de integración (T14, R29).

Un servidor HTTP en un hilo, en 127.0.0.1, que atiende `POST /v1/comprobantes` y
`GET /v1/operaciones/{id}`. Cada respuesta que da se valida contra el OpenAPI fijado
(`openapi/v1.json`), igual que cada petición que recibe (key, multipart, RUC); lo que no
cuadra queda en `violaciones` y la prueba falla. Las respuestas deliberadamente fuera de
contrato (para probar `UNEXPECTED_RESPONSE`) se marcan con `valida=False`.
"""

from __future__ import annotations

import email.parser
import email.policy
import json
import re
import threading
import time
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import jsonschema
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

OPENAPI = json.loads((Path(__file__).parents[1] / "openapi" / "v1.json").read_text("utf-8"))
_REGISTRO = Registry().with_resource(
    "openapi.json", Resource.from_contents(OPENAPI, default_specification=DRAFT202012)
)
OPERACIONES = {
    "subir": ("/v1/comprobantes", "post"),
    "operacion": ("/v1/operaciones/{id}", "get"),
}
EMPRESA_ID = "00000000-0000-4000-8000-0000000000c1"
INSTANTE = "2026-11-10T14:32:05.120000+00:00"


def validar_respuesta(operacion: str, estado: int, cuerpo: Any) -> list[str]:
    ruta, metodo = OPERACIONES[operacion]
    respuestas = OPENAPI["paths"][ruta][metodo]["responses"]
    if str(estado) not in respuestas:
        return [f"{operacion}: estado {estado} no está en el OpenAPI"]
    contenido = respuestas[str(estado)].get("content", {}).get("application/json")
    if contenido is None:
        return []
    esquema = {"$ref": "openapi.json" + contenido["schema"]["$ref"]}
    validador = jsonschema.Draft202012Validator(
        esquema, registry=_REGISTRO, format_checker=jsonschema.FormatChecker()
    )
    return [f"{operacion} {estado}: {e.message}" for e in validador.iter_errors(cuerpo)]


def operacion(id_: str, estado: str = "en_proceso", **extra: Any) -> dict[str, Any]:
    cuerpo = {
        "id": id_,
        "estado": estado,
        "empresa_id": EMPRESA_ID,
        "creado_en": INSTANTE,
        "actualizado_en": INSTANTE,
        "enlaces": {"operacion": f"/v1/operaciones/{id_}"},
    }
    cuerpo.update(extra)
    return cuerpo


def error(codigo: str, mensaje: str = "Mensaje de prueba.", id_peticion: str | None = None):
    return {
        "error": {
            "codigo": codigo,
            "mensaje": mensaje,
            "id_peticion": id_peticion or str(uuid.uuid4()),
        }
    }


@dataclass
class Respuesta:
    estado: int
    cuerpo: Any = None
    cabeceras: dict[str, str] = field(default_factory=dict)
    valida: bool = True
    cortar: bool = False  # cerrar la conexión sin responder
    demora: float = 0.0
    crudo: bytes | None = None


@dataclass
class Peticion:
    metodo: str
    ruta: str
    cabeceras: dict[str, str]
    campos: dict[str, str] = field(default_factory=dict)
    archivo: dict[str, Any] | None = None


class DobleApi:
    def __init__(self) -> None:
        self.colas: dict[str, list[Respuesta]] = {"subir": [], "operacion": []}
        self.peticiones: list[Peticion] = []
        self.violaciones: list[str] = []
        self.estados: dict[str, str] = {}  # id de operación → estado
        self.keys: dict[str, str] = {}  # Idempotency-Key → id de operación
        self.en_curso = 0
        self.max_en_curso = 0
        self.demora_subida = 0.0
        self._cerrojo = threading.Lock()
        self._servidor: ThreadingHTTPServer | None = None

    # -- control desde la prueba -------------------------------------------------------
    def encolar(self, operacion: str, respuesta: Respuesta) -> None:
        self.colas[operacion].append(respuesta)

    @property
    def url(self) -> str:
        assert self._servidor is not None
        return f"http://127.0.0.1:{self._servidor.server_address[1]}"

    def subidas(self) -> list[Peticion]:
        return [p for p in self.peticiones if p.ruta == "/v1/comprobantes"]

    def arrancar(self) -> DobleApi:
        doble = self

        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *args):  # silencio
                pass

            def do_GET(self):
                doble._atender(self, "GET")

            def do_POST(self):
                doble._atender(self, "POST")

        self._servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self._servidor.daemon_threads = True
        threading.Thread(target=self._servidor.serve_forever, daemon=True).start()
        return self

    def parar(self) -> None:
        if self._servidor is not None:
            self._servidor.shutdown()
            self._servidor.server_close()

    # -- atención ------------------------------------------------------------------------
    def _atender(self, h: BaseHTTPRequestHandler, metodo: str) -> None:
        cabeceras = {k.lower(): v for k, v in h.headers.items()}
        largo = int(cabeceras.get("content-length") or 0)
        cuerpo = h.rfile.read(largo) if largo else b""
        peticion = Peticion(metodo, h.path, cabeceras)
        with self._cerrojo:
            self.peticiones.append(peticion)
        if metodo == "POST" and h.path == "/v1/comprobantes":
            self._validar_subida(peticion, cuerpo)
            with self._cerrojo:
                self.en_curso += 1
                self.max_en_curso = max(self.max_en_curso, self.en_curso)
            try:
                if self.demora_subida:
                    time.sleep(self.demora_subida)
                respuesta = self._siguiente("subir") or self._subida_por_defecto(peticion)
                self._responder(h, "subir", respuesta)
            finally:
                with self._cerrojo:
                    self.en_curso -= 1
            return
        if metodo == "GET" and h.path == "/health":
            if "authorization" in cabeceras:
                self.violaciones.append("GET /health no lleva clave")
            datos = json.dumps({"estado": "ok", "version": "0.1.0"}).encode()
            h.send_response(200)
            h.send_header("Content-Type", "application/json")
            h.send_header("Content-Length", str(len(datos)))
            h.end_headers()
            h.wfile.write(datos)
            return
        encontrada = re.fullmatch(r"/v1/operaciones/([0-9a-f-]{36})", h.path)
        if metodo == "GET" and encontrada:
            id_ = encontrada.group(1)
            respuesta = self._siguiente("operacion") or Respuesta(
                200, operacion(id_, self.estados.get(id_, "en_proceso"))
            )
            self._responder(h, "operacion", respuesta)
            return
        self.violaciones.append(f"ruta no prevista: {metodo} {h.path}")
        h.send_response(404)
        h.end_headers()

    def _siguiente(self, operacion_: str) -> Respuesta | None:
        with self._cerrojo:
            cola = self.colas[operacion_]
            return cola.pop(0) if cola else None

    def _subida_por_defecto(self, peticion: Peticion) -> Respuesta:
        key = peticion.cabeceras.get("idempotency-key", "")
        with self._cerrojo:
            id_ = self.keys.setdefault(key, str(uuid.uuid4()))
        return Respuesta(202, operacion(id_, self.estados.get(id_, "en_proceso")))

    def _responder(self, h: BaseHTTPRequestHandler, operacion_: str, r: Respuesta) -> None:
        if r.demora:
            time.sleep(r.demora)
        if r.cortar:
            h.close_connection = True
            return
        if r.valida and r.crudo is None:
            self.violaciones.extend(validar_respuesta(operacion_, r.estado, r.cuerpo))
        datos = r.crudo if r.crudo is not None else json.dumps(r.cuerpo).encode()
        h.send_response(r.estado)
        cabeceras = {"Content-Type": "application/json", "X-Request-ID": str(uuid.uuid4())}
        if isinstance(r.cuerpo, dict) and "error" in r.cuerpo and r.valida:
            cabeceras["X-Request-ID"] = r.cuerpo["error"]["id_peticion"]
        cabeceras.update(r.cabeceras)
        for k, v in cabeceras.items():
            h.send_header(k, v)
        h.send_header("Content-Length", str(len(datos)))
        h.end_headers()
        h.wfile.write(datos)

    def _validar_subida(self, peticion: Peticion, cuerpo: bytes) -> None:
        key = peticion.cabeceras.get("idempotency-key", "")
        if not re.fullmatch(r"[\x21-\x7e]{8,255}", key):
            self.violaciones.append("Idempotency-Key fuera del OpenAPI")
        if not peticion.cabeceras.get("authorization", "").startswith("Bearer vk_live_"):
            self.violaciones.append("Authorization ausente o mal formada")
        tipo = peticion.cabeceras.get("content-type", "")
        if not tipo.startswith("multipart/form-data"):
            self.violaciones.append("la subida no es multipart/form-data")
            return
        mensaje = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
            b"Content-Type: " + tipo.encode() + b"\r\n\r\n" + cuerpo
        )
        for parte in mensaje.iter_parts():
            nombre = parte.get_param("name", header="content-disposition")
            datos = parte.get_payload(decode=True) or b""
            if nombre == "archivo":
                peticion.archivo = {
                    "nombre": parte.get_filename(),
                    "tipo": parte.get_content_type(),
                    "contenido": datos,
                }
            elif nombre:
                peticion.campos[nombre] = datos.decode()
            else:
                self.violaciones.append("parte multipart sin nombre")
        if set(peticion.campos) != {"empresa_ruc"} or peticion.archivo is None:
            self.violaciones.append("multipart sin exactamente archivo y empresa_ruc")
        if not re.fullmatch(r"[0-9]{11}", peticion.campos.get("empresa_ruc", "")):
            self.violaciones.append("empresa_ruc fuera del OpenAPI")
