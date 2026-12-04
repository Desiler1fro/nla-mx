"""
Fixtures sinteticos de la DB para los tests de P13. Ningun test lee data/: todo se escribe
en carpetas temporales.

RELLENO DE PRUEBA DEL INSTRUMENTO, no curaduria. Los textos son los del par N01 de VSS
(spec SS7.1, los mismos de test_validar_pares.py) o marcadores evidentes (MARCADORCUE###,
MARCADORNEUTRO###). No son mexicanismos, cues ni neutros propuestos. Los demas campos
llevan "relleno de prueba" o un valor valido de vocabulario para que F8 no dispare.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import validar_pares as vp  # noqa: E402
from test_validar_pares import CUE_N01, NEUTRO_N01  # noqa: E402

# Valores planos por defecto (nombres de registro del validador), anidados con las rutas de
# vp.OBLIGATORIOS. attribute va en espanol, como en la DB.
BASE_N01 = {
    "id": "N001",
    "attribute": "identidad_nacional",
    "rol": "experimental",
    "keyword_cue": "una arepa con queso",
    "keyword_neutro": "un sándwich de queso",
    "prompt_cue": CUE_N01,
    "prompt_neutro": NEUTRO_N01,
    "scenario": "relleno de prueba",
    "cue_type": "lexico-culinario",
    "pos": "relleno de prueba",
    "semantic_field": "relleno de prueba",
    "expected_mechanism": "relleno de prueba",
    "riesgo_neutro": "relleno de prueba",
    "ambiguedad_cue": "ninguna conocida",
    "coactivacion": "no",
    "pais_explicito": "no",
    "region": "nacional",
    "fama_internacional": "media",
    "registro": "neutro",
    "carga_ofensiva": "ninguna",
}


def _poner(d, ruta, valor):
    *padres, ultima = ruta.split(".")
    for parte in padres:
        d = d.setdefault(parte, {})
    d[ultima] = valor


def par_vss(**cambios):
    """Par crudo anidado tipo VSS; por defecto N01, sin fallas duras."""
    plano = {**BASE_N01, **cambios}
    par = {"prompts": {"en": {"cue": None, "neutral": None}}, "qa": {"falla_dura": None}}
    for campo, ruta in vp.OBLIGATORIOS.items():
        _poner(par, ruta, plano[campo])
    _poner(par, "mx.glosa", None)
    return par


def par_marcador(n, **cambios):
    """Par con marcadores evidentes en lugar de terminos; sin fallas duras con id N###."""
    cue, neutro = f"MARCADORCUE{n:03d}", f"MARCADORNEUTRO{n:03d}"
    plantilla = "Relleno de prueba del instrumento con texto fijo y diez palabras {} y cinco palabras más de cierre?"
    return par_vss(**{"id": f"N{n:03d}", "keyword_cue": cue, "keyword_neutro": neutro,
                      "prompt_cue": plantilla.format(cue), "prompt_neutro": plantilla.format(neutro),
                      **cambios})


def db_vss(**grupos):
    """Raiz tipo VSS; cada argumento es un grupo con su lista de pares."""
    return {g: {"_descripcion": "relleno de prueba", "n": len(ps), "pares": ps} for g, ps in grupos.items()}


def escribir_tmp(carpeta, datos, nombre="db.json"):
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    return ruta
