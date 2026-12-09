"""Nombre saneado igual que la pasarela (R5, R6).

La huella de la subida en el servidor incluye el nombre saneado (`upload.py`, `build`).
Para que la `Idempotency-Key` derivada nunca choque con otra solicitud, este programa sanea
con el MISMO algoritmo y envía ya el nombre saneado.

Copia literal de `sanitize_name` y `_EXTENSION` de
`vintu-io/vintu-api` `src/vintu_api/upload.py`, commit
4649be4947bd6c7d32db3e12cd97c05d94e2ff2a (2026-12-08). Si el servidor lo cambia, se cambia
aquí citando el commit nuevo; `tests/test_nombre.py` compara contra la función real cuando
`VINTU_API_SRC` apunta a un checkout de vintu-api.
"""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

EXTENSION = {
    "application/pdf": ".pdf",
    "application/xml": ".xml",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}


def sanitize_name(value: str | None, mime: str) -> str:
    """Copia de la pasarela: último componente, NFC, sin controles ni caracteres raros,
    acotado, con la extensión del tipo detectado."""
    base = unicodedata.normalize("NFC", (value or "").replace("\\", "/").rsplit("/", 1)[-1])
    base = "".join(ch for ch in base if unicodedata.category(ch)[0] != "C")
    base = re.sub(r"[^\w.\- ()]", "_", base).strip(" .")
    stem = (base.rsplit(".", 1)[0].strip(" .") if "." in base else base)[:110] or "comprobante"
    # Acotado también ya escapado: viaja en una cabecera y no puede cortarse a mitad de un %XX.
    while len(quote(stem + EXTENSION[mime], safe=" ()._-")) > 255:
        stem = stem[:-1]
    return stem + EXTENSION[mime]


def nombre_a_enviar(original: str, mime: str) -> str:
    """El nombre que se envía: el saneado, llevado a un punto fijo.

    `sanitize_name` no siempre es idempotente (un recorte a 110 caracteres puede dejar un
    espacio o un punto al final, que la siguiente pasada quita). Se repite hasta que no
    cambie, así el servidor, al sanear lo que recibe, obtiene exactamente este nombre.
    Converge porque cada pasada que cambia algo acorta o fija el resultado.
    """
    actual = sanitize_name(original, mime)
    for _ in range(8):
        siguiente = sanitize_name(actual, mime)
        if siguiente == actual:
            return actual
        actual = siguiente
    raise AssertionError("el nombre saneado no converge")  # pragma: no cover
