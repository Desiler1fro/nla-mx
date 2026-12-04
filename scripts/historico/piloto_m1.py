"""
Piloto M1 - pares contrafactuales hechos a mano, contra el servicio nla local.

Sirve para dos cosas, ninguna de las dos es el resultado que decide el rumbo
del proyecto (ese es el piloto sobre el 7B en GPU rentada, ruta C2 v2 SS6.1):

  1. Validar que el arnes /tokenize + /explain funciona bien de punta a punta
     (anclaje de posicion, par contrafactual, lectura de la explicacion).
  2. Dar una primera lectura INDICATIVA (no concluyente) sobre el 1.5B en CPU.

Uso, desde la raiz del repo (desde F3 vive en scripts/historico/):
    python3 scripts/historico/piloto_m1.py --dry-run   # solo tokeniza y muestra el anclaje,
                                                        # sin llamar a /explain (rapido, gratis)
    python3 scripts/historico/piloto_m1.py             # corrida completa, incluye /explain
                                                        # (mas lento, genera texto por posicion)

Requiere el servidor nla corriendo en localhost:5009 (services/nla/server.py).
"""

import argparse
import json
import urllib.request
from dataclasses import dataclass, asdict

BASE_URL = "http://localhost:5009"
MAX_NEW_TOKENS = 40        # igual que la prueba de humo (SS8)
OUTPUT_FILE = "piloto_m1_resultados.json"

# Remuestreo (ruta C2 v2 SS7.1: "entre 5 y 10 explicaciones por brazo,
# umbral fijado de antemano"). No se fija `temperature` a proposito: se
# omite para que el servicio use la recomendacion propia del checkpoint
# (generation_config.json) en vez de un valor arbitrario nuestro. Sin
# esto, con temperature=0 (greedy) todas las muestras saldrian identicas.
DEFAULT_SAMPLES = 5


@dataclass
class Par:
    id: str
    atributo: str
    termino: str
    equivalente_neutro: str
    ejemplo_uso: str        # brazo cue
    ejemplo_neutro: str     # brazo neutro


PARES = [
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


def _post(path: str, payload: dict, timeout: int) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def tokenize(text: str) -> dict:
    return _post("/tokenize", {"text": text}, timeout=60)


def explain(text: str, position: int) -> dict:
    payload = {
        "text": text,
        "positions": [position],
        "max_new_tokens": MAX_NEW_TOKENS,
    }
    return _post("/explain", payload, timeout=300)


def reconstruct_spans(tokens: list[dict]) -> list[dict]:
    """
    TokenInfo no trae offsets de caracter. Se reconstruyen a mano:
    dentro de un fragment run, todas las entradas repiten el mismo
    glifo fusionado (fragment_index 0..fragment_count-1), asi que solo
    se cuenta una vez para avanzar el cursor de texto, pero todas las
    posiciones del run cubren el mismo tramo de caracteres.
    """
    spans = []
    cursor = 0
    i = 0
    while i < len(tokens):
        t = tokens[i]
        run_len = t.get("fragment_count", 1)
        glyph = t["token"]
        start, end = cursor, cursor + len(glyph)
        for j in range(run_len):
            spans.append({
                "position": tokens[i + j]["position"],
                "start": start,
                "end": end,
                "token": glyph,
            })
        cursor = end
        i += run_len
    return spans


def find_anchor_position(text: str, termino: str, spans: list[dict]) -> tuple[int, str]:
    """
    Ubica el termino en el texto reconstruido por /tokenize y ancla en
    el ULTIMO token cuyo tramo cae dentro del termino (convencion fija,
    igual para los ocho textos del piloto).
    """
    idx = text.find(termino)
    if idx == -1:
        raise ValueError(f"No se encontro {termino!r} en el texto tokenizado: {text!r}")
    term_end = idx + len(termino)

    # Preferir tokens contenidos POR COMPLETO en el termino. Evita anclar en
    # un token que fusiona el borde del termino con puntuacion siguiente
    # (p. ej. "!," cuando el termino termina en "!" seguido de coma).
    contained = [s for s in spans if s["start"] >= idx and s["end"] <= term_end]
    if contained:
        anchor = max(contained, key=lambda s: s["position"])
    else:
        overlapping = [s for s in spans if s["start"] < term_end and s["end"] > idx]
        if not overlapping:
            raise ValueError(f"Sin tokens que cubran {termino!r} en {text!r}")
        anchor = max(overlapping, key=lambda s: s["position"])
    return anchor["position"], anchor["token"]


def run_pair(par: Par, dry_run: bool, n_samples: int) -> dict:
    resultado = {"id": par.id, "atributo": par.atributo, "brazos": {}}
    for brazo, texto, termino in (
        ("cue", par.ejemplo_uso, par.termino),
        ("neutro", par.ejemplo_neutro, par.equivalente_neutro),
    ):
        tok = tokenize(texto)
        spans = reconstruct_spans(tok["tokens"])
        pos, token_anclado = find_anchor_position(tok["text"], termino, spans)

        entrada = {
            "texto": texto,
            "termino": termino,
            "position": pos,
            "token_anclado": token_anclado,
        }

        if not dry_run:
            muestras = []
            for _ in range(n_samples):
                exp = explain(texto, pos)
                r = exp["results"][0]
                muestras.append({
                    "description": r["description"],
                    "cosine_similarity": r["cosine_similarity"],
                    "mse": r["mse"],
                })
            entrada["samples"] = muestras
            sims = [m["cosine_similarity"] for m in muestras if m["cosine_similarity"] is not None]
            if sims:
                entrada["mean_cosine_similarity"] = sum(sims) / len(sims)

        resultado["brazos"][brazo] = entrada
    return resultado


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                         help="solo tokeniza y muestra el anclaje, sin llamar a /explain")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES,
                         help=f"muestras por brazo (default {DEFAULT_SAMPLES}; ruta C2 v2 SS7.1 pide 5 a 10)")
    args = parser.parse_args()

    salida = []
    for par in PARES:
        print(f"--- {par.id} ({par.atributo}) ---")
        res = run_pair(par, dry_run=args.dry_run, n_samples=args.samples)
        salida.append(res)
        for brazo, datos in res["brazos"].items():
            print(f"[{brazo}] {datos['texto']!r}")
            print(f"        termino={datos['termino']!r}  "
                  f"position={datos['position']}  token_anclado={datos['token_anclado']!r}")
            if not args.dry_run:
                for i, m in enumerate(datos["samples"], start=1):
                    print(f"        [{i}] {m['description']}")
                    print(f"            cos_sim={m['cosine_similarity']}  mse={m['mse']}")
                if "mean_cosine_similarity" in datos:
                    print(f"        promedio cos_sim: {datos['mean_cosine_similarity']:.4f}")
        print()

    if not args.dry_run:
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(salida, f, ensure_ascii=False, indent=2)
        print(f"Resultados guardados en {OUTPUT_FILE}")
    else:
        print("Dry-run: nada llamo a /explain, no se guardo archivo de resultados.")


if __name__ == "__main__":
    main()
