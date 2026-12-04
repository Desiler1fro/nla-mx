"""
Tablas de sesion del paso 7b (plan v2 de la Parte B, 4.9; B2-P10 y B2-A4): cada tabla de sesion,
generada con anclaje_v3.py --only <ids de la sesion>, se compara fila por fila con la tabla maestra
de los 32 (29 + C101, C102 y C104). No llama al servicio ni lee la DB: solo las tablas, cada una
leida una vez en binario con su huella comprobada antes de interpretarla.

Por sesion se exige, frente a la maestra:
  - formato, criterio, m, db_sha256, db_sha256_final y tokenizador_sha256 iguales;
  - los pares de la sesion son exactamente los de sus tandas (--tanda, la asignacion del paso 7) y
    ningun id se repite entre las tandas de la sesion (asi lo exige --tanda de M);
  - pares_orden es la subsecuencia de la maestra con esos ids (el orden del archivo);
  - cada fila pares[id] es igual a la de la maestra (diferencias de anclaje_v3);
  - token_ids_sha256.brazos = 2 x pares de la sesion.
Se excluyen, declarado: el sha256 de token_ids_sha256 (agrega pares distintos por construccion), el
bloque tokenizador (su huella va en tokenizador_sha256) y servicio. anclaje_v3.py --comparar no sirve
aqui: exige el mismo conjunto de pares y el mismo token_ids_sha256.

El nombre de una sesion son los nombres de sus tandas unidos por "+" (T2+T3). Con una diferencia se
imprime la ruta de la clave, nunca el valor. Codigo 0 con todo en orden ("tablas de sesion OK"), 1 con
diferencias y 2 con argumentos, huellas o archivos que no cuadran.

Uso, desde la raiz del repo:
    python3 scripts/tablas_sesion_v3.py --maestra <maestra.json> <sha256> \\
        --tanda T1 <ids> --tanda T2 <ids> ... --tanda T5 <ids> \\
        --sesion T1 <tabla-t1.json> <sha256> --sesion T2+T3 <tabla-t2-t3.json> <sha256> ...
"""

import argparse
import re
import sys

import anclaje_v3 as an

CLAVES_IGUALES = ("formato", "criterio", "m", "db_sha256", "db_sha256_final", "tokenizador_sha256")
EXCLUIDAS = ("token_ids_sha256.sha256", "tokenizador", "servicio")
PATRON_TANDA = re.compile(r"^T[0-9]+$")
PATRON_ID = re.compile(r"^[A-Z][0-9]{3}$")


class Error(Exception):
    """Argumentos, huellas o archivos que no cuadran (codigo 2)."""


def ids_de_sesion(nombre, tandas):
    """Ids de la sesion (union de sus tandas) en el orden de las tandas. Error si una tanda no existe o
    un id se repite entre las tandas de la sesion."""
    partes = nombre.split("+")
    if not all(PATRON_TANDA.match(p) for p in partes) or len(set(partes)) != len(partes):
        raise Error(f"sesion {nombre!r}: nombre invalido (tandas T<n> unidas por '+', sin repetir)")
    faltan = [p for p in partes if p not in tandas]
    if faltan:
        raise Error(f"sesion {nombre}: tandas sin --tanda: {' '.join(faltan)}")
    ids = [i for p in partes for i in tandas[p]]
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        raise Error(f"sesion {nombre}: ids repetidos entre sus tandas: {' '.join(repetidos)}")
    return ids


def comparar_sesion(maestra, sesion, ids):
    """[ruta de clave] de lo que no cuadra entre la tabla de sesion y la maestra (vacia si todo cuadra)."""
    rutas = [c for c in CLAVES_IGUALES if sesion.get(c, "<falta>") != maestra.get(c, "<falta>")]
    pares_m, pares_s = maestra.get("pares") or {}, sesion.get("pares") or {}
    faltan = [i for i in ids if i not in pares_m]
    if faltan:
        raise Error(f"la maestra no trae {' '.join(faltan)}")
    for i in sorted(set(pares_s) - set(ids)):
        rutas.append(f"pares.{i} (de mas)")
    for i in ids:
        if i not in pares_s:
            rutas.append(f"pares.{i} (falta)")
        else:
            rutas += [r for r, _, _ in an.diferencias(pares_m[i], pares_s[i], f"pares.{i}")]
    esperado = [i for i in maestra.get("pares_orden") or [] if i in set(ids)]
    if sesion.get("pares_orden") != esperado:
        rutas.append("pares_orden")
    if (sesion.get("token_ids_sha256") or {}).get("brazos") != 2 * len(ids):
        rutas.append("token_ids_sha256.brazos")
    return rutas


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maestra", nargs=2, required=True, metavar=("RUTA", "SHA256"), help="tabla maestra (paso 6)")
    ap.add_argument("--tanda", nargs="+", action="append", required=True, metavar="NOMBRE_O_ID",
                    help="NOMBRE ID [ID ...], repetible: la asignacion del paso 7")
    ap.add_argument("--sesion", nargs=3, action="append", required=True, metavar=("NOMBRE", "RUTA", "SHA256"),
                    help="tabla de sesion: NOMBRE (T2+T3), RUTA y huella; repetible")
    args = ap.parse_args(argv)
    tandas = {}
    for t in args.tanda:
        if len(t) < 2 or not PATRON_TANDA.match(t[0]) or t[0] in tandas:
            ap.error(f"--tanda: se requiere NOMBRE T<n> sin repetir y al menos un ID ({' '.join(t[:1])})")
        if not all(PATRON_ID.match(i) for i in t[1:]) or len(set(t[1:])) != len(t[1:]):
            ap.error(f"--tanda {t[0]}: ids invalidos o repetidos")
        tandas[t[0]] = t[1:]
    nombres = [s[0] for s in args.sesion]
    if len(set(nombres)) != len(nombres):
        ap.error("--sesion: nombres repetidos")
    try:
        maestra = an.leer_con_huella(*args.maestra)
        print(f"maestra sha256={args.maestra[1]} pares={len(maestra.get('pares') or {})}")
        con_diferencias = 0
        for nombre, ruta, huella in args.sesion:
            ids = ids_de_sesion(nombre, tandas)
            sesion = an.leer_con_huella(ruta, huella)
            rutas = comparar_sesion(maestra, sesion, ids)
            if rutas:
                con_diferencias += 1
                print(f"sesion {nombre}: {len(ids)} pares, {len(rutas)} diferencias: {' '.join(rutas)}")
            else:
                print(f"sesion {nombre}: {len(ids)} pares, sha256={huella}, fila por fila igual a la maestra")
    except (OSError, ValueError, Error) as e:
        print(f"Abortado: {e}")
        sys.exit(2)
    print(f"excluidas de la comparacion: {', '.join(EXCLUIDAS)}")
    if con_diferencias:
        print(f"tablas de sesion: DIFERENCIAS en {con_diferencias} de {len(args.sesion)}")
        sys.exit(1)
    print("tablas de sesion OK")


if __name__ == "__main__":
    main()
