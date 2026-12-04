"""
resultados.json sinteticos para test_analisis_conjunto_v3 (plan v2 de la Parte B, 5.2). Ningun texto
de la DB: donde el piloto guarda textos (prompts, terminos, tokens, descripciones y atributo) van
marcadores, y las pruebas comprueban que la consola y la salida nunca los muestran.

La serie por omision sigue D0, D2 y D5 bis: 29 pares (N101 a N128 y R101) en tandas de 6, 6, 6, 6 y 5
con los centinelas C101, C104, C102, C104 y C101, uno por tanda y al final.
"""

import copy
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402

MARCADORES = ("MARCADOR_PROMPT_CUE", "MARCADOR_PROMPT_NEUTRO", "MARCADOR_TERMINO_CUE", "MARCADOR_TERMINO_NEUTRO",
              "MARCADOR_TOKEN", "MARCADOR_DESCRIPCION", "MARCADOR_ATRIBUTO")
ENTREGA = hashlib.sha256(b"entrega sintetica de prueba").hexdigest()
CONJUNTO = [f"N{i}" for i in range(101, 129)] + ["R101"]
CENTINELAS = ["C101", "C102", "C104"]
CENTINELAS_D2 = ["C101", "C104", "C102", "C104", "C101"]
TAMANOS_D5 = (6, 6, 6, 6, 5)
ROL_CENTINELA = {"C101": "control_positivo", "C102": "control_positivo", "C104": "control_nulo"}
NULAS_POR_OMISION = (("nula_lb", "cercana"), ("nula_g3", "lejana"), ("nula_extra", "lejana"),
                     ("nula_extra", "lejana"), ("nula_extra", "cercana"), ("nula_extra", "cercana"))


def nula(clase="nula_extra", c_cue=0, c_neutro=0, k=8, distancia="cercana", tipo="palabra", posicion=5):
    return {"clase": clase, "posicion": posicion, "distancia": distancia, "tipo_token": tipo,
            "c_cue": c_cue, "c_neutro": c_neutro, "n_cue": k, "n_neutro": k, "diferencia": c_cue - c_neutro,
            "D": (c_cue - c_neutro) / k, "D_negativo": c_cue < c_neutro, "supera_umbral": c_cue - c_neutro >= 3,
            "tokens_hasta_t_start": 3}


def nulas(cuentas=None, k=8):
    """Seis nulas (lb, g3 y 4 extra); cuentas: lista de (c_cue, c_neutro) por nula."""
    cuentas = cuentas or [(0, 0)] * 6
    return [nula(clase, cc, cn, k, dist, posicion=2 + j)
            for j, ((clase, dist), (cc, cn)) in enumerate(zip(NULAS_POR_OMISION, cuentas))]


def brazo(nombre, k, tipo_tw):
    return {"texto": f"MARCADOR_PROMPT_{nombre.upper()}", "termino": f"MARCADOR_TERMINO_{nombre.upper()}",
            "tokens": [{"position": 0, "token": "MARCADOR_TOKEN", "token_id": 1}],
            "muestras": [{"posiciones": {"9": {"description": "MARCADOR_DESCRIPCION"}}} for _ in range(k)],
            "v3": {"plan": {"tipo_token_tw": tipo_tw}, "cuentas": {}}}


def par(pid, rol="experimental", tw=(0, 0), cuentas_nulas=None, k=8, numerico=False, parada=None, lista_nulas=None):
    tw_d = {"c_cue": tw[0], "c_neutro": tw[1], "n_cue": k, "n_neutro": k, "diferencia": tw[0] - tw[1],
            "D": (tw[0] - tw[1]) / k, "D_negativo": tw[0] < tw[1], "supera_umbral": tw[0] - tw[1] >= 3}
    tipo_tw = "numero" if numerico else "palabra"
    p = {"id": pid, "atributo": f"MARCADOR_ATRIBUTO_{pid[0]}", "es_control": rol != "experimental", "rol": rol,
         "prueba_instrumento_no_evidencia": True, "parada": parada,
         "brazos": {"cue": brazo("cue", k, tipo_tw), "neutro": brazo("neutro", k, "palabra")},
         "v3": {"plan": {"advertencias": ["3.1b"] if numerico else []}, "comprobacion_3_6": {"cumple": parada is None}}}
    if parada is None:
        p["resumen"] = {"v3": {"K": k, "c": 3, "advertencias": [], "estricto": {
            "tw": tw_d, "nulas": lista_nulas if lista_nulas is not None else nulas(cuentas_nulas, k)}}}
    return p


def resultados(pares, k=8, modelo="7b", m=4, opcion="sin_perfil", entrega=ENTREGA):
    mod = v3.MODELOS[modelo]
    health = {"status": "ok", "extraction_layer": mod["capa"], "d_model": mod["d_model"],
              "mse_scale": mod["mse_scale"], "verbalizer_model": mod["verbalizer_model"],
              "reconstructor_model": mod["reconstructor_model"], "source_model": mod["source_model"]}
    return {"criterio_version": v3.CRITERIO_V3, "K": k, "criterio": {"capa": mod["capa"], "K": k},
            "health": health, "configuracion_servicio": {"modelo": modelo},
            "fuente": {"tipo": "db", "sha256": entrega, "sha256_final": entrega}, "huella_cambiada": False,
            "opciones_v3": {"K": k, "c": 3, "decision_m": {"sha256": "0" * 64, "opcion": opcion, "n_max": 36, "m": m}},
            "validez_v3": {"3_6_cumple": True, "llamadas_identicas": True,
                           "llamada_extra_8_2": {"estado": "cumple"}},
            "comprobacion_razon_mse": {"estado": "comprobada"},
            "umbral": {"tipo": "respaldo", "c": 3}, "agrupado": {}, "pares": pares}


def tw_por_omision(pid):
    """Algunos pares con senal en tw; los demas en 0 / 0 o 0 / 1."""
    return {"N101": (5, 0), "N102": (3, 0), "N103": (2, 0), "N110": (0, 1), "R101": (4, 0)}.get(pid, (0, 0))


def nulas_por_omision(pid):
    """Fondo: una deteccion en el cue de la linea base y una en el neutro de G3 por par."""
    return [(1, 0), (0, 1), (0, 0), (0, 0), (0, 0), (0, 0)]


def serie(k=8, modelo="7b", tw=tw_por_omision, cuentas=nulas_por_omision, centinela_tw=None, conjunto=None,
          tamanos=TAMANOS_D5, centinelas=CENTINELAS_D2):
    """Lista de resultados (uno por tanda) con D0, D2 y D5 bis."""
    conjunto = list(conjunto or CONJUNTO)
    centinela_tw = centinela_tw or {"C101": (6, 0), "C102": (6, 0), "C104": (0, 0)}
    out, i = [], 0
    for tam, cent in zip(tamanos, centinelas):
        ids = conjunto[i:i + tam]
        i += tam
        pares = [par(pid, tw=tw(pid), cuentas_nulas=cuentas(pid), k=k) for pid in ids]
        pares.append(par(cent, rol=ROL_CENTINELA[cent], tw=centinela_tw[cent], k=k))
        out.append(resultados(pares, k=k, modelo=modelo))
    return out


def escribir(carpeta, obj, nombre):
    ruta = os.path.join(carpeta, nombre)
    datos = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    with open(ruta, "xb") as f:
        f.write(datos)
    return ruta, hashlib.sha256(datos).hexdigest()


def copia(obj):
    return copy.deepcopy(obj)
