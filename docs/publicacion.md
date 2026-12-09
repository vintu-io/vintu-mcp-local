# Publicar una versión en PyPI

La publicación usa la **publicación de confianza** de PyPI desde
`.github/workflows/publicar.yml`, sin ningún secreto guardado. PyPI confía en este
repositorio, en ese flujo y en el entorno `pypi`. El entorno exige la aprobación de un
revisor.

1. Subir la versión en `pyproject.toml` y en `src/vintu_mcp_local/__init__.py` con una PR,
   y fusionarla con la CI en verde.
2. Crear la etiqueta anotada en el commit de `main` y empujarla:

   ```text
   git tag -a vX.Y.Z -m "vintu-mcp-local X.Y.Z" origin/main
   git push origin vX.Y.Z
   ```

3. En Actions → publicar, esperar a que «construir y comprobar» termine. Comprueba la
   etiqueta, que su commit esté en `main` y la versión, pasa las pruebas y construye. Después,
   en **Review deployments**, aprobar el entorno `pypi`.
4. Comprobar en `https://pypi.org/project/vintu-mcp-local/X.Y.Z/` la rueda, el `.tar.gz` y
   la atestación del flujo.
5. Comprobar en limpio: `uvx vintu-mcp-local@X.Y.Z --version`.

Una versión publicada no se reemplaza: si sale mal, se marca como *yanked* en PyPI y se
publica otra.

Las dependencias directas van fijadas a la versión exacta del `uv.lock`
(`tests/test_version.py` lo comprueba). Para cambiarlas: `uv lock --upgrade-package <paquete>`
y la misma versión en `pyproject.toml`.
