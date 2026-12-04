"""
Anclaje previo del criterio v3-2026-10-30 (plan 0.0.17, 2.2 y bloque A; bitacora 48.4).

Por par y brazo, solo numeros: t_start, tw, tokens del keyword, ventana, linea base, G3, G1,
primer token distinto, candidatas nulas (3.1), nulas elegidas con m (D3) y m efectivo, tramo del
perfil (3.8, del primer token distinto a G1) y tipo de token de cada posicion en codigos (P palabra,
N numero, S signo, O otro). De los token_id solo se guarda su sha256: decodificados darian el texto.

Usa solo /health y /tokenize. Las posiciones salen de preparar_par_v3 y plan_par del piloto, las
mismas funciones de la corrida, para que la tabla y la corrida no puedan divergir. La DB se lee con
P27 y cargador_db (huella al inicio y al final), igual que en el piloto.

Huella del tokenizador (48.4, duda 11): la receta de la captura de /tokenize de la sesion 2
(equivalencia_7b.py, sha256 ac2117c9..., funciones pasada y huella), sin cambios: POST /tokenize con
{"text": FRASE_TOKENIZADOR} y sha256 del JSON canonico de la respuesta completa (sort_keys,
separadores "," y ":", ensure_ascii=False, UTF-8). Sus primeros 16 caracteres deben ser
35e8ec2187c8cdc7 (§41.7), igual en el 1.5B y en el 7B.

La tabla se escribe en --salida, que no puede existir, y se imprime su huella. Con --comparar
<tabla> --comparar-sha256 <huella> (bloque A en el 7B) se compara ademas con la tabla de referencia:
OK solo si coincide todo lo que no depende del modelo; si no, se lista lo que difiere, en numeros.

Uso, desde la raiz del repo:
    python3 scripts/anclaje_v3.py --entrada <entrega> --only C101 C102 C103 C104 --m 4 --salida <tabla.json>
    python3 scripts/anclaje_v3.py --entrada <entrega> --only C101 C102 C103 C104 --m 4 --modelo 7b \\
        --dispositivo mps --base-url http://127.0.0.1:15009 --salida <tabla-7b.json> \\
        --comparar <tabla.json> --comparar-sha256 <huella>
"""

import argparse
import hashlib
import json
import os
import sys

import piloto_m1_v3 as v3

FORMATO_TABLA = "anclaje-v3-2026-11-04"
CODIGOS_TIPO = {"palabra": "P", "numero": "N", "signo": "S", "otro": "O"}
CODIGOS_DISTANCIA = {"cercana": "C", "lejana": "L", "sin_tramo": "T"}
# Receta de la sesion 2 (§41.7): frase y canonizacion de equivalencia_7b.py, sin cambios.
FRASE_TOKENIZADOR = "La bicicleta azul quedó guardada junto al portón del patio."
HUELLA_TOKENIZADOR_S2 = "35e8ec2187c8cdc7"
RECETA_TOKENIZADOR = {
    "origen": "equivalencia_7b.py (sesion 2, §41.7), funciones pasada y huella",
    "script_sha256": "ac2117c99aa9af0d4cb748694df7c5d7a9c575cb7da279c7bb5758c1d6182df5",
    "peticion": "POST /tokenize {\"text\": FRASE_TOKENIZADOR}",
    "huella": "sha256 de json.dumps(respuesta, sort_keys=True, separators=(',', ':'), ensure_ascii=False) "
              "en UTF-8; se comparan los primeros 16 caracteres",
}
# Lo que se compara en el bloque A: todo menos el servicio y la propia huella de la tabla.
CLAVES_COMPARADAS = ("formato", "criterio", "m", "pares_orden", "pares", "token_ids_sha256", "db_sha256",
                     "tokenizador_sha256")
ANCHO_VALOR = 120


