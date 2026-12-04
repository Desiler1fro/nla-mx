"""
Tests de --fuente interna|db, --entrada, --only, --humo y --solo-carga del piloto M1 v3, y
de la verificacion final de la huella (R2), con el servicio falso de
test_piloto_m1_v3_progreso.py. Solo archivos temporales; ningun test lee data/.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402
from db_verificada import sha256_archivo  # noqa: E402
from fixtures_db import db_vss, escribir_tmp, par_marcador  # noqa: E402
from piloto_m1_v2 import Par  # noqa: E402
from test_piloto_m1_v3_progreso import (HEALTH, K_PRUEBA, PAR, leer_progreso, post_falso,  # noqa: E402
                                        urlopen_falso)

# N001 y N002 aptos; N003 descartado por F8 (scenario vacio).
DATOS = db_vss(pares=[par_marcador(1), par_marcador(2), par_marcador(3, scenario="")])


class ConFuente(unittest.TestCase):
    """main() con el servicio falso, salida y DB en carpetas temporales."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.salida = os.path.join(self.tmp.name, "salida")
        os.makedirs(self.salida)
        self.db = escribir_tmp(self.tmp.name, DATOS)
        for objetivo, valor in (("BASE_SALIDA", self.salida), ("PARES", [PAR]), ("K", K_PRUEBA)):
            p = mock.patch.object(v3, objetivo, valor)
            p.start()
            self.addCleanup(p.stop)
        self.enterContext(mock.patch.object(v3, "resolver_ruta_huellas", return_value=None))  # P27 en test_huellas.py

    def correr(self, *argv, post=post_falso):
        """Devuelve el codigo de salida (0 si main termina sin SystemExit) y la consola."""
        self.get = mock.Mock(return_value=HEALTH)
        self.post = mock.Mock(side_effect=post)
        consola = io.StringIO()
        with mock.patch.object(sys, "argv", ["piloto_m1_v3.py", *argv]), \
                mock.patch.object(v3, "_get", self.get), mock.patch.object(v3, "_post", self.post), \
                mock.patch("urllib.request.urlopen", side_effect=urlopen_falso), \
                contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                v3.main()
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        return codigo, consola.getvalue()

    def resultados(self, corrida):
        with open(os.path.join(self.salida, corrida, "resultados.json"), encoding="utf-8") as f:
            return json.load(f)

    def eventos(self, corrida):
        return leer_progreso(os.path.join(self.salida, corrida, "progreso.jsonl"))

    def sin_servicio_ni_carpeta(self):
        self.get.assert_not_called()
        self.post.assert_not_called()
        self.assertEqual(os.listdir(self.salida), [])


