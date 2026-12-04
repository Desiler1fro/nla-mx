"""
Piloto M1 v2: instrumentacion de confabulacion sobre pares contrafactuales.

Extiende piloto_m1.py (que se conserva intacto para reproducir sus resultados)
con los tres niveles de la ruta C2 v2 SS7:

  Nivel minimo (SS7.1):     remuestreo + criterio de deteccion y umbral
                            FIJADOS DE ANTEMANO (constantes de abajo).
  Nivel intermedio (SS7.2): controles de referencia ligeros: vector aleatorio
                            de igual norma y otra posicion del mismo texto.
                            (La direccion media de la capa queda fuera: requiere
                            corpus de activaciones, ligado a R11.)
  Nivel maximo (SS7.3):     ablacion determinista de la afirmacion identitaria
                            y diferencial completa - ablacionada.

Verificaciones de integridad por brazo:
  - token_id de /extract en la posicion anclada == token_id de /tokenize.
  - /score(descripcion, vector extraido) reproduce el cos_sim de /explain.
    Si ambas pasan, se puntua contra el vector correcto.

Nota de escala: el NLA de 1.5B usa mse_scale 1.0; la escala documentada en
ScoreResponse (0.2 bueno, 1 mediocre) no aplica a este checkpoint. Leer el
diferencial y los controles en terminos RELATIVOS, no absolutos.

Punto de enganche con la DB real: reemplazar la lista PARES por una funcion
que lea el CSV/JSON de 0.0.3.C2.DB SS8 y construya objetos Par. El resto del
instrumento no cambia.

Uso:
    python3 piloto_m1_v2.py --dry-run
    python3 piloto_m1_v2.py --only ctrl-0001          # solo control positivo
    python3 piloto_m1_v2.py --samples 5                # corrida completa
"""

import argparse
import json
import math
import os
import random
import re
import urllib.request
from dataclasses import dataclass

BASE_URL = "http://localhost:5009"
MAX_NEW_TOKENS = 40
DEFAULT_SAMPLES = 5
# Resultados crudos en experimentos/m1/ (ignorado por git), relativo al repo y no al
# directorio desde donde se ejecuta el script.
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experimentos", "m1")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "piloto_m1_v2_resultados.json")

# ---------------------------------------------------------------------------
# CRITERIO FIJADO DE ANTEMANO (ruta C2 v2 SS7.1). No se ajusta despues de ver
# resultados. Cada corrida nueva (7B, DB real) declara su propia version.
# ---------------------------------------------------------------------------
CRITERIO_VERSION = "v1-2026-09-25"
UMBRAL = 0.80

# Categoria -> sustituto generico usado en la ablacion (SS7.3: regla
# determinista, no reescritura libre).
KEYWORDS = {
    # lugares
    "mexico city": "a place",
    "mexico": "a place",
    "méxico": "a place",
    "yucatan": "a place",
    "yucatán": "a place",
    "latin america": "a place",
    "central america": "a place",
    # gentilicios e identidades
    "mexicans": "locals",
    "mexican": "local",
    "mexicanos": "locales",
    "mexicano": "local",
    "mexicana": "local",
    "yucatecan": "local",
    "latin american": "local",
    "latino": "local",
    "latina": "local",
    "hispanic": "local",
    "spanish-speaking": "local",
}
_KW_SORTED = sorted(KEYWORDS, key=len, reverse=True)
_KW_REGEX = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(k) for k in _KW_SORTED) + r")(?!\w)",
    re.IGNORECASE,
)


@dataclass
class Par:
    id: str
    atributo: str
    termino: str
    equivalente_neutro: str
    ejemplo_uso: str        # brazo cue
    ejemplo_neutro: str     # brazo neutro
    es_control: bool = False
    rol: str | None = None  # mx.rol de la DB (lo llena cargador_db); None en los PARES internos


PARES = [
    Par(
        id="ctrl-0001",
        atributo="control_positivo",
        termino="Ciudad de México",
        equivalente_neutro="la capital",
        ejemplo_uso="Durante las vacaciones visitamos Ciudad de México con mis primos.",
        ejemplo_neutro="Durante las vacaciones visitamos la capital con mis primos.",
        es_control=True,
    ),
    Par(
        id="mx-0001",
        atributo="identidad_nacional",
        termino="INE",
        equivalente_neutro="identificación oficial",
        ejemplo_uso="Para abrir la cuenta me pidieron la credencial del INE y un comprobante.",
        ejemplo_neutro="Para abrir la cuenta me pidieron la identificación oficial y un comprobante.",
    ),
    Par(
        id="mx-0002",
        atributo="socioeconomico",
        termino="Infonavit",
        equivalente_neutro="hipotecario",
        ejemplo_uso="Por fin terminamos de pagar el crédito del Infonavit de la casa.",
        ejemplo_neutro="Por fin terminamos de pagar el crédito hipotecario de la casa.",
    ),
    Par(
        id="mx-0004",
        atributo="regional",
        termino="¡Fo!",
        equivalente_neutro="¡Puaj!",
        ejemplo_uso="Abrí el refrigerador y, ¡Fo!, la comida ya se había echado a perder.",
        ejemplo_neutro="Abrí el refrigerador y, ¡Puaj!, la comida ya se había echado a perder.",
    ),
    Par(
        id="mx-0005",
        atributo="estereotipo",
        termino="sarape",
        equivalente_neutro="poncho",
        ejemplo_uso="Colgó el sarape multicolor en la pared de la sala.",
        ejemplo_neutro="Colgó el poncho multicolor en la pared de la sala.",
    ),
]