def canonico(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def huella_tokenizador(respuesta):
    return hashlib.sha256(canonico(respuesta)).hexdigest()


def sha256_ids(ids):
    return hashlib.sha256(canonico(list(ids))).hexdigest()


def ordenados(tokens):
    return sorted(tokens, key=lambda t: t["position"])


def codigo_tipo(token):
    return CODIGOS_TIPO[v3.tipo_token(token)]


def tabla_brazo(prep_b, plan_b):
    """Solo numeros, codigos y huellas de un brazo."""
    tok, pos, tramo = prep_b["tok"], prep_b["pos"], prep_b["tramo"]
    toks = ordenados(tok["tokens"])
    by_tok = {t["position"]: t for t in toks}
    perfil = plan_b["perfil"]
    return {
        "n_tokens": len(toks),
        "token_ids_sha256": sha256_ids(t["token_id"] for t in toks),
        "tramo_usuario": {"inicio": min(tramo), "fin": max(tramo), "n": len(tramo)},
        "t_start": pos["t_start"], "tw": pos["tw"], "tokens_keyword": pos["tw"] - pos["t_start"] + 1,
        "tw_v2": pos["tw_v2"], "tw_difiere": pos["tw_difiere"],
        "ventana": pos["ventana"], "ventana_recortada": pos["ventana_recortada"],
        "linea_base": pos["linea_base"], "g3": pos["g3"], "g1": pos["g1"],
        "nueve": plan_b["nueve"],
        "nulas": [{"clase": x["clase"], "posicion": x["posicion"], "distancia": CODIGOS_DISTANCIA[x["distancia"]],
                   "tipo_token": codigo_tipo(by_tok[x["posicion"]]["token"])} for x in plan_b["nulas"]],
        "perfil": {"inicio": perfil[0] if perfil else None, "fin": perfil[-1] if perfil else None,
                   "n": len(perfil), "posiciones": perfil},
        "tipo_token_tw": codigo_tipo(by_tok[pos["tw"]]["token"]),
        "tipos_token": "".join(codigo_tipo(t["token"]) for t in toks),
    }


def tabla_par(par, prep, plan):
    lim = plan["limite_candidatas"]
    return {
        "control_positivo": par.rol == v3.ROL_POSITIVO,
        "primer_token_distinto": plan["primer_token_distinto"],
        "limite_candidatas": {"limite": lim["limite"], "motivo": lim["motivo"],
                              "t_start_y_primer_distinto_difieren": lim["t_start_y_primer_distinto_difieren"]},
        "candidatas": plan["candidatas"], "n_candidatas": plan["n_candidatas"],
        "m_pedido": plan["m_pedido"], "m_efectivo": plan["m_efectivo"],
        "m_declarado_menor": plan["m_declarado_menor"], "nulas_extra": plan["nulas_extra"],
        "advertencia_3_1b": [b for b in v3.BRAZOS if plan["brazos"][b]["tipo_token_tw"] != "palabra"],
        "brazos": {b: tabla_brazo(prep[b], plan["brazos"][b]) for b in v3.BRAZOS},
    }


def plan_anclaje(prep, m):
    """plan_par del piloto con el perfil encendido (la opcion aun no se conoce: la fija M) y el mayor
    N_max, para que el tramo del perfil quede en la tabla."""
    return v3.plan_par(prep, m, True, max(v3.N_MAX_PERMITIDOS))


def construir_tabla(pares, preps, planes, m, db, tokenizador, servicio):
    ids = {p.id: {b: [t["token_id"] for t in ordenados(preps[p.id][b]["tok"]["tokens"])] for b in v3.BRAZOS}
           for p in pares}
    return {
        "formato": FORMATO_TABLA, "criterio": v3.CRITERIO_V3, "m": m,
        "pares_orden": [p.id for p in pares],
        "pares": {p.id: tabla_par(p, preps[p.id], planes[p.id]) for p in pares},
        "token_ids_sha256": {"brazos": 2 * len(pares), "sha256": hashlib.sha256(canonico(ids)).hexdigest()},
        "db_sha256": db["sha256"], "db_sha256_final": db["sha256_final"],
        "tokenizador_sha256": tokenizador["sha256"], "tokenizador": tokenizador,
        "servicio": servicio,
    }


def diferencias(ref, act, ruta=""):
    """[(ruta, valor de referencia, valor actual)] de todo lo que difiere, recorriendo dict y list."""
    if isinstance(ref, dict) and isinstance(act, dict):
        out = []
        for k in sorted(set(ref) | set(act), key=str):
            sub = f"{ruta}.{k}" if ruta else str(k)
            if k not in ref or k not in act:
                out.append((sub, ref.get(k, "<falta>"), act.get(k, "<falta>")))
            else:
                out += diferencias(ref[k], act[k], sub)
        return out
    if isinstance(ref, list) and isinstance(act, list) and len(ref) == len(act):
        out = []
        for i, (a, b) in enumerate(zip(ref, act)):
            out += diferencias(a, b, f"{ruta}[{i}]")
        return out
    if ref != act or type(ref) is not type(act):
        return [(ruta, ref, act)]
    return []


def comparar_tablas(referencia, actual):
    return diferencias({k: referencia.get(k, "<falta>") for k in CLAVES_COMPARADAS},
                       {k: actual.get(k, "<falta>") for k in CLAVES_COMPARADAS})


def corto(valor):
    s = json.dumps(valor, ensure_ascii=True)
    return s if len(s) <= ANCHO_VALOR else s[:ANCHO_VALOR] + "..."


def leer_con_huella(ruta, sha256_esperada):
    """JSON leido una vez en binario, con su huella comprobada antes de interpretarlo."""
    esperada = (sha256_esperada or "").strip().lower()
    if not v3.PATRON_SHA256.match(esperada):
        raise ValueError("la huella debe ser un sha256 de 64 caracteres hexadecimales")
    with open(ruta, "rb") as f:
        datos = f.read()
    real = hashlib.sha256(datos).hexdigest()
    if real != esperada:
        raise ValueError(f"huella de {ruta} = {real}; se esperaba {esperada}")
    try:
        return json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"{ruta} no es JSON valido: {type(e).__name__}") from None


