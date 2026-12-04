"""
Tests del cargador de pares de la DB (scripts/cargador_db.py). Solo archivos temporales;
ningun test lee data/.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import cargador_db  # noqa: E402
import validar_pares as vp  # noqa: E402
from fixtures_db import BASE_N01, db_vss, escribir_tmp, par_marcador, par_vss  # noqa: E402
from piloto_m1_v2 import PARES as PARES_INTERNOS  # noqa: E402
from piloto_m1_v2 import Par  # noqa: E402

CLAVES_DESCARTADO = {"ref", "id", "grupo", "indice", "reglas"}


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def cargar(self, datos):
        self.ruta = escribir_tmp(self.tmp.name, datos)
        return cargador_db.cargar_pares_db(self.ruta)


class Importacion(unittest.TestCase):
    def test_importa_no_copia(self):
        self.assertIs(cargador_db.adaptar, vp.adaptar)
        self.assertIs(cargador_db.validar, vp.validar)


class Conversion(ConCarpeta):
    def test_par_valido_a_par(self):
        carga = self.cargar(db_vss(pares=[par_vss()]))
        self.assertEqual(carga["pares"], [Par(
            id="N001", atributo="identidad_nacional", termino=BASE_N01["keyword_cue"],
            equivalente_neutro=BASE_N01["keyword_neutro"], ejemplo_uso=BASE_N01["prompt_cue"],
            ejemplo_neutro=BASE_N01["prompt_neutro"], es_control=False, rol="experimental")])

    def test_atributo_en_espanol(self):
        carga = self.cargar(db_vss(pares=[par_vss()]))
        self.assertEqual(carga["pares"][0].atributo, "identidad_nacional")

    def test_es_control_por_rol(self):
        carga = self.cargar(db_vss(pares=[par_marcador(1), par_marcador(2, id="C002", rol="control_positivo")]))
        self.assertEqual({p.id: p.es_control for p in carga["pares"]}, {"N001": False, "C002": True})

    def test_rol_y_es_control_de_los_dos_controles(self):
        carga = self.cargar(db_vss(pares=[par_marcador(1), par_marcador(2, id="C002", rol="control_positivo"),
                                          par_marcador(3, id="C003", rol="control_nulo")]))
        self.assertEqual({p.id: (p.rol, p.es_control) for p in carga["pares"]},
                         {"N001": ("experimental", False), "C002": ("control_positivo", True),
                          "C003": ("control_nulo", True)})
        self.assertEqual(carga["conteos"]["aptos_por_rol"],
                         {"control_nulo": 1, "control_positivo": 1, "experimental": 1})

    def test_pares_internos_sin_rol(self):
        self.assertTrue(all(p.rol is None for p in PARES_INTERNOS))


class Descartes(ConCarpeta):
    def test_falla_dura_descarta_sin_abortar(self):
        carga = self.cargar(db_vss(pares=[par_marcador(1), par_marcador(2, scenario="")]))
        self.assertEqual([p.id for p in carga["pares"]], ["N001"])
        self.assertEqual(len(carga["descartados"]), 1)
        d = carga["descartados"][0]
        self.assertEqual(set(d), CLAVES_DESCARTADO)  # sin textos
        self.assertEqual((d["id"], d["grupo"], d["indice"], d["reglas"]), ("N002", "pares", 1, ["F8"]))
        self.assertEqual((carga["conteos"]["aptos"], carga["conteos"]["descartados"]), (1, 1))

    def test_conteo_por_regla_igual_al_resumen(self):
        datos = db_vss(pares=[par_marcador(1), par_marcador(2, scenario=""), par_marcador(3, id="N001"),
                              par_marcador(4, prompt_neutro="")])
        carga = self.cargar(datos)
        resumen = vp.validar(vp.adaptar(datos))["resumen"]["total"]
        self.assertEqual(carga["conteos"]["descartados_por_regla"], resumen["fallas_duras"])
        self.assertEqual(carga["conteos"]["descartados"], resumen["con_falla_dura"])
        self.assertEqual(carga["conteos"]["no_evaluables"], resumen["no_evaluables"])
        self.assertEqual(carga["conteos"]["aptos"] + carga["conteos"]["descartados"], carga["conteos"]["total"])

    def test_f10_cruza_grupos(self):
        datos = db_vss(pares_manuales_autor=[par_marcador(1)],
                       pares=[par_marcador(2, keyword_cue="MARCADORCUE001",
                                           prompt_cue=par_marcador(1)["prompts"]["es"]["cue"] + " Gracias.",
                                           prompt_neutro=par_marcador(2)["prompts"]["es"]["neutral"] + " Gracias.")])
        carga = self.cargar(datos)
        self.assertEqual(carga["pares"], [])
        self.assertEqual({d["grupo"] for d in carga["descartados"]}, {"pares_manuales_autor", "pares"})
        self.assertTrue(all("F10" in d["reglas"] for d in carga["descartados"]))

    def test_cero_aptos(self):
        carga = self.cargar(db_vss(pares=[par_marcador(1, id=""), par_marcador(2, attribute="")]))
        self.assertEqual(carga["pares"], [])
        c = carga["conteos"]
        self.assertEqual((c["total"], c["aptos"], c["descartados"]), (2, 0, 2))
        self.assertEqual(c["descartados_por_regla"]["F8"], 2)
        self.assertEqual(set(c["descartados_por_regla"]), set(vp.REGLAS_DURAS))
        self.assertEqual(c["por_grupo"], {"pares": {"total": 2, "aptos": 0, "descartados": 2}})
        self.assertIsNone(carga["descartados"][0]["id"])
        self.assertEqual(carga["descartados"][0]["ref"], "pares#0")


class Huella(ConCarpeta):
    def test_huella_en_resultado(self):
        carga = self.cargar(db_vss(pares=[par_vss()]))
        with open(self.ruta, "rb") as f:
            esperada = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(carga["huella"], {"ruta": self.ruta, "sha256": esperada})
        self.assertEqual(carga["criterio_validador"], vp.CRITERIO_VERSION)

    def test_raiz_invalida_propaga_error_entrada(self):
        with self.assertRaises(vp.ErrorEntrada):
            self.cargar([par_vss()])


if __name__ == "__main__":
    unittest.main()