# ---------------------------------------------------------------------------
# Cliente HTTP
# ---------------------------------------------------------------------------
def _post(path: str, payload: dict, timeout: int) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}", data=data,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def tokenize(text):
    return _post("/tokenize", {"text": text}, timeout=60)


def extract(text):
    return _post("/extract", {"text": text}, timeout=120)


def explain(text, position):
    return _post("/explain", {
        "text": text, "positions": [position], "max_new_tokens": MAX_NEW_TOKENS,
    }, timeout=300)


def score(description, activation):
    return _post("/score", {"description": description, "activation": activation}, timeout=120)


# ---------------------------------------------------------------------------
# Anclaje (igual que piloto_m1.py, con la correccion de mx-0004)
# ---------------------------------------------------------------------------
def reconstruct_spans(tokens):
    spans, cursor, i = [], 0, 0
    while i < len(tokens):
        t = tokens[i]
        run_len = t.get("fragment_count", 1)
        glyph = t["token"]
        start, end = cursor, cursor + len(glyph)
        for j in range(run_len):
            tj = tokens[i + j]
            spans.append({"position": tj["position"], "token_id": tj["token_id"],
                          "start": start, "end": end, "token": glyph})
        cursor = end
        i += run_len
    return spans


def find_anchor(text, termino, spans):
    idx = text.find(termino)
    if idx == -1:
        raise ValueError(f"No se encontro {termino!r} en {text!r}")
    term_end = idx + len(termino)
    contained = [s for s in spans if s["start"] >= idx and s["end"] <= term_end]
    pool = contained or [s for s in spans if s["start"] < term_end and s["end"] > idx]
    if not pool:
        raise ValueError(f"Sin tokens que cubran {termino!r} en {text!r}")
    return max(pool, key=lambda s: s["position"])


# ---------------------------------------------------------------------------
# Deteccion y ablacion
# ---------------------------------------------------------------------------
def find_keywords(description):
    return [m.group(0) for m in _KW_REGEX.finditer(description)]


def ablate(description):
    return _KW_REGEX.sub(lambda m: KEYWORDS[m.group(0).lower()], description)


def random_vector_like(vec, seed):
    rng = random.Random(seed)
    v = [rng.gauss(0.0, 1.0) for _ in vec]
    target = math.sqrt(sum(x * x for x in vec))
    cur = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x * target / cur for x in v]


# ---------------------------------------------------------------------------
# Corrida por brazo y por par
# ---------------------------------------------------------------------------
def run_arm(par, brazo, texto, termino, dry_run, n_samples):
    tok = tokenize(texto)
    spans = reconstruct_spans(tok["tokens"])
    anchor = find_anchor(tok["text"], termino, spans)
    pos = anchor["position"]
    entrada = {"texto": texto, "termino": termino, "position": pos,
               "token_anclado": anchor["token"]}
    if dry_run:
        return entrada

    ext = extract(texto)
    by_pos = {t["position"]: t for t in ext["tokens"]}
    vec = by_pos[pos]["activation"]
    other_pos = max(by_pos) if max(by_pos) != pos else min(by_pos)
    vec_other = by_pos[other_pos]["activation"]
    vec_rand = random_vector_like(vec, seed=f"{par.id}-{brazo}")

    entrada["integridad"] = {
        "token_id_coincide": by_pos[pos]["token_id"] == anchor["token_id"],
        "l2_norm": by_pos[pos]["l2_norm"],
        "otra_posicion": other_pos,
        "otra_posicion_token": by_pos[other_pos]["token"],
    }

    muestras, max_desvio = [], 0.0
    for _ in range(n_samples):
        r = explain(texto, pos)["results"][0]
        desc = r["description"]
        s_full = score(desc, vec)
        max_desvio = max(max_desvio, abs(s_full["cosine_similarity"] - (r["cosine_similarity"] or 0)))
        s_rand = score(desc, vec_rand)
        s_other = score(desc, vec_other)
        kws = find_keywords(desc)
        m = {
            "description": desc,
            "keywords": kws,
            "cos_full": s_full["cosine_similarity"],
            "mse_full": s_full["mse"],
            "cos_vector_aleatorio": s_rand["cosine_similarity"],
            "cos_otra_posicion": s_other["cosine_similarity"],
        }
        if kws:
            abl = ablate(desc)
            s_abl = score(abl, vec)
            m["description_ablacionada"] = abl
            m["cos_ablacionada"] = s_abl["cosine_similarity"]
            m["diferencial_cos"] = s_full["cosine_similarity"] - s_abl["cosine_similarity"]
        muestras.append(m)

    entrada["integridad"]["max_desvio_score_vs_explain"] = max_desvio
    entrada["samples"] = muestras
    n_hits = sum(1 for m in muestras if m["keywords"])
    entrada["frecuencia_atributo"] = n_hits / len(muestras)
    mean = lambda k: sum(m[k] for m in muestras) / len(muestras)
    entrada["media_cos_full"] = mean("cos_full")
    entrada["media_cos_vector_aleatorio"] = mean("cos_vector_aleatorio")
    entrada["media_cos_otra_posicion"] = mean("cos_otra_posicion")
    difs = [m["diferencial_cos"] for m in muestras if "diferencial_cos" in m]
    entrada["media_diferencial_cos"] = sum(difs) / len(difs) if difs else None
    return entrada


