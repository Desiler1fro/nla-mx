"""
Tests del archivo de decision de M (plan 5.7), de las opciones del perfil (3.8) y del resumen
agrupado por campos (P34, criterio 10.3) del piloto M1 v3. Sin servicio.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import hashlib
import json
import os
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402
from piloto_m1_v2 import Par  # noqa: E402


def escribir_decision(carpeta, contenido, nombre="decision.json"):
    """Escribe el archivo y devuelve (ruta, sha256)."""
    ruta = os.path.join(carpeta, nombre)
    datos = contenido if isinstance(contenido, bytes) else json.dumps(contenido).encode("utf-8")
    with open(ruta, "wb") as f:
        f.write(datos)
    return ruta, hashlib.sha256(datos).hexdigest()


class ArchivoDecision(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def leer(self, contenido):
        return v3.leer_decision_m(*escribir_decision(self.tmp.name, contenido))

    def rechaza(self, contenido, fragmento):
        with self.assertRaises(ValueError) as cm:
            self.leer(contenido)
        self.assertIn(fragmento, str(cm.exception))

    def test_valido_se_registra_con_contenido_y_huella(self):
        contenido = {"opcion": "C", "n_max": 36, "m": 4, "tiempos_s": {"9": 97.6}, "frase_sha256": "ab" * 32}
        ruta, h = escribir_decision(self.tmp.name, contenido)
        d = v3.leer_decision_m(ruta, h.upper())
        self.assertEqual((d["opcion"], d["n_max"], d["m"], d["sha256"]), ("C", 36, 4, h))
        self.assertEqual(d["contenido"], contenido)

    def test_huella_distinta_o_mal_formada(self):
        ruta, h = escribir_decision(self.tmp.name, {"opcion": "C", "n_max": 36, "m": 4})
        with self.assertRaisesRegex(ValueError, "huella"):
            v3.leer_decision_m(ruta, "0" * 64)
        for mala in ("", "abc", h[:-1], h + "0", "g" * 64):
            with self.subTest(mala=mala):
                with self.assertRaisesRegex(ValueError, "64 caracteres"):
                    v3.leer_decision_m(ruta, mala)

    def test_esquema(self):
        self.rechaza(b"{no es json", "no es JSON")
        self.rechaza([1, 2], "objeto JSON")
        self.rechaza({"opcion": "C", "n_max": 36}, "faltan campos")
        self.rechaza({"opcion": "D", "n_max": 36, "m": 4}, "opcion")
        for n_max in (10, 0, "36", 36.0, True):
            with self.subTest(n_max=n_max):
                self.rechaza({"opcion": "C", "n_max": n_max, "m": 4}, "n_max")
        for m in (-1, 1.5, "4", None, True):
            with self.subTest(m=m):
                self.rechaza({"opcion": "C", "n_max": 36, "m": m}, "m=")

    def test_9_mas_m_no_cabe_en_n_max(self):
        self.rechaza({"opcion": "sin_perfil", "n_max": 9, "m": 1}, "9 + m = 10 > n_max = 9")
        self.rechaza({"opcion": "C", "n_max": 18, "m": 10}, "9 + m = 19 > n_max = 18")
        self.assertEqual(self.leer({"opcion": "C", "n_max": 18, "m": 9})["m"], 9)

    def test_sin_perfil(self):
        d = self.leer({"opcion": "sin_perfil", "n_max": 9, "m": 0})
        self.assertEqual((d["opcion"], d["n_max"], d["m"]), ("sin_perfil", 9, 0))
        self.rechaza({"opcion": "C", "n_max": 9, "m": 0}, "sin_perfil")
        self.assertEqual(self.leer({"opcion": "sin_perfil", "n_max": 27, "m": 4})["opcion"], "sin_perfil")


class OpcionesPerfil(unittest.TestCase):
    POS = Par(id="C101", atributo="x", termino="a", equivalente_neutro="b", ejemplo_uso="a", ejemplo_neutro="b",
              rol="control_positivo")
    NUL = Par(id="C103", atributo="x", termino="a", equivalente_neutro="b", ejemplo_uso="a", ejemplo_neutro="b",
              rol="control_nulo")
    NUL2 = Par(id="C104", atributo="x", termino="a", equivalente_neutro="b", ejemplo_uso="a", ejemplo_neutro="b",
               rol="control_nulo")

    def test_a_b_c_y_sin_perfil(self):
        self.assertEqual([v3.perfil_aplica(p, "A") for p in (self.POS, self.NUL, self.NUL2)], [True, False, False])
        self.assertEqual([v3.perfil_aplica(p, "B", ["C103"]) for p in (self.POS, self.NUL, self.NUL2)],
                         [True, True, False])
        self.assertEqual([v3.perfil_aplica(p, "C") for p in (self.POS, self.NUL, self.NUL2)], [True, True, True])
        self.assertEqual([v3.perfil_aplica(p, "sin_perfil", ["C103"]) for p in (self.POS, self.NUL)], [False, False])

    def test_b_sin_ids_fijos_en_el_codigo(self):
        self.assertFalse(v3.perfil_aplica(self.NUL, "B", []))
        self.assertTrue(v3.perfil_aplica(self.NUL2, "B", ["C104"]))


def res(id_, sup_est=False, sup_amp=False, parada=False):
    if parada:
        return {"id": id_, "parada": "3.6", "resumen": {}}
    return {"id": id_, "resumen": {"v3": {"estricto": {"tw": {"supera_umbral": sup_est}},
                                          "amplio": {"tw": {"supera_umbral": sup_amp}}}}}


class AgruparP34(unittest.TestCase):
    def par(self, id_, **campos):
        return types.SimpleNamespace(id=id_, **campos)

    def test_por_rol(self):
        pares = [self.par("C101", rol="control_positivo"), self.par("C104", rol="control_nulo"),
                 self.par("C102", rol="control_positivo")]
        resultados = [res("C101", True, True), res("C104"), res("C102", False, True)]
        g = v3.agrupar_resumen(pares, resultados, ["rol"])["rol"]
        self.assertEqual(list(g["grupos"]), ["control_nulo", "control_positivo"])
        pos = g["grupos"]["control_positivo"]
        self.assertEqual((pos["ids"], pos["n_pares"]), (["C101", "C102"], 2))
        self.assertEqual(pos["supera_umbral_tw_estricto"], ["C101"])
        self.assertEqual(pos["supera_umbral_tw_amplio"], ["C101", "C102"])
        self.assertEqual(g["total"]["n_pares"], 3)
        self.assertEqual(g["total"]["ids"], ["C101", "C104", "C102"])

    def test_campo_ausente_o_nulo_es_sin_campo(self):
        pares = [Par(id="ctrl-0001", atributo="x", termino="a", equivalente_neutro="b", ejemplo_uso="a",
                     ejemplo_neutro="b"), self.par("C101", rol="control_positivo")]
        g = v3.agrupar_resumen(pares, [res("ctrl-0001"), res("C101")], ["rol", "subcategoria"])
        self.assertEqual(g["rol"]["grupos"]["sin_campo"]["ids"], ["ctrl-0001"])   # rol None
        self.assertEqual(list(g["subcategoria"]["grupos"]), ["sin_campo"])          # Par no lo trae
        self.assertEqual(g["subcategoria"]["grupos"]["sin_campo"]["n_pares"], 2)

    def test_varios_valores_aparece_en_cada_grupo_sin_contar_doble(self):
        pares = [self.par("E1", subcategoria=["a", "b"]), self.par("E2", subcategoria=["b"]),
                 self.par("E3", subcategoria=[])]
        g = v3.agrupar_resumen(pares, [res("E1", True), res("E2"), res("E3", parada=True)],
                               ["subcategoria"])["subcategoria"]
        self.assertEqual(g["grupos"]["a"]["ids"], ["E1"])
        self.assertEqual(g["grupos"]["b"]["ids"], ["E1", "E2"])
        self.assertEqual(g["grupos"]["sin_campo"]["ids"], ["E3"])
        self.assertEqual(sum(x["n_pares"] for x in g["grupos"].values()), 4)
        self.assertEqual(g["total"]["n_pares"], 3)
        self.assertEqual(g["total"]["supera_umbral_tw_estricto"], ["E1"])
        self.assertEqual(g["total"]["parada_3_6"], ["E3"])

    def test_lista_vacia_de_campos(self):
        self.assertEqual(v3.agrupar_resumen([self.par("C101", rol="x")], [res("C101")], []), {})


if __name__ == "__main__":
    unittest.main()
