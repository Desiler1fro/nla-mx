"""
Lectura verificada de la DB de español mexicano (huellas: data/MANIFEST.sha256; ver data/README.md, seccion "Verificar").

Una sola lectura en modo "rb": la huella sha256 se calcula sobre esos bytes y el JSON se
decodifica de esos mismos bytes. Al terminar se recalcula la huella desde disco y, si
difiere, se lanza HuellaCambiada. Con `esperada` (la huella listada en HUELLAS.sha256, P27),
los bytes leidos se comparan contra ella antes de decodificarlos. Para el cierre de una
corrida larga, sha256_final recalcula la huella sin lanzar. Solo libreria estandar; aqui
nunca se escribe.
"""

import hashlib
import json

from huellas import ErrorHuellas


class HuellaCambiada(Exception):
    def __init__(self, ruta, antes, despues):
        super().__init__(f"{ruta} antes={antes} despues={despues}")
        self.ruta = ruta
        self.antes = antes
        self.despues = despues


def sha256_archivo(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 16), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_db_verificada(ruta, esperada=None):
    """(datos, {"ruta", "sha256"}). Lanza OSError, UnicodeDecodeError, json.JSONDecodeError,
    HuellaCambiada o, si se da `esperada` y no coincide, ErrorHuellas sin decodificar nada;
    nunca escribe."""
    with open(ruta, "rb") as f:
        crudo = f.read()
    huella = hashlib.sha256(crudo).hexdigest()
    if esperada is not None and huella != esperada:
        raise ErrorHuellas(f"{ruta}: huella {huella} distinta de la listada {esperada}")
    datos = json.loads(crudo.decode("utf-8"))
    despues = sha256_archivo(ruta)
    if despues != huella:
        raise HuellaCambiada(ruta, huella, despues)
    return datos, {"ruta": ruta, "sha256": huella}


def sha256_final(ruta, esperada):
    """Verificacion al cerrar una corrida: (huella actual, cambiada). No lanza; si el archivo
    ya no se puede leer, la huella es None y cuenta como cambiada."""
    try:
        actual = sha256_archivo(ruta)
    except OSError:
        actual = None
    return actual, actual != esperada
