"""
Verificacion de la entrada contra una lista de huellas en formato sha256sum (P27; data/README.md, seccion "Verificar").

La lista de huellas solo se lee aqui. Formato de sha256sum: una linea por archivo, huella en
hexadecimal minuscula, un espacio, un espacio o "*", y la ruta. Las rutas relativas se resuelven
contra la raiz del repo. Una linea con otro formato (incluidas las rutas con escape "\\" de
sha256sum), una ruta repetida o un archivo ilegible lanzan ErrorHuellas: nunca se adivina.

Ruta de la lista, en orden: el argumento explicito, la variable de entorno NLA_MX_HUELLAS y, por
omision, data/MANIFEST.sha256 de la raiz del repo (la raiz sale de la ubicacion de este archivo, no
del directorio actual). Un valor explicito relativo se resuelve contra el directorio actual. Solo
libreria estandar.

Nota (F3): data/MANIFEST.sha256 vive en el mismo arbol que la DB, asi que por si sola no detecta un
cambio de la DB y de MANIFEST a la vez. Para comprobar contra una lista guardada fuera del repo (por
ejemplo la HUELLAS.sha256 que mantiene el dueño, de la que MANIFEST es copia exacta), exportar
NLA_MX_HUELLAS=<ruta de esa lista> o pasar --huellas.
"""

import os
import re

RAIZ_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_HUELLAS_POR_OMISION = os.path.join(RAIZ_REPO, "data", "MANIFEST.sha256")
VARIABLE_HUELLAS = "NLA_MX_HUELLAS"

PATRON_LINEA = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")


class ErrorHuellas(Exception):
    pass


def resolver_ruta_huellas(argumento=None, entorno=None):
    """Ruta absoluta de HUELLAS: argumento, luego NLA_MX_HUELLAS, luego la ruta por omision."""
    entorno = os.environ if entorno is None else entorno
    if argumento:
        return os.path.abspath(argumento)
    if entorno.get(VARIABLE_HUELLAS):
        return os.path.abspath(entorno[VARIABLE_HUELLAS])
    return RUTA_HUELLAS_POR_OMISION


def leer_huellas(ruta, raiz=RAIZ_REPO):
    """{ruta real: sha256}. Lanza ErrorHuellas si el archivo no se puede leer o alguna linea
    no tiene el formato de sha256sum."""
    try:
        with open(ruta, "rb") as f:
            texto = f.read().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ErrorHuellas(f"no se pudo leer {ruta}: {type(e).__name__}: {e}") from e
    huellas = {}
    for n, linea in enumerate(texto.splitlines(), 1):
        if not linea.strip():
            continue
        m = PATRON_LINEA.match(linea)
        if not m:
            raise ErrorHuellas(f"{ruta}:{n}: linea con formato distinto de sha256sum")
        huella, listada = m.groups()
        clave = os.path.realpath(os.path.join(raiz, listada))
        if clave in huellas:
            raise ErrorHuellas(f"{ruta}:{n}: ruta repetida: {listada}")
        huellas[clave] = huella
    return huellas


def huella_esperada(entrada, ruta_huellas, raiz=RAIZ_REPO):
    """Huella listada para `entrada`. Lanza ErrorHuellas si no esta listada; no abre `entrada`."""
    esperada = leer_huellas(ruta_huellas, raiz).get(os.path.realpath(entrada))
    if esperada is None:
        raise ErrorHuellas(f"{entrada} no esta listada en {ruta_huellas}")
    return esperada
