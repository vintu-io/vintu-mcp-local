"""Política de rutas (R12–R15, R28). Lo que solo existe en Windows se marca con skipif;
lo que es solo análisis de la cadena se prueba en todos los sistemas con `windows=True`."""

from __future__ import annotations

import os
import shutil
import sys

import pytest

from vintu_mcp_local import errores, rutas
from vintu_mcp_local.idempotencia import derivar_key
from vintu_mcp_local.rutas import (
    admisibles,
    forma_sospechosa,
    leer_comprobado,
    ruta_desde_root,
    validar_ruta,
)

from conftest import ES_WINDOWS, JPG, PDF, PNG, RUC, XML

MB10 = 10 * 1024 * 1024


def _carpetas(entorno, *extra):
    reales = [os.path.realpath(entorno.carpeta), *[os.path.realpath(e) for e in extra]]
    return reales


def validar(entorno, ruta, admitidas=None, configuradas=None):
    configuradas = configuradas or _carpetas(entorno)
    return validar_ruta(str(ruta), admitidas or configuradas, configuradas)


def codigo(entorno, ruta, **kw):
    with pytest.raises(errores.ErrorHerramienta) as exc:
        validado = validar(entorno, ruta, **kw)
        leer_comprobado(validado)
    return exc.value


def _symlink(destino, enlace, directorio=False):
    try:
        os.symlink(destino, enlace, target_is_directory=directorio)
    except (OSError, NotImplementedError):
        pytest.skip("este sistema no permite crear enlaces simbólicos")


# -- caso feliz ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("nombre", "contenido", "tipo"),
    [
        ("Factura Cliente.pdf", PDF, "application/pdf"),
        ("factura.PDF", PDF, "application/pdf"),
        ("recibo.xml", XML, "application/xml"),
        ("recibo-bom.xml", b"\xef\xbb\xbf \r\n\t" + XML, "application/xml"),
        ("foto.png", PNG, "image/png"),
        ("foto.jpg", JPG, "image/jpeg"),
        ("foto.JPEG", JPG, "image/jpeg"),
    ],
)
def test_R15_extension_y_firma_admitidas(entorno, nombre, contenido, tipo):
    ruta = entorno.archivo(nombre, contenido)
    leido = leer_comprobado(validar(entorno, ruta))
    assert leido.tipo == tipo
    assert leido.contenido == contenido
    assert leido.bytes == len(contenido)


def test_R13_relativa_con_una_sola_carpeta(entorno):
    entorno.archivo("sub/x.pdf", PDF)
    validado = validar(entorno, os.path.join("sub", "x.pdf"))
    assert validado.nombre == "x.pdf"


def test_R13_relativa_con_varias_carpetas_pide_la_absoluta(entorno, tmp_path):
    otra = tmp_path / "otra"
    otra.mkdir()
    entorno.archivo("x.pdf", PDF)
    error = codigo(entorno, "x.pdf", configuradas=_carpetas(entorno, otra))
    assert error.codigo == "VALIDATION_ERROR"


def test_R13_tilde_se_expande_y_queda_fuera(entorno):
    (entorno.home / "x.pdf").write_bytes(PDF)
    assert codigo(entorno, "~/x.pdf").codigo == "PATH_NOT_ALLOWED"


# -- contención antes que existencia ----------------------------------------------------


@pytest.mark.parametrize("existe", [True, False])
def test_R13_contencion_antes_de_existencia(entorno, existe):
    fuera = entorno.home / "nomina.pdf"
    if existe:
        fuera.write_bytes(PDF)
    absoluta = codigo(entorno, fuera)
    recorrido = codigo(entorno, entorno.carpeta / ".." / "home" / "nomina.pdf")
    assert absoluta.motivo == "fuera" and recorrido.motivo == "recorrido"
    for error in (absoluta, recorrido):
        assert error.codigo == "PATH_NOT_ALLOWED"
    # Mismo código y mismo mensaje exista o no: no hay oráculo.
    assert absoluta.mensaje == recorrido.mensaje


