# vintu-mcp-local

Servidor MCP **local** para subir comprobantes a [Vintu](https://vintu.io)
desde tu equipo. Tu asistente (Claude Code, y más adelante Cursor o VS Code)
le pasa la **ruta** de un PDF, XML, JPG o PNG; el programa lo lee del disco,
solo dentro de las carpetas que tú permitiste, y lo sube a tu cuenta con la API
pública (`POST /v1/comprobantes`). **El archivo nunca pasa por la conversación.**

> **Estado:** preparando la publicación de la 0.1.0 (fase L2). Aún **no está
> publicado en PyPI** y no hay guía en docs.vintu.io. Úsalo siempre con la versión
> fijada (`uvx vintu-mcp-local@0.1.0`).

## Qué hace y qué no

Ofrece exactamente dos herramientas:

| Herramienta | Qué hace |
| --- | --- |
| `subir_comprobante(ruta, empresa_ruc, nuevo_intento?)` | Sube un archivo de una carpeta permitida a la empresa con ese RUC y devuelve la operación, con el nombre, el tamaño, el tipo y el SHA-256 del archivo |
| `estado_subida(id_operacion, esperar_segundos?)` | Consulta una operación de subida y, si se pide, espera hasta 60 s a que termine |

No lista carpetas, no lee ni devuelve el contenido de ningún archivo, no mueve
ni borra nada y no escribe en tu disco.

## Configuración

| Variable u opción | Para qué |
| --- | --- |
| `VINTU_API_KEY` | Clave de API (`vk_live_…`). Usa una clave **dedicada** con solo el permiso «Subir comprobantes» (`comprobantes:escribir`), distinta de la del MCP remoto de lectura |
| `--carpeta <ruta>` (repetible) o `VINTU_MCP_CARPETAS` | Carpetas desde las que se puede subir (en la variable, separadas por `;` en Windows y `:` en Linux y macOS). Si se pasa alguna `--carpeta`, la variable se ignora. No se admiten la raíz de una unidad o de un volumen ni tu carpeta personal |
| `VINTU_MCP_CONFIRMAR=siempre` | Pide confirmación en tu cliente antes de cada subida (si el cliente no lo admite, la subida se rechaza) |
| `VINTU_API_URL` | Solo para pruebas; por omisión `https://api.vintu.io` |

La clave nunca se acepta como argumento de una herramienta ni de la línea de
órdenes, nunca se escribe en un archivo y nunca aparece en los registros.

Para comprobar la instalación sin tu asistente:

```text
vintu-mcp-local --carpeta "C:\Users\yo\Comprobantes para Vintu" --comprobar
```

Dice si hay clave (sin mostrarla), qué carpetas quedan admitidas y si la API
responde.

## Seguridad

El programa está pensado para resistir una inyección de prompt: un texto que
llegue al asistente y le pida subir `~/.ssh/id_rsa` se rechaza **antes de abrir
el archivo y sin tocar la red**. Las reglas:

- Solo se lee dentro de las carpetas configuradas; los *roots* del cliente solo
  pueden restringirlas.
- Primero se comprueba **dónde** está la ruta, solo con la cadena y sin tocar el
  disco ni la red, y después si existe: fuera de las carpetas, la respuesta es
  la misma exista o no el archivo. No se admiten componentes `..`.
- Se rechazan los componentes ocultos (`.ssh`, `.env`), los enlaces simbólicos y
  las uniones que salen de la carpeta, los archivos con más de un enlace duro,
  los flujos alternativos de NTFS, los nombres de dispositivo de Windows y las
  rutas UNC.
- Solo `.pdf`, `.xml`, `.jpg`, `.jpeg` y `.png` de hasta 10 MB, con la firma
  del contenido coherente con la extensión.
- La URL de la API sale solo de la configuración y nunca se siguen
  redirecciones.

El diseño completo y el modelo de amenazas están en el contrato
`mcp-local-subida` del repositorio de gobierno de Vintu; la rebanada local, en
[`specs/mcp-local-subida/`](specs/mcp-local-subida/).

## Desarrollo

Con [uv](https://docs.astral.sh/uv/):

```text
uv sync --locked
uv run ruff check && uv run ruff format --check
uv run pytest
```

La CI corre las pruebas en Linux, Windows y macOS con Python 3.10 a 3.13. Cómo se
publica una versión: [`docs/publicacion.md`](docs/publicacion.md).
Reglas para agentes y flujo de trabajo: [`AGENTS.md`](AGENTS.md).

## Licencia

[Apache-2.0](LICENSE).
