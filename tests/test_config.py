"""Configuración explícita: carpetas, clave y URL base (R11, R16, R17)."""

from __future__ import annotations

import os

import pytest

from vintu_mcp_local import config, errores

from conftest import CLAVE, ES_WINDOWS


def test_R11_sin_carpetas_no_hay_ninguna(entorno):
    cfg = config.cargar(None, {})
    assert cfg.origen_carpetas == "ninguno"
    assert cfg.carpetas_vigentes() == ([], [])


def test_R11_carpetas_de_argumentos_sustituyen_al_entorno(entorno, tmp_path):
    otra = tmp_path / "otra"
    otra.mkdir()
    cfg = config.cargar([str(entorno.carpeta)], {config.ENV_CARPETAS: str(otra)})
    validas, _ = cfg.carpetas_vigentes()
    assert validas == [os.path.realpath(entorno.carpeta)]
    assert cfg.origen_carpetas == "argumentos"


def test_R11_carpetas_del_entorno_separadas_por_pathsep(entorno, tmp_path):
    otra = tmp_path / "otra"
    otra.mkdir()
    valor = os.pathsep.join([str(entorno.carpeta), str(otra), ""])
    cfg = config.cargar(None, {config.ENV_CARPETAS: valor})
    validas, rechazadas = cfg.carpetas_vigentes()
    assert validas == [os.path.realpath(entorno.carpeta), os.path.realpath(otra)]
    assert rechazadas == []
    assert cfg.origen_carpetas == "entorno"


def test_R11_rechaza_la_raiz(entorno):
    raiz = os.path.abspath(os.sep)
    _, rechazadas = config.resolver_carpetas([raiz])
    assert [r.motivo for r in rechazadas] == [
        "es la raíz de una unidad o de un sistema de archivos"
    ]


def test_R11_rechaza_la_raiz_de_un_volumen_montado(entorno, monkeypatch):
    """`/mnt/d`, `/Volumes/Disco` o `/media/usb` no tienen padre igual a sí mismos, pero
    son la raíz de un volumen: `os.path.ismount` (hallazgo 5 de T16)."""
    real = os.path.realpath(entorno.carpeta)
    original = os.path.ismount
    monkeypatch.setattr(os.path, "ismount", lambda p: p == real or original(p))
    _, rechazadas = config.resolver_carpetas([str(entorno.carpeta)])
    assert [r.motivo for r in rechazadas] == [
        "es la raíz de una unidad o de un sistema de archivos"
    ]


@pytest.mark.skipif(ES_WINDOWS, reason="puntos de montaje de POSIX")
def test_R11_rechaza_un_punto_de_montaje_real(entorno):
    montajes = [m for m in ("/proc", "/dev", "/sys") if os.path.isdir(m) and os.path.ismount(m)]
    if not montajes:
        pytest.skip("sin punto de montaje conocido")
    _, rechazadas = config.resolver_carpetas(montajes[:1])
    assert len(rechazadas) == 1 and "raíz" in rechazadas[0].motivo


def test_R11_rechaza_la_carpeta_personal_y_lo_que_la_contiene(entorno):
    validas, rechazadas = config.resolver_carpetas(
        [str(entorno.home), "~", str(entorno.raiz), str(entorno.carpeta)]
    )
    assert validas == [os.path.realpath(entorno.carpeta)]
    assert [r.indice for r in rechazadas] == [1, 2, 3]
    assert all("carpeta personal" in r.motivo for r in rechazadas)


def test_R11_rechaza_relativas_inexistentes_y_archivos(entorno):
    archivo = entorno.archivo("x.pdf", b"%PDF-")
    _, rechazadas = config.resolver_carpetas(
        ["relativa", str(entorno.raiz / "no-existe"), str(archivo), "  "]
    )
    assert [r.motivo for r in rechazadas] == [
        "no es una ruta absoluta",
        "no existe o no se puede leer",
        "no es una carpeta",
        "está vacía",
    ]