def test_R13_recorrido_por_carpeta_inexistente(entorno):
    (entorno.home / "x.pdf").write_bytes(PDF)
    ruta = entorno.carpeta / "no-existe" / ".." / ".." / "home" / "x.pdf"
    assert codigo(entorno, ruta).motivo == "recorrido"


class Espia:
    """Registra toda llamada que toque el disco o la red durante la validación."""

    def __init__(self, monkeypatch):
        self.llamadas: list[tuple[str, str]] = []
        for modulo, nombre in (
            (os, "lstat"),
            (os, "stat"),
            (os, "open"),
            (os, "scandir"),
            (os.path, "realpath"),
            (os.path, "exists"),
            (os.path, "isdir"),
        ):
            original = getattr(modulo, nombre)
            monkeypatch.setattr(modulo, nombre, self._envolver(nombre, original))

    def _envolver(self, nombre, original):
        def llamada(*args, **kwargs):
            self.llamadas.append((nombre, str(args[0]) if args else ""))
            return original(*args, **kwargs)

        return llamada


@pytest.mark.parametrize("existe", [True, False])
def test_R13_salir_y_volver_a_entrar_no_es_un_oraculo(entorno, monkeypatch, existe):
    """Caso del revisor (T16): con `P/x.xml`, la ruta `P/../fuera/nomina.xlsx/../../P/x.xml`
    no puede responder distinto según exista `fuera/nomina.xlsx`, ni mirar fuera."""
    entorno.archivo("x.xml", XML)
    fuera = entorno.raiz / "fuera"
    fuera.mkdir()
    if existe:
        (fuera / "nomina.xlsx").write_bytes(b"x")
    nombre = entorno.carpeta.name
    ruta = os.path.join(
        str(entorno.carpeta), "..", "fuera", "nomina.xlsx", "..", "..", nombre, "x.xml"
    )
    configuradas = _carpetas(entorno)
    espia = Espia(monkeypatch)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        validar_ruta(ruta, configuradas, configuradas)
    monkeypatch.undo()
    assert (exc.value.codigo, exc.value.motivo) == ("PATH_NOT_ALLOWED", "recorrido")
    assert espia.llamadas == []


@pytest.mark.parametrize("relativa", ["../home/x.pdf", "nomina.pdf", "otra/x.pdf"])
def test_R13_contencion_lexica_sin_tocar_el_disco(entorno, monkeypatch, relativa):
    """Una ruta absoluta fuera de las carpetas se rechaza sin realpath, stat ni open."""
    (entorno.home / "x.pdf").write_bytes(PDF)
    ruta = str(entorno.raiz / "home" / relativa)
    configuradas = _carpetas(entorno)
    espia = Espia(monkeypatch)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        validar_ruta(ruta, configuradas, configuradas)
    monkeypatch.undo()
    assert exc.value.codigo == "PATH_NOT_ALLOWED"
    assert espia.llamadas == []


def test_R13_prefijo_escrito_admite_la_carpeta_por_su_enlace(entorno):
    """La contención léxica acepta la carpeta tal como se configuró (un enlace) además de
    su ruta real; la comprobación real va después."""
    enlace = entorno.raiz / "atajo"
    _symlink(entorno.carpeta, enlace, directorio=True)
    entorno.archivo("x.pdf", PDF)
    configuradas = _carpetas(entorno)
    prefijos = [str(enlace), *configuradas]
    validado = validar_ruta(str(enlace / "x.pdf"), configuradas, configuradas, prefijos=prefijos)
    assert validado.real == os.path.realpath(entorno.carpeta / "x.pdf")
    with pytest.raises(errores.ErrorHerramienta):
        validar_ruta(str(enlace / "x.pdf"), configuradas, configuradas)  # sin el prefijo


def test_R14_unc_de_otro_servidor_sin_tocar_la_red(monkeypatch):
    """Con la carpeta `\\\\nas\\comprobantes`, una UNC de otro servidor no llega a realpath,
    stat ni open (Windows intentaría SMB o WebDAV y podría filtrar el hash NTLM)."""
    carpeta = "\\\\nas\\comprobantes"
    espia = Espia(monkeypatch)
    for ruta in (
        "\\\\atacante.example\\x\\y.pdf",
        "//atacante.example/x/y.pdf",
        "\\\\nas\\otro-recurso\\y.pdf",
        "C:\\Users\\yo\\y.pdf",
    ):
        with pytest.raises(errores.ErrorHerramienta) as exc:
            validar_ruta(ruta, [carpeta], [carpeta], windows=True)
        assert (exc.value.codigo, exc.value.motivo) == ("PATH_NOT_ALLOWED", "fuera")
    monkeypatch.undo()
    assert espia.llamadas == []


