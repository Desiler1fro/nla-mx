"""
Estado-tanda v1 (plan del PR 1b de la Parte B, v2, secciones 2 y 3; nota N3 del plan v2 de la Parte
B, decidida en 59.6; B2-P8; D59-1 con C1 a C4): un archivo por tanda que registra como termino la
tanda (estado), las huellas de resultados.json, progreso.jsonl y las consolas de esa tanda, y la hora
UTC de escritura. El analisis del conjunto (analisis_conjunto_v3.py) exige uno por tanda.

No interpreta ningun archivo: cada uno se lee una vez, en binario y por bloques, y de esa lectura
salen su sha256 y sus bytes. resultados.json, progreso.jsonl y las consolas pueden traer textos de la
DB: este script nunca los decodifica ni los imprime. Solo imprime codigos, nombres de archivo y
huellas.

Estados: completa, revisar_servicio (REVISAR de servicio durante la tanda; la tanda termino), colgada
(mas de 1.5 veces la estimacion de M para la tanda) y sin_vigilancia (30 s o mas sin linea nueva).
Modos: vigilada (lo escribe el usuario con esta CLI al cierre de la tanda, aplicando B2-P8 a mano) y
cadena (solo el orquestador del PR 2, con escribir_estado_tanda). En vigilada no existe
sin_vigilancia (C2). La CLI solo admite el modo vigilada.

Salida: estado-tanda-<N>.json, con N el numero de tanda; archivo nuevo (modo x), fuera de la carpeta
de la corrida; JSON UTF-8 con sort_keys e indent 2. Su huella es la de los bytes que se escriben,
calculada en memoria; despues se relee el archivo y se compara con esa huella (regla de leer una vez
y hashear esos bytes, 27). Codigo 0 con la salida escrita y comprobada; 2 si algo no cuadra, sin
escribir nada, o si la relectura no coincide (la salida queda escrita y no vale).

Uso, desde la raiz del repo:
    python3 scripts/estado_tanda_v3.py --modo vigilada --tanda 1 --estado completa \\
        --corrida <carpeta de la corrida> --consola <ruta> [--consola <ruta> ...] \\
        --salida <carpeta>/estado-tanda-1.json
"""

import argparse
import hashlib
import json
import os
import re
import sys
import time

import piloto_m1_v3 as v3

ESQUEMA = "estado-tanda-v1"
MODOS = ("vigilada", "cadena")
ESTADOS = ("completa", "revisar_servicio", "colgada", "sin_vigilancia")
ESTADOS_POR_MODO = {"vigilada": ("completa", "revisar_servicio", "colgada"), "cadena": ESTADOS}
MODOS_CLI = ("vigilada",)                       # respuesta 6 de la PARADA A del PR 1b
RESULTADOS = "resultados.json"
PROGRESO = "progreso.jsonl"
PATRON_SALIDA = re.compile(r"^estado-tanda-([1-9][0-9]*)\.json$")
PATRON_TANDA = re.compile(r"^[1-9][0-9]*$")
PATRON_UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
PATRON_CONSOLA = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
CLAVES = ("archivos", "corrida", "escrito_utc", "esquema", "estado", "modo", "tanda")
CLAVES_ARCHIVOS = ("consolas", "progreso", "resultados")
CLAVES_ARCHIVO = ("bytes", "nombre", "sha256")
BLOQUE = 1 << 20


def _entero(x):
    return isinstance(x, int) and not isinstance(x, bool)


def nombre_salida(tanda):
    return f"estado-tanda-{tanda}.json"


def huella_y_bytes(ruta):
    """sha256 y numero de bytes de una sola lectura en binario, por bloques, sin interpretar nada."""
    h, n = hashlib.sha256(), 0
    with open(ruta, "rb") as f:
        while True:
            bloque = f.read(BLOQUE)
            if not bloque:
                break
            h.update(bloque)
            n += len(bloque)
    return h.hexdigest(), n


def _claves_exactas(d, claves, donde):
    if not isinstance(d, dict):
        raise ValueError(f"{donde}: no es un objeto")
    if sorted(d) != sorted(claves):
        raise ValueError(f"{donde}: claves distintas de las del esquema")


