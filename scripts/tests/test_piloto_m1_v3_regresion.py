"""
Regresion del piloto M1 v3 sin opciones: resultados.json y progreso.jsonl, quitados los campos
de hora, duracion y ruta, deben dar la misma huella que en main (df08f26). Servicio falso, sin red.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from test_piloto_m1_v3_progreso import PAR, ConServicioFalso, leer_progreso  # noqa: E402

# Campos que cambian de una ejecucion a otra (hora, duracion, ruta de la carpeta temporal).
VOLATILES = {"t", "inicio", "fin", "duracion_s", "duracion_explain_s", "duracion_muestra_s", "resultados"}

# Calculadas con el piloto de main (df08f26), antes de los cambios del criterio v3.
HUELLA_RESULTADOS = "f9cc3b0d7b9bc374fa0f153fa929aba9fc8eb3dc69f886e7e59a2246a596e3ea"
HUELLA_PROGRESO = "41135d437586de729192eaa4e0a86d2ed2650c7d56e10b2bc6f21d09de0e307c"


def sin_volatiles(obj):
    if isinstance(obj, dict):
        return {k: sin_volatiles(v) for k, v in obj.items() if k not in VOLATILES}
    if isinstance(obj, list):
        return [sin_volatiles(v) for v in obj]
    return obj


def huella_normalizada(obj):
    texto = json.dumps(sin_volatiles(obj), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class SinOpcionesIgualAMain(ConServicioFalso):
    def setUp(self):
        super().setUp()
        self.correr("--corrida", "regresion", "--only", PAR.id)
        carpeta = self.carpeta("regresion")
        with open(os.path.join(carpeta, "resultados.json"), encoding="utf-8") as f:
            self.res = json.load(f)
        self.eventos = leer_progreso(os.path.join(carpeta, "progreso.jsonl"))

    def test_resultados_igual_a_main(self):
        self.assertEqual(huella_normalizada(self.res), HUELLA_RESULTADOS)

    def test_progreso_igual_a_main(self):
        self.assertEqual(huella_normalizada(self.eventos), HUELLA_PROGRESO)

    def test_sin_campos_del_criterio_v3(self):
        texto = json.dumps(self.res) + json.dumps(self.eventos)
        for campo in ("v3-2026-10-30", "semilla", "umbral_v3", "nulas", "perfil", "decision_m",
                      "agrupado", "longitud"):
            self.assertNotIn(campo, texto)


if __name__ == "__main__":
    unittest.main()