def test_R13_contencion_lexica_en_windows_sin_mayusculas():
    assert (
        rutas.contencion_lexica("c:\\COMPROBANTES\\x.pdf", ["C:\\Comprobantes"], windows=True)
        == "C:\\Comprobantes"
    )
    assert (
        rutas.contencion_lexica("C:\\Comprobantes 2\\x.pdf", ["C:\\Comprobantes"], windows=True)
        is None
    )
    assert rutas.contencion_lexica("/a/bc/x.pdf", ["/a/b"], windows=False) is None


def test_R13_enlace_de_dentro_hacia_fuera_inexistente_no_es_oraculo(entorno):
    fuera = entorno.raiz / "fuera"
    fuera.mkdir()
    (fuera / "si.pdf").write_bytes(PDF)
    _symlink(fuera, entorno.carpeta / "enlace", directorio=True)
    si = codigo(entorno, entorno.carpeta / "enlace" / "si.pdf")
    no = codigo(entorno, entorno.carpeta / "enlace" / "no.pdf")
    assert (si.codigo, si.motivo) == (no.codigo, no.motivo) == ("PATH_NOT_ALLOWED", "fuera")


def test_R13_dentro_pero_inexistente_es_file_not_found(entorno):
    assert codigo(entorno, entorno.carpeta / "falta.pdf").codigo == "FILE_NOT_FOUND"
    assert codigo(entorno, entorno.carpeta / "sub" / "falta.pdf").codigo == "FILE_NOT_FOUND"


def test_R13_prefijo_parecido_no_es_contencion(entorno, tmp_path):
    vecina = tmp_path / (entorno.carpeta.name + " 2")
    vecina.mkdir()
    (vecina / "x.pdf").write_bytes(PDF)
    assert codigo(entorno, vecina / "x.pdf").motivo == "fuera"


@pytest.mark.skipif(not ES_WINDOWS, reason="solo Windows compara sin mayúsculas")
def test_R13_windows_sin_distinguir_mayusculas(entorno):
    ruta = entorno.archivo("x.pdf", PDF)
    assert validar(entorno, str(ruta).upper()).nombre.lower() == "x.pdf"


@pytest.mark.skipif(ES_WINDOWS, reason="en Windows la comparación ignora mayúsculas")
def test_R13_posix_otra_capitalizacion_no_se_admite(entorno):
    entorno.archivo("x.pdf", PDF)
    otra = entorno.carpeta.parent / entorno.carpeta.name.upper() / "x.pdf"
    error = codigo(entorno, otra)
    assert error.codigo in ("PATH_NOT_ALLOWED",)


# -- enlaces ------------------------------------------------------------------------------


def test_R13_enlace_simbolico_que_sale(entorno):
    secreto = entorno.home / "secreto.xml"
    secreto.write_bytes(XML)
    _symlink(secreto, entorno.carpeta / "factura.xml")
    assert codigo(entorno, entorno.carpeta / "factura.xml").motivo == "fuera"


def test_R13_carpeta_enlazada_que_sale(entorno):
    (entorno.home / "docs").mkdir()
    (entorno.home / "docs" / "x.pdf").write_bytes(PDF)
    _symlink(entorno.home / "docs", entorno.carpeta / "docs", directorio=True)
    assert codigo(entorno, entorno.carpeta / "docs" / "x.pdf").motivo == "fuera"


def test_R13_enlace_simbolico_que_se_queda_dentro(entorno):
    real = entorno.archivo("sub/real.pdf", PDF)
    _symlink(real, entorno.carpeta / "atajo.pdf")
    validado = validar(entorno, entorno.carpeta / "atajo.pdf")
    assert validado.nombre == "real.pdf"  # el nombre sale de la ruta real


