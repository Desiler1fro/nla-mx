"""
Servicio falso para las pruebas del criterio v3-2026-10-30. A diferencia de
test_piloto_m1_v3_progreso.tokenizar (token_id = 1000 + posicion), aqui el token_id depende del
texto del token y la activacion de cada posicion depende de todo el prefijo (como en un modelo
causal): dos brazos dan activaciones identicas justo antes del primer token distinto.
"""

import json
import re
import zlib

from test_piloto_m1_v3_progreso import SCORE, USER, Respuesta

CABECERA = ("<|im_start|>", "user", "\n")
PIE = ("<|im_end|>", "\n", "<|im_start|>", "assistant", "\n")


def id_token(texto):
    return 1000 + zlib.crc32(texto.encode("utf-8")) % 90000


def tokenizar_v3(contenido):
    partes = [(t, False) for t in CABECERA] + [(p, True) for p in re.findall(r"\s*\S+", contenido)] + \
             [(t, False) for t in PIE]
    toks = []
    for i, (texto, en_tramo) in enumerate(partes):
        meta = USER if en_tramo else {"role": "user", "section": "header", "message_index": 0}
        toks.append({"token": texto, "token_id": id_token(texto), "position": i, "fragment_index": 0,
                     "fragment_count": 1, **meta})
    return {"text": "".join(t["token"] for t in toks), "tokens": toks}


def activacion(ids, p):
    """Vector de 4 componentes que depende de los token_id de 0 a p."""
    h = zlib.crc32(json.dumps(ids[:p + 1]).encode("utf-8"))
    return [((h >> s) % 1000) / 100.0 + 0.5 for s in (0, 8, 16, 24)]


def l2(vector):
    return sum(x * x for x in vector) ** 0.5


class ServicioV3:
    """Servicio falso con contadores. perturbar: {(brazo_contiene, posicion, ruta): delta}
    suma delta a l2_norm (y a la activacion en /extract) cuando el contenido contiene la cadena.
    En /explain, perturbar_llamada(n_llamada, posicion) -> delta para simular deriva."""

    def __init__(self, detectar_en=("Mexico",), perturbar=None, perturbar_llamada=None):
        self.detectar_en = detectar_en
        self.perturbar = perturbar or {}
        self.perturbar_llamada = perturbar_llamada
        self.llamadas = {"/tokenize": 0, "/extract": 0, "/explain": 0, "/score": 0}
        self.posiciones_explain = []

    def _delta(self, contenido, p, ruta):
        return sum(d for (cadena, pos, r), d in self.perturbar.items()
                   if r == ruta and pos == p and cadena in contenido)

    def post(self, base_url, path, payload, timeout):
        self.llamadas[path] = self.llamadas.get(path, 0) + 1
        if path == "/tokenize":
            if "messages" in payload:
                return tokenizar_v3(payload["messages"][0]["content"])
            return {"tokens": [{}] * len(payload["text"].split())}
        if path == "/extract":
            contenido = payload["messages"][0]["content"]
            toks = tokenizar_v3(contenido)["tokens"]
            ids = [t["token_id"] for t in toks]
            salida = []
            for t in toks:
                vec = activacion(ids, t["position"])
                d = self._delta(contenido, t["position"], "/extract")
                if d:
                    vec = [vec[0] + d] + vec[1:]
                salida.append({"position": t["position"], "token_id": t["token_id"], "activation": vec,
                               "l2_norm": l2(vec)})
            return {"layer_index": 18, "tokens": salida}
        if path == "/score":
            return dict(SCORE)
        raise AssertionError(f"ruta inesperada {path}")

    def descripcion(self, contenido, p):
        if any(c in contenido for c in self.detectar_en) and p % 2:
            return f"Habla de Mexico, posicion {p}"
        return f"Texto general {p}"

    def urlopen(self, req, timeout=None):
        assert req.full_url.endswith("/explain"), req.full_url
        n = self.llamadas["/explain"]
        self.llamadas["/explain"] += 1
        cuerpo = json.loads(req.data.decode("utf-8"))
        contenido = cuerpo["messages"][0]["content"]
        self.posiciones_explain.append(list(cuerpo["positions"]))
        toks = tokenizar_v3(contenido)["tokens"]
        ids = [t["token_id"] for t in toks]
        lineas = [json.dumps({"layer_index": 18, "total": len(cuerpo["positions"]), "prompt_length": len(toks),
                              "sampling": {"temperature": cuerpo["temperature"]}})]
        for p in cuerpo["positions"]:
            final = self.descripcion(contenido, p)
            crudo = final + "<|im_end|>"
            norma = l2(activacion(ids, p)) + self._delta(contenido, p, "/explain")
            if self.perturbar_llamada is not None:
                norma += self.perturbar_llamada(n, p)
            lineas += [json.dumps({"position": p, "text": crudo[:5], "done": False}),
                       json.dumps({"position": p, "text": crudo, "done": False}),
                       json.dumps({"position": p, "token": toks[p]["token"], "token_id": ids[p], "l2_norm": norma,
                                   "description": final, "cosine_similarity": 0.6, "mse": 0.2})]
        return Respuesta([f"data: {x}\n".encode("utf-8") for x in lineas] + [b"data: [DONE]\n"])


# Tabla del anclaje sintetica de 8 pares para medicion_m_v3 (ctrl-v7-7b): solo ids y posiciones,
# sin textos de la DB. Los ids imitan la forma de la entrega v7; el orden es el de su archivo.
PARES_ORDEN_8 = ("C196", "C198", "C107", "C108", "C109", "C110", "C111", "C112")
POSITIVOS_8 = ("C109", "C110", "C111", "C112")


def brazo_sintetico_8():
    """nueve [3, 10..17]; nulas lb 10 y g3 3 (dentro de las nueve); perfil 11..30."""
    return {"nueve": [3, 10, 11, 12, 13, 14, 15, 16, 17],
            "nulas": [{"clase": "nula_lb", "posicion": 10}, {"clase": "nula_g3", "posicion": 3}],
            "perfil": {"posiciones": list(range(11, 31))}}


def tabla_anclaje_8(ids=PARES_ORDEN_8, pares_orden=None):
    """Candidatas 4..9: con m = 4 las extra son [4, 6, 7, 9] y la base es de 13 posiciones."""
    tabla = {"pares": {i: {"control_positivo": i in POSITIVOS_8, "candidatas": [4, 5, 6, 7, 8, 9],
                           "brazos": {"cue": brazo_sintetico_8(), "neutro": brazo_sintetico_8()}} for i in ids},
             "pares_orden": list(ids if pares_orden is None else pares_orden)}
    return tabla
