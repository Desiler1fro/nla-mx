"""
Prueba T2: formato de entrada (texto plano frente a plantilla de chat) sobre ctrl-0001.

Para cada brazo de ctrl-0001 y cada formato ("text" y "messages" con un unico mensaje
user, esquema ChatMessageInput de server.py) se tokeniza con el mismo cuerpo que se
manda a /explain, se ancla el termino, y se piden 5 explicaciones en esa posicion sin
enviar temperatura (rige la recomendacion del checkpoint). En "messages" se verifica
con los metadatos de tramo de /tokenize que el ancla cae en el contenido del usuario;
si no, se aborta.

El servidor debe estar levantado con la capa 18; el script aborta si /health reporta
otra. El JSON se reescribe tras cada /explain y una corrida repetida reanuda donde quedo.

Uso:
    python3 prueba_t2_chat.py [--base-url http://localhost:5009]
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

# Importarlo no ejecuta el piloto (main esta protegido).
from piloto_m1_v2 import (BASE_URL, MAX_NEW_TOKENS, PARES, find_anchor, find_keywords,
                          reconstruct_spans)

ETIQUETA = "t2-v1-2026-09-30"
CAPA = 18
ID_PAR = "ctrl-0001"
MUESTRAS = 5
FORMATOS = ("text", "messages")
OUTPUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                           "experimentos", "t2", f"{ID_PAR}.json")


def cuerpo(formato, texto):
    if formato == "text":
        return {"text": texto}
    return {"messages": [{"role": "user", "content": texto}]}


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


def _guardar(path, salida):
    # Escritura atomica: una interrupcion no deja el JSON a medias.
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def anclar(base_url, formato, texto, termino):
    tok = _post(base_url, "/tokenize", cuerpo(formato, texto), timeout=60)
    spans = reconstruct_spans(tok["tokens"])
    anchor = find_anchor(tok["text"], termino, spans)
    pos = anchor["position"]
    info = next(t for t in tok["tokens"] if t["position"] == pos)
    tramo = {k: info.get(k) for k in ("role", "section", "message_index")}
    if formato == "messages" and tramo != {"role": "user", "section": "content", "message_index": 0}:
        sys.exit(f"Abortado: en formato messages el ancla de {termino!r} (posicion {pos}, "
                 f"{anchor['token']!r}) no cae en el contenido del usuario: {tramo}")
    return {"position": pos, "token_anclado": anchor["token"], "token_id": anchor["token_id"],
            "tramo": tramo, "texto_tokenizado": tok["text"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default=BASE_URL)
    args = ap.parse_args()
    base_url = args.base_url.rstrip("/")

    try:
        health = _get(base_url, "/health")
    except urllib.error.URLError as e:
        sys.exit(f"No se pudo consultar /health en {base_url}: {e}")
    if health.get("extraction_layer") != CAPA:
        sys.exit(f"Abortado: /health reporta extraction_layer={health.get('extraction_layer')!r}, "
                 f"se requiere {CAPA}.")

    par = next(p for p in PARES if p.id == ID_PAR)
    salida = {"etiqueta": ETIQUETA, "capa": CAPA, "par": ID_PAR, "muestras": MUESTRAS,
              "max_new_tokens": MAX_NEW_TOKENS, "temperatura": "no enviada", "brazos": {}}
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            previo = json.load(f)
        distintos = {k: (previo.get(k), v) for k, v in salida.items()
                     if k != "brazos" and previo.get(k) != v}
        if distintos:
            sys.exit(f"Abortado: {OUTPUT_FILE} ya existe con otra configuracion "
                     f"(guardado, pedido): {distintos}")
        salida["brazos"] = previo["brazos"]
        print(f"Reanudando {OUTPUT_FILE}")
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    print(f"Etiqueta {ETIQUETA}  capa={CAPA}  par={ID_PAR}  muestras={MUESTRAS}\n")
    for brazo, texto, termino in (("cue", par.ejemplo_uso, par.termino),
                                  ("neutro", par.ejemplo_neutro, par.equivalente_neutro)):
        for formato in FORMATOS:
            ancla = anclar(base_url, formato, texto, termino)
            entrada = salida["brazos"].setdefault(brazo, {}).setdefault(formato, {"muestras": []})
            if "position" in entrada and entrada["position"] != ancla["position"]:
                sys.exit(f"Abortado: el ancla de {brazo}/{formato} cambio de posicion "
                         f"({entrada['position']} guardada, {ancla['position']} ahora)")
            entrada.update({"texto": texto, "termino": termino, **ancla})
            while len(entrada["muestras"]) < MUESTRAS:
                r = _post(base_url, "/explain", {
                    **cuerpo(formato, texto), "positions": [ancla["position"]],
                    "max_new_tokens": MAX_NEW_TOKENS,
                }, timeout=300)
                res = r["results"][0]
                entrada["muestras"].append({
                    "explicacion": res["description"], "keywords": find_keywords(res["description"]),
                    "cosine_similarity": res.get("cosine_similarity"), "mse": res.get("mse"),
                    "token_id": res.get("token_id"), "sampling": r.get("sampling"),
                })
                _guardar(OUTPUT_FILE, salida)
            entrada["detecciones"] = sum(1 for m in entrada["muestras"] if m["keywords"])
            _guardar(OUTPUT_FILE, salida)

            print(f"[{brazo} / {formato}] termino={termino!r}  position={ancla['position']}  "
                  f"token_anclado={ancla['token_anclado']!r}  tramo={ancla['tramo']}")
            for i, m in enumerate(entrada["muestras"], 1):
                flag = f"  KW={m['keywords']}" if m["keywords"] else ""
                print(f"    [{i}] {m['explicacion']}{flag}")
            print(f"    detecciones: {entrada['detecciones']}/{MUESTRAS}\n")

    print(f"Guardado en {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