def test_R11_una_carpeta_enlazada_se_resuelve_a_su_ruta_real(entorno):
    enlace = entorno.raiz / "enlace"
    try:
        os.symlink(entorno.carpeta, enlace, target_is_directory=True)
    except OSError:
        pytest.skip("este sistema no permite crear enlaces simbólicos")
    validas, _ = config.resolver_carpetas([str(enlace)])
    assert validas == [os.path.realpath(entorno.carpeta)]


def test_R11_un_enlace_a_la_carpeta_personal_tambien_se_rechaza(entorno):
    enlace = entorno.raiz / "casa"
    try:
        os.symlink(entorno.home, enlace, target_is_directory=True)
    except OSError:
        pytest.skip("este sistema no permite crear enlaces simbólicos")
    validas, rechazadas = config.resolver_carpetas([str(enlace)])
    assert validas == [] and len(rechazadas) == 1


@pytest.mark.skipif(not ES_WINDOWS, reason="solo Windows")
def test_R11_windows_rechaza_prefijos_de_dispositivo_y_raices_de_unidad(entorno):
    _, rechazadas = config.resolver_carpetas(
        ["\\\\?\\" + str(entorno.carpeta), "C:\\", "\\sin-unidad"]
    )
    assert len(rechazadas) == 3


@pytest.mark.parametrize(
    ("url", "pruebas", "esperado"),
    [
        ("https://api.vintu.io", False, "https://api.vintu.io"),
        ("https://api.vintu.io/", False, "https://api.vintu.io"),
        ("https://api.vintu.io:8443", False, "https://api.vintu.io:8443"),
        ("http://127.0.0.1:8012", True, "http://127.0.0.1:8012"),
        ("http://localhost:8012/", True, "http://localhost:8012"),
    ],
)
def test_R16_url_base_admitida(url, pruebas, esperado):
    assert config.validar_url(url, pruebas) == esperado


@pytest.mark.parametrize(
    ("url", "pruebas"),
    [
        ("http://api.vintu.io", False),
        ("http://api.vintu.io", True),
        ("http://127.0.0.1:8012", False),
        ("http://127.0.0.2", True),
        ("ftp://api.vintu.io", False),
        ("https://usuario:clave@api.vintu.io", False),
        ("https://api.vintu.io/v1", False),
        ("https://api.vintu.io?x=1", False),
        ("https://api.vintu.io#x", False),
        ("https://", False),
        ("api.vintu.io", False),
        ("https://api.vintu.io:puerto", False),
    ],
)
def test_R16_url_base_rechazada(url, pruebas):
    with pytest.raises(ValueError):
        config.validar_url(url, pruebas)


def test_R16_por_omision_produccion_y_url_invalida_da_configuration_error():
    assert config.cargar(None, {}).api_url == "https://api.vintu.io"
    cfg = config.cargar(None, {config.ENV_URL: "http://evil.example"})
    assert cfg.api_url is None
    with pytest.raises(errores.ErrorHerramienta) as exc:
        config.comprobar_base(cfg)
    assert exc.value.codigo == "CONFIGURATION_ERROR"


@pytest.mark.parametrize(
    ("valor", "admitida"),
    [
        (CLAVE, True),
        ("", False),
        ("vk_test_123", False),
        ("Bearer vk_live_x", False),
        ("vk_live_", False),
        ("vk_live_con espacio", False),
        ("vk_live_salto\r\nX: y", False),
    ],
)
def test_R17_clave_solo_de_entorno_con_prefijo(valor, admitida):
    env = {config.ENV_CLAVE: valor} if valor else {}
    if admitida:
        assert config.leer_clave(env) == valor
        return
    with pytest.raises(errores.ErrorHerramienta) as exc:
        config.leer_clave(env)
    assert exc.value.codigo == "CONFIGURATION_ERROR"
    if len(valor) > len("vk_live_…"):
        assert valor not in exc.value.mensaje


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("", "nunca"),
        ("siempre", "siempre"),
        ("SIEMPRE", "siempre"),
        ("nunca", "nunca"),
        ("a veces", None),
    ],
)
def test_R22_valores_de_confirmacion(valor, esperado):
    assert config.cargar(None, {config.ENV_CONFIRMAR: valor}).confirmar == esperado