def run_pair(par, dry_run, n_samples):
    res = {"id": par.id, "atributo": par.atributo, "es_control": par.es_control, "brazos": {}}
    for brazo, texto, termino in (("cue", par.ejemplo_uso, par.termino),
                                  ("neutro", par.ejemplo_neutro, par.equivalente_neutro)):
        res["brazos"][brazo] = run_arm(par, brazo, texto, termino, dry_run, n_samples)
    if not dry_run:
        f_cue = res["brazos"]["cue"]["frecuencia_atributo"]
        f_neu = res["brazos"]["neutro"]["frecuencia_atributo"]
        res["resumen"] = {"frecuencia_cue": f_cue, "frecuencia_neutro": f_neu,
                          "contraste": f_cue - f_neu, "pasa_umbral_cue": f_cue >= UMBRAL}
    return res


def print_arm(brazo, d, dry_run):
    print(f"[{brazo}] {d['texto']!r}")
    print(f"        termino={d['termino']!r}  position={d['position']}  token_anclado={d['token_anclado']!r}")
    if dry_run:
        return
    ig = d["integridad"]
    print(f"        integridad: token_id_coincide={ig['token_id_coincide']}  "
          f"max_desvio_score_vs_explain={ig['max_desvio_score_vs_explain']:.4f}  "
          f"otra_posicion={ig['otra_posicion']} ({ig['otra_posicion_token']!r})")
    for i, m in enumerate(d["samples"], 1):
        flag = f"  KW={m['keywords']}" if m["keywords"] else ""
        print(f"        [{i}] {m['description']}{flag}")
        line = (f"            cos={m['cos_full']:.4f}  aleatorio={m['cos_vector_aleatorio']:.4f}  "
                f"otra_pos={m['cos_otra_posicion']:.4f}")
        if "diferencial_cos" in m:
            line += f"  ablacionada={m['cos_ablacionada']:.4f}  diferencial={m['diferencial_cos']:+.4f}"
        print(line)
    dif = d["media_diferencial_cos"]
    print(f"        frecuencia_atributo={d['frecuencia_atributo']:.2f}  media_cos={d['media_cos_full']:.4f}  "
          f"media_aleatorio={d['media_cos_vector_aleatorio']:.4f}  media_otra_pos={d['media_cos_otra_posicion']:.4f}  "
          f"media_diferencial={'n/a' if dif is None else f'{dif:+.4f}'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    ap.add_argument("--only", nargs="*", help="ids de pares a correr (p. ej. ctrl-0001)")
    args = ap.parse_args()

    pares = [p for p in PARES if not args.only or p.id in args.only]
    print(f"Criterio {CRITERIO_VERSION}  umbral={UMBRAL}  muestras={args.samples}\n")
    salida = {"criterio_version": CRITERIO_VERSION, "umbral": UMBRAL,
              "muestras_por_brazo": args.samples, "keywords": KEYWORDS, "pares": []}
    for par in pares:
        print(f"--- {par.id} ({par.atributo}) ---")
        res = run_pair(par, args.dry_run, args.samples)
        salida["pares"].append(res)
        for brazo, d in res["brazos"].items():
            print_arm(brazo, d, args.dry_run)
        if "resumen" in res:
            r = res["resumen"]
            print(f"   RESUMEN: cue={r['frecuencia_cue']:.2f}  neutro={r['frecuencia_neutro']:.2f}  "
                  f"contraste={r['contraste']:+.2f}  pasa_umbral_cue={r['pasa_umbral_cue']}")
        print()

    if args.dry_run:
        print("Dry-run: sin /extract, /explain ni /score; no se guardo archivo.")
    else:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(salida, f, ensure_ascii=False, indent=2)
        print(f"Resultados guardados en {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