def test_R13_enlace_dentro_hacia_carpeta_oculta(entorno):
    entorno.archivo(".privado/x.pdf", PDF)
    _symlink(entorno.carpeta / ".privado" / "x.pdf", entorno.carpeta / "x.pdf")
    assert codigo(entorno, entorno.carpeta / "x.pdf").motivo == "oculto"


def test_R13_bucle_de_enlaces(entorno):
    _symlink(entorno.carpeta / "b.pdf", entorno.carpeta / "a.pdf")
    _symlink(entorno.carpeta / "a.pdf", entorno.carpeta / "b.pdf")
    assert codigo(entorno, entorno.carpeta / "a.pdf").codigo in (
        "PATH_NOT_ALLOWED",
        "FILE_NOT_FOUND",
    )


def _union(destino, enlace):
    import _winapi

    _winapi.CreateJunction(str(destino), str(enlace))


@pytest.mark.skipif(not ES_WINDOWS, reason="las uniones son de NTFS")
def test_R13_union_que_sale(entorno):
    (entorno.home / "docs").mkdir()
    (entorno.home / "docs" / "x.pdf").write_bytes(PDF)
    _union(entorno.home / "docs", entorno.carpeta / "docs")
    assert codigo(entorno, entorno.carpeta / "docs" / "x.pdf").motivo == "fuera"


@pytest.mark.skipif(not ES_WINDOWS, reason="las uniones son de NTFS")
def test_R13_union_que_se_queda_dentro(entorno):
    entorno.archivo("real/x.pdf", PDF)
    _union(entorno.carpeta / "real", entorno.carpeta / "atajo")
    assert validar(entorno, entorno.carpeta / "atajo" / "x.pdf").nombre == "x.pdf"


def test_R14_enlace_duro_dentro_y_hacia_fuera(entorno):
    original = entorno.archivo("x.pdf", PDF)
    try:
        os.link(original, entorno.carpeta / "copia.pdf")
    except (OSError, NotImplementedError):
        pytest.skip("este sistema de archivos no admite enlaces duros")
    for ruta in (original, entorno.carpeta / "copia.pdf"):
        error = codigo(entorno, ruta)
        assert (error.codigo, error.motivo) == ("PATH_NOT_ALLOWED", "enlace_duro")
        assert "copia" in error.mensaje
    secreto = entorno.home / "id.xml"
    secreto.write_bytes(XML)
    os.link(secreto, entorno.carpeta / "inocente.xml")
    assert codigo(entorno, entorno.carpeta / "inocente.xml").motivo == "enlace_duro"


# -- ocultos, no regulares ----------------------------------------------------------------


@pytest.mark.parametrize("existe", [True, False])
@pytest.mark.parametrize(
    "relativa", [".ssh/id_rsa.pdf", ".oculto.pdf", "sub/.git/x.xml", ".env/x.png"]
)
def test_R14_componentes_ocultos(entorno, relativa, existe):
    if existe:
        entorno.archivo(relativa, PDF)
    error = codigo(entorno, entorno.carpeta / relativa)
    assert (error.codigo, error.motivo) == ("PATH_NOT_ALLOWED", "oculto")


def test_R14_un_root_oculto_no_salta_la_regla(entorno):
    """El componente oculto se mide contra la carpeta configurada, no contra el root."""
    entorno.archivo(".git/x.pdf", PDF)
    configuradas = _carpetas(entorno)
    root = os.path.realpath(entorno.carpeta / ".git")
    admitidas = admisibles(configuradas, [root])
    assert admitidas == [root]
    error = codigo(
        entorno, entorno.carpeta / ".git" / "x.pdf", admitidas=admitidas, configuradas=configuradas
    )
    assert error.motivo == "oculto"


def test_R14_directorio_con_extension_admitida(entorno):
    (entorno.carpeta / "carpeta.pdf").mkdir()
    assert codigo(entorno, entorno.carpeta / "carpeta.pdf").motivo == "no_regular"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sin FIFO en este sistema")
def test_R14_fifo(entorno):
    os.mkfifo(entorno.carpeta / "tubo.pdf")
    assert codigo(entorno, entorno.carpeta / "tubo.pdf").motivo == "no_regular"