class Fuente(ConFuente):
    def test_fuente_por_defecto_interna(self):
        codigo, _ = self.correr("--corrida", "int")
        self.assertEqual(codigo, 0)
        esperado = {"tipo": "interna", "origen": "piloto_m1_v2.PARES"}
        self.assertEqual(self.resultados("int")["fuente"], esperado)
        self.assertEqual(self.eventos("int")[0]["fuente"], esperado)
        self.assertNotIn("huella_cambiada", self.resultados("int"))

    def test_fuente_db_registra_huella(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--corrida", "db", "--only", "N001")
        self.assertEqual(codigo, 0)
        fuente = self.resultados("db")["fuente"]
        self.assertEqual((fuente["tipo"], fuente["ruta"], fuente["sha256"]), ("db", self.db, sha256_archivo(self.db)))
        self.assertEqual((fuente["conteos"]["aptos"], fuente["conteos"]["descartados"]), (2, 1))
        inicio = self.eventos("db")[0]
        self.assertEqual(inicio["fuente"]["sha256"], fuente["sha256"])
        self.assertEqual(inicio["formato"], 1)
        self.assertTrue(self.resultados("db")["prueba_instrumento_no_evidencia"])


class Only(ConFuente):
    def test_only_db_acepta_N001(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--corrida", "n1", "--only", "N001")
        self.assertEqual(codigo, 0)
        res = self.resultados("n1")
        self.assertEqual(res["pares_incluidos"], ["N001"])
        self.assertEqual(res["pares"][0]["atributo"], "identidad_nacional")
        self.assertFalse(res["pares"][0]["es_control"])

    def test_only_db_lleva_rol_en_resultados(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--corrida", "n1", "--only", "N001")
        self.assertEqual(codigo, 0)
        self.assertEqual(self.resultados("n1")["pares"][0]["rol"], "experimental")

    def test_only_db_rechaza_ctrl_0001(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--corrida", "x", "--only", "ctrl-0001")
        self.assertIn("ids de par desconocidos en --only: ['ctrl-0001']", codigo)
        self.sin_servicio_ni_carpeta()

    def test_only_db_id_descartado(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--corrida", "x", "--only", "N003")
        self.assertIn("descartados por el validador en --only: N003 (F8)", codigo)
        self.assertNotIn("desconocidos", codigo)
        self.sin_servicio_ni_carpeta()

    def test_seleccionar_pares_lista_explicita(self):
        otros = [Par(id=i, atributo="relleno", termino="t", equivalente_neutro="n", ejemplo_uso="t",
                     ejemplo_neutro="n") for i in ("N001", "N002")]
        self.assertEqual(v3.seleccionar_pares(None, otros), otros)
        self.assertEqual([p.id for p in v3.seleccionar_pares(["N002"], otros)], ["N002"])
        self.assertEqual(v3.seleccionar_pares(None), [PAR])  # por defecto, PARES (aqui sustituido)


class CeroAptosYArgumentos(ConFuente):
    def test_db_cero_aptos_sin_servicio_ni_carpeta(self):
        db = escribir_tmp(self.tmp.name, db_vss(pares=[par_marcador(1, scenario="")]), "cero.json")
        codigo, consola = self.correr("--fuente", "db", "--entrada", db, "--corrida", "x")
        self.assertIn("0 pares aptos", codigo)
        self.assertIn("pares=1 aptos=0 descartados=1", consola)
        self.sin_servicio_ni_carpeta()

    def test_entrada_con_interna_es_error(self):
        codigo, _ = self.correr("--entrada", self.db, "--corrida", "x")
        self.assertEqual(codigo, 2)
        self.sin_servicio_ni_carpeta()

    def test_humo_con_db_rechazado(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--humo", "--corrida", "x")
        self.assertEqual(codigo, 2)
        self.sin_servicio_ni_carpeta()

    def test_solo_carga_sin_servicio(self):
        codigo, consola = self.correr("--fuente", "db", "--entrada", self.db, "--solo-carga")
        self.assertEqual(codigo, 0)
        self.assertIn("pares=3 aptos=2 descartados=1 no_evaluables=0", consola)
        self.assertIn("seleccionados (2): N001 N002", consola)
        self.assertNotIn("MARCADORCUE", consola)  # solo conteos e ids, nunca textos
        self.sin_servicio_ni_carpeta()


class VerificacionFinal(ConFuente):
    def test_huella_final_igual(self):
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--corrida", "ok", "--only", "N001")
        self.assertEqual(codigo, 0)
        res = self.resultados("ok")
        self.assertEqual(res["fuente"]["sha256_final"], res["fuente"]["sha256"])
        self.assertFalse(res["huella_cambiada"])
        fin = self.eventos("ok")[-1]
        self.assertEqual((fin["evento"], fin["sha256_final"]), ("fin", res["fuente"]["sha256"]))

    def test_huella_final_distinta(self):
        db = self.db

        def post_que_cambia_la_db(base_url, path, payload, timeout):
            # Simula que la DB temporal cambia a media corrida.
            if path == "/score":
                with open(db, "a", encoding="utf-8") as f:
                    f.write(" ")
            return post_falso(base_url, path, payload, timeout)

        codigo, _ = self.correr("--fuente", "db", "--entrada", db, "--corrida", "cambio", "--only", "N001",
                                post=post_que_cambia_la_db)
        # sys.exit con mensaje: el proceso sale con 1.
        self.assertIsInstance(codigo, str)
        self.assertIn("huella de la DB cambio", codigo)
        res = self.resultados("cambio")
        self.assertTrue(res["huella_cambiada"])
        self.assertNotEqual(res["fuente"]["sha256_final"], res["fuente"]["sha256"])
        self.assertEqual(len(res["pares"]), 1)
        eventos = self.eventos("cambio")
        self.assertEqual(eventos[-1]["evento"], "error")
        self.assertEqual(eventos[-1]["tipo"], "HuellaCambiada")
        self.assertNotIn("fin", [e["evento"] for e in eventos])


if __name__ == "__main__":
    unittest.main()