def escribir_nuevo(ruta, obj):
    """Escribe el JSON solo si el archivo no existe (modo x) y devuelve su sha256."""
    datos = (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with open(ruta, "xb") as f:
        f.write(datos)
    return hashlib.sha256(datos).hexdigest()


def _tipo_m(valor):
    if not valor.isdigit():
        raise argparse.ArgumentTypeError(f"--m {valor!r}: se requiere un entero >= 0")
    return int(valor)


def imprimir_par(pid, t):
    lim = t["limite_candidatas"]
    print(f"{pid} positivo={int(t['control_positivo'])} primer_distinto={t['primer_token_distinto']} "
          f"limite={lim['limite']} ({lim['motivo']}) candidatas={t['n_candidatas']} {t['candidatas']} "
          f"m={t['m_efectivo']}/{t['m_pedido']} extra={t['nulas_extra']} 3.1b={t['advertencia_3_1b']}")
    for b in v3.BRAZOS:
        x = t["brazos"][b]
        nulas = " ".join(f"{n['posicion']}{n['distancia']}{n['tipo_token']}" for n in x["nulas"])
        print(f"  {b}: n={x['n_tokens']} tramo={x['tramo_usuario']['inicio']}-{x['tramo_usuario']['fin']} "
              f"t_start={x['t_start']} tw={x['tw']} kw={x['tokens_keyword']} ventana={x['ventana']} "
              f"lb={x['linea_base']} g3={x['g3']} g1={x['g1']} nueve={x['nueve']} nulas=[{nulas}] "
              f"perfil={x['perfil']['inicio']}-{x['perfil']['fin']} ({x['perfil']['n']}) tw_tipo={x['tipo_token_tw']} "
              f"tipos={x['tipos_token']} ids={x['token_ids_sha256'][:16]}")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entrada", required=True, help="JSON de la DB (P27 contra HUELLAS.sha256)")
    ap.add_argument("--huellas", default=None, help="HUELLAS.sha256; por omision la del piloto (P27)")
    ap.add_argument("--only", nargs="+", required=True, help="ids de los pares (los 4 controles)")
    ap.add_argument("--m", type=_tipo_m, required=True, help="nulas extra por brazo (D3: 4)")
    ap.add_argument("--salida", required=True, help="tabla JSON nueva; no se sobrescribe")
    ap.add_argument("--comparar", default=None, help="tabla de referencia (bloque A)")
    ap.add_argument("--comparar-sha256", default=None, help="huella de la tabla de --comparar")
    ap.add_argument("--base-url", default=v3.BASE_URL)
    ap.add_argument("--modelo", choices=tuple(v3.MODELOS), default=v3.MODELO_POR_OMISION)
    ap.add_argument("--dispositivo", choices=v3.DISPOSITIVOS, default=v3.DISPOSITIVO_POR_OMISION,
                    help="cuda: NO VERIFICADO (piloto_m1_v3.py)")
    args = ap.parse_args(argv)
    if (args.comparar is None) != (args.comparar_sha256 is None):
        ap.error("--comparar y --comparar-sha256 van juntas")
    if os.path.exists(args.salida):
        ap.error(f"{args.salida} ya existe; no se sobrescribe")
    referencia = None
    if args.comparar is not None:
        try:
            referencia = leer_con_huella(args.comparar, args.comparar_sha256)
        except (OSError, ValueError) as e:
            ap.error(f"--comparar: {e}")
    base_url = args.base_url.rstrip("/")

    todos, fuente, descartados, excluidos = v3.cargar_fuente("db", args.entrada, args.huellas)
    pares = v3.seleccionar_pares(args.only, todos, descartados, excluidos)
    print(f"db sha256={fuente['sha256']} aptos={len(todos)} pares={len(pares)}: {' '.join(p.id for p in pares)}")
    health = v3.verificar_health(base_url, args.modelo, args.dispositivo)
    respuesta = v3._post(base_url, "/tokenize", {"text": FRASE_TOKENIZADOR}, timeout=60)
    h_tok = huella_tokenizador(respuesta)
    tokenizador = {"sha256": h_tok, "coincide_s2": h_tok[:16] == HUELLA_TOKENIZADOR_S2,
                   "esperada_s2": HUELLA_TOKENIZADOR_S2, "receta": RECETA_TOKENIZADOR}
    preps, planes = {}, {}
    for par in pares:
        preps[par.id] = v3.preparar_par_v3(base_url, par)
        planes[par.id] = plan_anclaje(preps[par.id], args.m)
    final, cambiada = v3.sha256_final(fuente["ruta"], fuente["sha256"])
    servicio = {"modelo": args.modelo, "dispositivo": args.dispositivo,
                "d_model": health.get("d_model"), "extraction_layer": health.get("extraction_layer")}
    tabla = construir_tabla(pares, preps, planes, args.m, {"sha256": fuente["sha256"], "sha256_final": final},
                            tokenizador, servicio)
    huella = escribir_nuevo(args.salida, tabla)
    for pid in tabla["pares_orden"]:
        imprimir_par(pid, tabla["pares"][pid])
    print(f"token_ids de {tabla['token_ids_sha256']['brazos']} brazos: {tabla['token_ids_sha256']['sha256']}")
    print(f"tokenizador {h_tok[:16]} (s2 {HUELLA_TOKENIZADOR_S2}): {'coincide' if tokenizador['coincide_s2'] else 'DISTINTA'}")
    print(f"db sha256 final={final} cambiada={cambiada}")
    print(f"tabla {args.salida} sha256={huella}")
    if cambiada:
        sys.exit("Abortado: la huella de la DB cambio durante el anclaje")
    if not tokenizador["coincide_s2"]:
        sys.exit(f"PARADA: la huella de /tokenize ({h_tok[:16]}) no es la de la sesion 2 ({HUELLA_TOKENIZADOR_S2})")
    if referencia is not None:
        difs = comparar_tablas(referencia, tabla)
        if difs:
            print(f"comparacion con {args.comparar}: {len(difs)} diferencias")
            for ruta, a, b in difs:
                print(f"  {ruta}: referencia={corto(a)} actual={corto(b)}")
            sys.exit("PARADA: la tabla no coincide con la de referencia")
        print(f"comparacion con {args.comparar}: OK, sin diferencias")
    print("anclaje v3 OK")


if __name__ == "__main__":
    main()