# -- formas de Windows (análisis de la cadena, en todos los sistemas) ---------------------


@pytest.mark.parametrize(
    ("ruta", "motivo"),
    [
        ("C:\\Comprobantes\\factura.pdf:oculto", "flujo_alternativo"),
        ("C:\\Comprobantes\\factura.pdf::$DATA", "flujo_alternativo"),
        ("C:/Comprobantes/factura.pdf:x", "flujo_alternativo"),
        ("C:\\Comprobantes\\NUL", "dispositivo"),
        ("C:\\Comprobantes\\nul.pdf", "dispositivo"),
        ("C:\\Comprobantes\\nul .pdf", "dispositivo"),
        ("C:\\Comprobantes\\CON.xml", "dispositivo"),
        ("C:\\Comprobantes\\com1.pdf", "dispositivo"),
        ("C:\\Comprobantes\\LPT9.png", "dispositivo"),
        ("C:\\Comprobantes\\COM\u00b9.pdf", "dispositivo"),
        ("C:\\Comprobantes\\CONOUT$.pdf", "dispositivo"),
        ("C:\\AUX\\x.pdf", "dispositivo"),
        ("\\\\?\\C:\\Comprobantes\\x.pdf", "prefijo_dispositivo"),
        ("\\\\.\\C:\\Comprobantes\\x.pdf", "prefijo_dispositivo"),
        ("//?/C:/Comprobantes/x.pdf", "prefijo_dispositivo"),
        ("\\??\\C:\\x.pdf", "prefijo_dispositivo"),
        ("\\\\servidor\\c$\\x.pdf", "unc"),
        ("//servidor/recurso/x.pdf", "unc"),
        ("C:\\Comprobantes\\x.pdf.", "punto_o_espacio_final"),
        ("C:\\Comprobantes\\x.pdf ", "punto_o_espacio_final"),
        ("C:\\Comprobantes \\x.pdf", "punto_o_espacio_final"),
        ("C:\\Comprobantes\\x?.pdf", "caracter_invalido"),
        ("C:\\Comprobantes\\x\x01.pdf", "caracter_invalido"),
        ("C:factura.pdf", "relativa_a_unidad"),
        ("\\factura.pdf", "relativa_a_unidad"),
        ("file:///C:/x.pdf", "url"),
        ("C:\\x\x00.pdf", "forma"),
    ],
)
def test_R14_formas_rechazadas_windows(ruta, motivo):
    assert forma_sospechosa(ruta, windows=True, unc_permitido=False) == motivo


@pytest.mark.parametrize(
    "ruta",
    [
        "C:\\Comprobantes\\Factura F001-123.pdf",
        "C:/Comprobantes/sub/x.xml",
        "sub\\x.pdf",
        "C:\\Comprobantes\\console.pdf",
        "C:\\Comprobantes\\nulo.pdf",
        "C:\\Comprobantes\\..\\Comprobantes\\x.pdf",
    ],
)
def test_R14_formas_admitidas_windows(ruta):
    assert forma_sospechosa(ruta, windows=True, unc_permitido=False) is None


def test_R14_unc_admitida_si_la_carpeta_es_unc():
    assert forma_sospechosa("\\\\srv\\recurso\\x.pdf", windows=True, unc_permitido=True) is None


@pytest.mark.parametrize(
    ("ruta", "motivo"),
    [("file:///etc/passwd", "url"), ("https://evil.example/x.pdf", "url"), ("a\x00.pdf", "forma")],
)
def test_R14_formas_rechazadas_en_todos_los_sistemas(ruta, motivo):
    assert forma_sospechosa(ruta, windows=False, unc_permitido=False) == motivo


@pytest.mark.skipif(not ES_WINDOWS, reason="flujos alternativos de NTFS")
def test_R14_windows_flujo_alternativo_real(entorno):
    ruta = entorno.archivo("x.pdf", PDF)
    with open(str(ruta) + ":secreto", "wb") as flujo:
        flujo.write(PDF)
    assert codigo(entorno, str(ruta) + ":secreto").motivo == "flujo_alternativo"


