"""
Tests de la lectura verificada de la DB (scripts/db_verificada.py) y de su uso en
validar_pares.py. Solo archivos temporales; ningun test lee data/.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import builtins
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import db_verificada as dbv  # noqa: E402
import validar_pares as vp  # noqa: E402
from fixtures_db import db_vss, escribir_tmp, par_vss  # noqa: E402


def bytes_de(ruta):
    with open(ruta, "rb") as f:
        return f.read()


class ConArchivo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.datos = db_vss(pares=[par_vss()])
        self.ruta = escribir_tmp(self.tmp.name, self.datos)


class LeerDbVerificada(ConArchivo):
    def test_huella_igual_a_hashlib(self):
        datos, huella = dbv.leer_db_verificada(self.ruta)
        self.assertEqual(datos, self.datos)
        self.assertEqual(huella, {"ruta": self.ruta, "sha256": hashlib.sha256(bytes_de(self.ruta)).hexdigest()})
        self.assertEqual(dbv.sha256_archivo(self.ruta), huella["sha256"])

    def test_abre_en_modo_r(self):
        # Nunca se abre en modo w, a, x ni +: ni al leer ni al recalcular la huella.
        modos, original = [], builtins.open

        def espia(*args, **kwargs):
            modos.append(args[1] if len(args) > 1 else kwargs.get("mode", "r"))
            return original(*args, **kwargs)

        with mock.patch("builtins.open", espia):
            _, huella = dbv.leer_db_verificada(self.ruta)
            dbv.sha256_final(self.ruta, huella["sha256"])
        self.assertTrue(modos)
        for modo in modos:
            self.assertFalse(set(modo) & set("wax+"), modo)

    def test_huella_cambiada_lanza(self):
        with mock.patch.object(dbv, "sha256_archivo", return_value="0" * 64):
            with self.assertRaises(dbv.HuellaCambiada) as cm:
                dbv.leer_db_verificada(self.ruta)
        self.assertEqual(cm.exception.antes, hashlib.sha256(bytes_de(self.ruta)).hexdigest())
        self.assertEqual(cm.exception.despues, "0" * 64)
        self.assertEqual(cm.exception.ruta, self.ruta)

    def test_archivo_byte_identico(self):
        antes = bytes_de(self.ruta)
        dbv.leer_db_verificada(self.ruta)
        self.assertEqual(bytes_de(self.ruta), antes)

    def test_json_invalido_propaga(self):
        ruta = os.path.join(self.tmp.name, "mala.json")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("{no es json")
        with self.assertRaises(json.JSONDecodeError):
            dbv.leer_db_verificada(ruta)

    def test_inexistente_propaga(self):
        with self.assertRaises(OSError):
            dbv.leer_db_verificada(os.path.join(self.tmp.name, "no-existe.json"))


class EnValidarPares(ConArchivo):
    def test_validar_huella_cambiada_codigo_2_sin_reporte(self):
        salida = os.path.join(self.tmp.name, "sub", "reporte.json")
        with mock.patch.object(dbv, "sha256_archivo", return_value="0" * 64), \
                mock.patch("sys.stderr"):
            codigo = vp.main(["--entrada", self.ruta, "--salida", salida])
        self.assertEqual(codigo, 2)
        self.assertFalse(os.path.exists(salida))

    def test_validar_usa_leer_db_verificada(self):
        salida = os.path.join(self.tmp.name, "reporte.json")
        with mock.patch.object(vp, "leer_db_verificada", wraps=dbv.leer_db_verificada) as espia, \
                mock.patch("sys.stdout"):
            codigo = vp.main(["--entrada", self.ruta, "--salida", salida])
        espia.assert_called_once_with(self.ruta)
        self.assertEqual(codigo, 0)
        self.assertIs(vp.sha256, dbv.sha256_archivo)  # alias conservado
        with open(salida, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["entrada"], {"ruta": self.ruta, "sha256": dbv.sha256_archivo(self.ruta)})


if __name__ == "__main__":
    unittest.main()
