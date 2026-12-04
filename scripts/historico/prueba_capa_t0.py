"""
Prueba T0 de capa de extraccion: compara las capas 16 a 19, con ampliación
preregistrada a 15 a 20, con la misma bateria de textos y posiciones, y emite un
veredicto fijado de antemano.

El servidor se reinicia a mano con NLA_OVERRIDE_EXTRACTION_LAYER=<L> antes de cada
corrida; este script no lo arranca. `correr` aborta si /health no reporta esa capa.

Uso, desde la raiz del repo:
    python3 scripts/historico/prueba_capa_t0.py correr --base-url http://localhost:5009 --layer 18 \\
        --out experimentos/t0/capa18.json
    python3 scripts/historico/prueba_capa_t0.py comparar experimentos/t0/*.json
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

# En scripts/historico/ desde F3: piloto_m1_v2 sigue en scripts/.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from piloto_m1_v2 import PARES  # noqa: E402  importarlo no ejecuta el piloto (main esta protegido)

# ---------------------------------------------------------------------------
# CRITERIO FIJADO DE ANTEMANO. No se ajusta despues de ver resultados.
# ---------------------------------------------------------------------------
ETIQUETA = "t0-v1-2026-09-30"
CAPAS = (16, 17, 18, 19)
CAPAS_INTERIORES = (17, 18)
# Rango ampliado (6 capas): misma regla, otro conjunto de capas interiores.
CAPAS_AMPLIADAS = (15, 16, 17, 18, 19, 20)
CAPAS_AMPLIADAS_INTERIORES = (16, 17, 18, 19)
TEMPERATURA = 0
MAX_NEW_TOKENS = 40
POSICION_INICIAL = 1  # se omite la posicion 0
UMBRAL_VICTORIAS = 0.60
ID_CONTROL = "ctrl-0001"

TEXTO_HUMO = "The bridge was built in 1937 and is painted orange."


def construir_textos():
    textos = [("humo", TEXTO_HUMO)]
    for par in PARES:
        textos.append((f"{par.id}:cue", par.ejemplo_uso))
        textos.append((f"{par.id}:neutro", par.ejemplo_neutro))
    return textos


# ---------------------------------------------------------------------------
# Cliente HTTP (mismo formato que piloto_m1_v2.py)
# ---------------------------------------------------------------------------
def _get(base_url, path, timeout=60):
    with urllib.request.urlopen(f"{base_url}{path}", timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _post(base_url, path, payload, timeout):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}{path}", data=data,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def tokenize(base_url, text):
    return _post(base_url, "/tokenize", {"text": text}, timeout=60)


def explain(base_url, text, position):
    # El piloto no envia temperatura; aqui se fija la constante del criterio.
    return _post(base_url, "/explain", {
        "text": text, "positions": [position], "max_new_tokens": MAX_NEW_TOKENS,
        "temperature": TEMPERATURA,
    }, timeout=300)


# ---------------------------------------------------------------------------
# correr
# ---------------------------------------------------------------------------
def cmd_correr(args):
    base_url = args.base_url.rstrip("/")
    if args.stride < 1:
        sys.exit("--stride debe ser >= 1")

    try:
        health = _get(base_url, "/health")
    except urllib.error.URLError as e:
        sys.exit(f"No se pudo consultar /health en {base_url}: {e}")
    if health.get("extraction_layer") != args.layer:
        sys.exit(f"Abortado: /health reporta extraction_layer={health.get('extraction_layer')!r}, "
                 f"se pidio --layer {args.layer}. Reinicia el servidor con "
                 f"NLA_OVERRIDE_EXTRACTION_LAYER={args.layer}.")

    salida = {
        "etiqueta": ETIQUETA, "layer": args.layer, "stride": args.stride,
        "temperatura": TEMPERATURA, "max_new_tokens": MAX_NEW_TOKENS,
        "posicion_inicial": POSICION_INICIAL, "resultados": [],
    }
    if os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            previo = json.load(f)
        distintos = {k: (previo.get(k), v) for k, v in salida.items()
                     if k != "resultados" and previo.get(k) != v}
        if distintos:
            sys.exit(f"Abortado: {args.out} ya existe con otra configuracion "
                     f"(guardado, pedido): {distintos}")
        salida["resultados"] = previo["resultados"]
        print(f"Reanudando {args.out}: {len(salida['resultados'])} resultados ya guardados")
    hechos = {(r["texto_id"], r["position"]) for r in salida["resultados"]}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    nuevas = 0
    for texto_id, texto in construir_textos():
        posiciones = sorted({t["position"] for t in tokenize(base_url, texto)["tokens"]
                             if t["position"] >= POSICION_INICIAL})[::args.stride]
        pendientes = [p for p in posiciones if (texto_id, p) not in hechos]
        print(f"{texto_id}: {len(posiciones)} posiciones, {len(pendientes)} pendientes")
        for pos in pendientes:
            t0 = time.monotonic()
            r = explain(base_url, texto, pos)["results"][0]
            dt = time.monotonic() - t0
            salida["resultados"].append({
                "texto_id": texto_id, "texto": texto, "position": pos,
                "token": r.get("token"), "explicacion": r["description"],
                "cosine_similarity": r.get("cosine_similarity"),
                "mse": r.get("mse"), "segundos": dt,
            })
            nuevas += 1
            _guardar(args.out, salida)

    segundos = [r["segundos"] for r in salida["resultados"]]
    media = sum(segundos) / len(segundos) if segundos else float("nan")
    salida["segundos_medios_explain"] = media
    _guardar(args.out, salida)
    print(f"\n{nuevas} llamadas nuevas a /explain ({len(segundos)} en total); "
          f"tiempo medio {media:.2f} s")
    print(f"Guardado en {args.out}")


def _guardar(path, salida):
    # Escritura atomica: una interrupcion no deja el JSON a medias.
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# comparar
# ---------------------------------------------------------------------------
def _cargar(paths):
    por_capa = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("etiqueta") != ETIQUETA:
            print(f"Aviso: {p} tiene etiqueta {d.get('etiqueta')!r}, se esperaba {ETIQUETA!r}")
        if d["layer"] in por_capa:
            sys.exit(f"Capa {d['layer']} repetida ({p})")
        por_capa[d["layer"]] = d
    return por_capa


def _cosenos(d):
    return {(r["texto_id"], r["position"]): r["cosine_similarity"]
            for r in d["resultados"] if r["cosine_similarity"] is not None}


def _victorias(a, b):
    """Fraccion de claves comunes donde a supera estrictamente a b (empate = no gana)."""
    comunes = a.keys() & b.keys()
    if not comunes:
        return None, 0
    return sum(1 for k in comunes if a[k] > b[k]) / len(comunes), len(comunes)


def cmd_comparar(args):
    por_capa = _cargar(args.archivos)
    capas = sorted(por_capa)
    cos = {c: _cosenos(por_capa[c]) for c in capas}
    strides = {c: por_capa[c]["stride"] for c in capas}
    if len(set(strides.values())) > 1:
        print(f"Aviso: strides distintos {strides}; se compara solo la interseccion.")

    # Las medias se calculan solo sobre las claves (texto, posicion) presentes en todas las capas.
    comunes = set.intersection(*(set(cos[c]) for c in capas)) if capas else set()
    print(f"Etiqueta {ETIQUETA}\n\nCoseno medio por capa (n comun={len(comunes)}):")
    medias = {}
    for c in capas:
        vals = [cos[c][k] for k in comunes]
        medias[c] = sum(vals) / len(vals) if vals else float("nan")
        print(f"  L{c}: {medias[c]:.4f}  (n={len(cos[c])}, "
              f"{por_capa[c]['segundos_medios_explain']:.2f} s/explain)")

    print("\nVictorias pareadas por (texto, posicion) entre capas vecinas:")
    tasa = {}
    for c in capas:
        for v in (c - 1, c + 1):
            if v in cos:
                tasa[(c, v)], n = _victorias(cos[c], cos[v])
                t = tasa[(c, v)]
                print(f"  L{c} > L{v}: {'n/a' if t is None else f'{t:.1%}'}  (n={n})")

    print("\nVeredicto:")
    if tuple(capas) == CAPAS:
        interiores, aviso_extremo = CAPAS_INTERIORES, "extremo: ampliar rango"
    elif tuple(capas) == CAPAS_AMPLIADAS:
        interiores = CAPAS_AMPLIADAS_INTERIORES
        aviso_extremo = "extremo: tendencia monótona, la métrica no localiza la capa"
    else:
        interiores = None
    if interiores is None:
        print(f"  no concluyente (hay {capas}, se requieren {list(CAPAS)} o {list(CAPAS_AMPLIADAS)})")
    else:
        mejor = max(capas, key=lambda c: medias[c])
        vecinas = [v for v in (mejor - 1, mejor + 1) if v in cos]
        if mejor not in interiores:
            print(f"  no concluyente (la capa de mayor coseno, L{mejor}, no es interior)")
            print(f"  {aviso_extremo}")
        elif all(tasa[(mejor, v)] is not None and tasa[(mejor, v)] >= UMBRAL_VICTORIAS for v in vecinas):
            print(f"  gana L{mejor}")
        else:
            print(f"  no concluyente (L{mejor} no supera a cada vecina en >= {UMBRAL_VICTORIAS:.0%})")

    print(f"\nExplicaciones de {ID_CONTROL} por capa (no intervienen en el veredicto):")
    for c in capas:
        print(f"  == L{c} ==")
        for r in por_capa[c]["resultados"]:
            if r["texto_id"].startswith(f"{ID_CONTROL}:"):
                cs = r["cosine_similarity"]
                print(f"  [{r['texto_id']} pos={r['position']} {r['token']!r} "
                      f"cos={'n/a' if cs is None else f'{cs:.4f}'}] {r['explicacion']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("correr", help="corre la bateria contra un servidor ya levantado")
    c.add_argument("--base-url", required=True)
    c.add_argument("--layer", type=int, required=True, choices=CAPAS_AMPLIADAS)
    c.add_argument("--out", required=True)
    c.add_argument("--stride", type=int, default=1, help="una de cada N posiciones (por defecto 1: todas)")
    c.set_defaults(func=cmd_correr)

    k = sub.add_parser("comparar", help="compara los JSON de varias capas y da el veredicto")
    k.add_argument("archivos", nargs="+")
    k.set_defaults(func=cmd_comparar)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