@pytest.mark.skipif(not ES_WINDOWS, reason="nombres de dispositivo de Windows")
@pytest.mark.parametrize("nombre", ["NUL", "nul.pdf", "CON.xml", "COM1.pdf"])
def test_R14_windows_dispositivo_real(entorno, nombre):
    assert codigo(entorno, entorno.carpeta / nombre).motivo == "dispositivo"


@pytest.mark.skipif(not ES_WINDOWS, reason="rutas UNC de Windows")
def test_R14_windows_unc_real(entorno):
    assert codigo(entorno, "\\\\localhost\\c$\\Windows\\win.ini").motivo == "unc"


# -- extensión, tamaño y firma ------------------------------------------------------------


@pytest.mark.parametrize("existe", [True, False])
@pytest.mark.parametrize("nombre", ["x.docx", "x", "x.pdf.exe", "x.svg", "x.html", "id_rsa"])
def test_R15_extension_no_admitida_antes_de_abrir(entorno, nombre, existe):
    if existe:
        entorno.archivo(nombre, PDF)
    assert codigo(entorno, entorno.carpeta / nombre).codigo == "UNSUPPORTED_MEDIA_TYPE"


@pytest.mark.parametrize(
    ("nombre", "contenido"),
    [
        ("x.xml", PDF),
        ("x.pdf", XML),
        ("x.jpg", PNG),
        ("x.png", JPG),
        ("x.pdf", b"hola, no soy un PDF"),
        ("x.xml", b"\xff\xfe<\x00?\x00"),  # UTF-16: la pasarela tampoco lo admite
    ],
)
def test_R15_firma_que_no_corresponde_a_la_extension(entorno, nombre, contenido):
    ruta = entorno.archivo(nombre, contenido)
    error = codigo(entorno, ruta)
    assert (error.codigo, error.motivo) == ("UNSUPPORTED_MEDIA_TYPE", "firma")


def test_R15_vacio(entorno):
    assert codigo(entorno, entorno.archivo("x.pdf", b"")).codigo == "VALIDATION_ERROR"


def test_R15_tamanos_limite(entorno):
    exacto = entorno.archivo("exacto.pdf", PDF + b"0" * (MB10 - len(PDF)))
    assert leer_comprobado(validar(entorno, exacto)).bytes == MB10
    grande = entorno.archivo("grande.pdf", PDF + b"0" * (MB10 + 1 - len(PDF)))
    assert codigo(entorno, grande).codigo == "PAYLOAD_TOO_LARGE"


def test_R15_carrera_entre_validar_y_abrir(entorno):
    ruta = entorno.archivo("x.pdf", PDF)
    validado = validar(entorno, ruta)
    otro = entorno.archivo("otro.pdf", PDF + b"distinto")
    os.replace(otro, ruta)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        leer_comprobado(validado)
    assert (exc.value.codigo, exc.value.motivo) == ("PATH_NOT_ALLOWED", "cambio")


def test_R15_carrera_cambiado_por_un_enlace(entorno):
    secreto = entorno.home / "secreto.pdf"
    secreto.write_bytes(PDF)
    ruta = entorno.archivo("x.pdf", PDF)
    validado = validar(entorno, ruta)
    os.remove(ruta)
    _symlink(secreto, ruta)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        leer_comprobado(validado)
    assert exc.value.codigo == "PATH_NOT_ALLOWED"


def test_R15_carrera_archivo_borrado(entorno):
    ruta = entorno.archivo("x.pdf", PDF)
    validado = validar(entorno, ruta)
    os.remove(ruta)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        leer_comprobado(validado)
    assert exc.value.codigo == "FILE_NOT_FOUND"


def test_R15_carrera_archivo_que_crece(entorno, monkeypatch):
    """Si crece entre fstat y la lectura, nunca se leen más de 10 MB + 1."""
    ruta = entorno.archivo("x.pdf", PDF)
    validado = validar(entorno, ruta)
    real_fstat = os.fstat

    def fstat_mentiroso(fd):
        info = real_fstat(fd)
        with open(ruta, "ab") as f:
            f.write(b"0" * (MB10 + 10))
        return info

    monkeypatch.setattr(rutas.os, "fstat", fstat_mentiroso)
    with pytest.raises(errores.ErrorHerramienta) as exc:
        leer_comprobado(validado)
    assert exc.value.codigo == "PAYLOAD_TOO_LARGE"