def _validar_archivo(x, donde, nombre=None):
    _claves_exactas(x, CLAVES_ARCHIVO, donde)
    if not isinstance(x["nombre"], str) or (nombre is not None and x["nombre"] != nombre):
        raise ValueError(f"{donde}.nombre: no es {nombre}")
    if not isinstance(x["sha256"], str) or not v3.PATRON_SHA256.match(x["sha256"]):
        raise ValueError(f"{donde}.sha256: no es un sha256 de 64 hexadecimales en minusculas")
    if not _entero(x["bytes"]) or x["bytes"] < 0:
        raise ValueError(f"{donde}.bytes: no es un entero >= 0")


def validar_estado_tanda(obj):
    """Esquema exacto de estado-tanda v1 (plan del PR 1b, v2, 2.2): ni claves de mas ni de menos en
    ningun nivel, tipos y valores permitidos. Lanza ValueError con la ruta de la clave (sin valores)."""
    _claves_exactas(obj, CLAVES, "raiz")
    if obj["esquema"] != ESQUEMA:
        raise ValueError(f"esquema: no es {ESQUEMA}")
    if obj["modo"] not in MODOS:
        raise ValueError("modo: fuera de " + ", ".join(MODOS))
    if not _entero(obj["tanda"]) or obj["tanda"] < 1:
        raise ValueError("tanda: no es un entero >= 1")
    if obj["estado"] not in ESTADOS_POR_MODO[obj["modo"]]:
        raise ValueError(f"estado: no permitido en modo {obj['modo']}")
    if not isinstance(obj["corrida"], str) or not v3.PATRON_CORRIDA.match(obj["corrida"]):
        raise ValueError("corrida: fuera del patron de validar_corrida")
    if not isinstance(obj["escrito_utc"], str) or not PATRON_UTC.match(obj["escrito_utc"]):
        raise ValueError("escrito_utc: no es AAAA-MM-DDTHH:MM:SSZ")
    a = obj["archivos"]
    _claves_exactas(a, CLAVES_ARCHIVOS, "archivos")
    _validar_archivo(a["resultados"], "archivos.resultados", RESULTADOS)
    _validar_archivo(a["progreso"], "archivos.progreso", PROGRESO)
    if not isinstance(a["consolas"], list) or not a["consolas"]:
        raise ValueError("archivos.consolas: no es una lista no vacia")
    reservados = {RESULTADOS, PROGRESO, nombre_salida(obj["tanda"])}
    vistos = set()
    for i, c in enumerate(a["consolas"]):
        donde = f"archivos.consolas[{i}]"
        _validar_archivo(c, donde)
        if not PATRON_CONSOLA.match(c["nombre"]) or c["nombre"] in reservados or c["nombre"] in vistos:
            raise ValueError(f"{donde}.nombre: fuera del patron, reservado o repetido")
        vistos.add(c["nombre"])


def _regular(ruta, donde):
    if not os.path.isfile(ruta):
        raise ValueError(f"{donde}: {os.path.basename(ruta) or ruta} no existe o no es un archivo regular")


def _dentro(ruta, carpeta):
    ruta, carpeta = os.path.realpath(ruta), os.path.realpath(carpeta)
    return ruta == carpeta or ruta.startswith(carpeta + os.sep)


def escribir_estado_tanda(modo, tanda, estado, corrida, consolas, salida):
    """Escribe el estado-tanda v1 de una tanda en salida (modo x) y devuelve su sha256, el de los bytes
    escritos, calculado en memoria y comprobado contra una relectura del archivo. Admite los dos modos
    con las reglas del esquema (sin_vigilancia solo en cadena). Lanza ValueError, sin escribir nada, si
    algo no cuadra, o con la salida ya escrita si la relectura no coincide; el motivo solo lleva claves
    y nombres de archivo."""
    return _escribir(modo, tanda, estado, corrida, consolas, salida)[0]