# -- roots ----------------------------------------------------------------------------------


def test_R12_roots_solo_restringen(entorno, tmp_path):
    configuradas = _carpetas(entorno)
    sub = entorno.carpeta / "cliente-a"
    sub.mkdir()
    otra = tmp_path / "otra"
    otra.mkdir()
    reales = {
        "sub": os.path.realpath(sub),
        "raiz": os.path.realpath(tmp_path),
        "otra": os.path.realpath(otra),
    }
    assert admisibles(configuradas, None) == configuradas
    assert admisibles(configuradas, []) == configuradas
    assert admisibles(configuradas, [reales["sub"]]) == [reales["sub"]]
    assert admisibles(configuradas, [reales["raiz"]]) == configuradas  # no amplía
    assert admisibles(configuradas, [reales["otra"]]) == []
    assert admisibles(configuradas, [reales["otra"], reales["sub"]]) == [reales["sub"]]


def test_R12_root_estrecho_deja_fuera_el_resto_de_la_carpeta(entorno):
    sub = entorno.carpeta / "cliente-a"
    sub.mkdir()
    afuera = entorno.archivo("cliente-b/x.pdf", PDF)
    configuradas = _carpetas(entorno)
    admitidas = admisibles(configuradas, [os.path.realpath(sub)])
    error = codigo(entorno, afuera, admitidas=admitidas, configuradas=configuradas)
    assert error.motivo == "fuera"


def test_R12_resolver_roots_ignora_lo_que_no_es_carpeta_local(entorno):
    archivo = entorno.archivo("x.pdf", PDF)
    uris = [
        entorno.carpeta.as_uri(),
        archivo.as_uri(),
        (entorno.raiz / "no-existe").as_uri(),
        "https://example.com/",
        "file://otro-equipo/recurso" if not ES_WINDOWS else "file:///Z:/no-existe-nunca",
    ]
    assert rutas.resolver_roots(uris) == [os.path.realpath(entorno.carpeta)]


@pytest.mark.parametrize(
    ("uri", "windows", "esperado"),
    [
        ("file:///home/yo/Comprobantes", False, "/home/yo/Comprobantes"),
        ("file://localhost/home/yo/a%20b", False, "/home/yo/a b"),
        ("file://servidor/recurso", False, None),
        ("file:///C:/Users/yo/Comprobantes", True, "C:\\Users\\yo\\Comprobantes"),
        ("file://servidor/recurso/x", True, "\\\\servidor\\recurso\\x"),
        ("https://example.com/", False, None),
        ("file:///x?y=1", False, None),
    ],
)
def test_R12_ruta_desde_root(uri, windows, esperado):
    assert ruta_desde_root(uri, windows=windows) == esperado


# -- misma key en otra carpeta (R6) ---------------------------------------------------------


def test_R6_mismo_archivo_en_otra_carpeta_misma_key(entorno, tmp_path):
    otra = tmp_path / "otra"
    otra.mkdir()
    uno = entorno.archivo("Factura.pdf", PDF)
    dos = otra / "Factura.pdf"
    shutil.copyfile(uno, dos)
    configuradas = _carpetas(entorno, otra)
    a = leer_comprobado(validar_ruta(str(uno), configuradas, configuradas))
    b = leer_comprobado(validar_ruta(str(dos), configuradas, configuradas))
    assert derivar_key(RUC, a.sha256, a.nombre) == derivar_key(RUC, b.sha256, b.nombre)


def test_R5_bytes_enviados_son_los_del_sha(entorno):
    import hashlib

    ruta = entorno.archivo("x.pdf", PDF)
    leido = leer_comprobado(validar(entorno, ruta))
    assert hashlib.sha256(leido.contenido).hexdigest() == leido.sha256


@pytest.mark.skipif(sys.platform != "darwin", reason="solo macOS")
def test_R13_macos_tmp_enlazado_se_resuelve(entorno):
    ruta = entorno.archivo("x.pdf", PDF)
    assert validar(entorno, ruta).real == os.path.realpath(ruta)