def _escribir(modo, tanda, estado, corrida, consolas, salida):
    """(huella, objeto escrito) de escribir_estado_tanda; la CLI imprime del objeto en memoria."""
    if modo not in MODOS:
        raise ValueError("modo: fuera de " + ", ".join(MODOS))
    if not _entero(tanda) or tanda < 1:
        raise ValueError("tanda: no es un entero >= 1")
    if estado not in ESTADOS_POR_MODO[modo]:
        raise ValueError(f"estado: {estado} no permitido en modo {modo}")
    if not os.path.isdir(corrida):
        raise ValueError("corrida: no es una carpeta")
    nombre_corrida = os.path.basename(os.path.normpath(corrida))
    if not v3.PATRON_CORRIDA.match(nombre_corrida):
        raise ValueError("corrida: el nombre de la carpeta no cumple el patron de validar_corrida")
    rutas = {"resultados": os.path.join(corrida, RESULTADOS), "progreso": os.path.join(corrida, PROGRESO)}
    for rol, ruta in rutas.items():
        _regular(ruta, f"corrida ({rol})")
    base = os.path.basename(salida)
    m = PATRON_SALIDA.match(base)
    if not m or int(m.group(1)) != tanda:
        raise ValueError(f"salida: el nombre debe ser {nombre_salida(tanda)}")
    carpeta_salida = os.path.dirname(os.path.abspath(salida))
    if not os.path.isdir(carpeta_salida):
        raise ValueError("salida: su carpeta no existe")
    if _dentro(carpeta_salida, corrida):
        raise ValueError("salida: no puede quedar dentro de la carpeta de la corrida")
    if os.path.lexists(salida):
        raise ValueError(f"salida: {base} ya existe; no se sobrescribe")
    consolas = list(consolas or [])
    if not consolas:
        raise ValueError("consolas: se requiere al menos una")
    reservados = {RESULTADOS, PROGRESO, base}
    reales, nombres = set(), set()
    for ruta in consolas:
        _regular(ruta, "consola")
        nombre, real = os.path.basename(ruta), os.path.realpath(ruta)
        if real in reales:
            raise ValueError(f"consola: {nombre} repetida")
        if not PATRON_CONSOLA.match(nombre) or nombre in reservados or nombre in nombres:
            raise ValueError(f"consola: {nombre} fuera del patron, reservado o repetido")
        reales.add(real)
        nombres.add(nombre)

    archivos = {}
    for rol, ruta in rutas.items():
        h, n = huella_y_bytes(ruta)
        archivos[rol] = {"nombre": os.path.basename(ruta), "sha256": h, "bytes": n}
    archivos["consolas"] = []
    for ruta in consolas:
        h, n = huella_y_bytes(ruta)
        archivos["consolas"].append({"nombre": os.path.basename(ruta), "sha256": h, "bytes": n})
    obj = {"esquema": ESQUEMA, "modo": modo, "tanda": tanda, "estado": estado, "corrida": nombre_corrida,
           "escrito_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "archivos": archivos}
    validar_estado_tanda(obj)
    datos = (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    huella = hashlib.sha256(datos).hexdigest()
    try:
        with open(salida, "xb") as f:
            f.write(datos)
    except FileExistsError:
        raise ValueError(f"salida: {base} ya existe; no se sobrescribe") from None
    if huella_y_bytes(salida) != (huella, len(datos)):
        raise ValueError(f"salida: la relectura de {base} no coincide con la huella de los bytes escritos")
    return huella, obj


def _tipo_tanda(valor):
    if not PATRON_TANDA.match(valor):
        raise argparse.ArgumentTypeError(f"--tanda {valor!r}: se requiere un entero >= 1 sin ceros a la izquierda")
    return int(valor)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modo", required=True, choices=MODOS_CLI,
                    help="vigilada (el modo cadena solo lo escribe el orquestador)")
    ap.add_argument("--tanda", required=True, type=_tipo_tanda, help="numero de tanda (1, 2, ...)")
    ap.add_argument("--estado", required=True, choices=ESTADOS_POR_MODO["vigilada"],
                    help="como termino la tanda (B2-P8 aplicado a mano)")
    ap.add_argument("--corrida", required=True,
                    help="carpeta de la corrida, con resultados.json y progreso.jsonl")
    ap.add_argument("--consola", action="append", default=None, required=True,
                    help="consola o registro de la tanda; repetible, al menos una")
    ap.add_argument("--salida", required=True, help="estado-tanda-<N>.json nuevo, fuera de la carpeta de la corrida")
    args = ap.parse_args(argv)
    try:
        huella, obj = _escribir(args.modo, args.tanda, args.estado, args.corrida, args.consola, args.salida)
    except ValueError as e:
        print(f"estado-tanda: RECHAZADO: {e}")
        sys.exit(2)
    a = obj["archivos"]
    for rol, x in [("resultados", a["resultados"]), ("progreso", a["progreso"])] + \
            [("consola", c) for c in a["consolas"]]:
        print(f"{rol} {x['nombre']} sha256={x['sha256']} bytes={x['bytes']}")
    print(f"estado-tanda {obj['tanda']} {obj['estado']} sha256={huella}")


if __name__ == "__main__":
    main()
