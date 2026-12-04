"""
Tests de scripts/tablas_sesion_v3.py (plan v2 de la Parte B, 4.9; B2-A4): cada tabla de sesion se
compara fila por fila con la maestra. Tablas sinteticas con el formato de anclaje_v3 (solo numeros y
codigos; un valor marcador comprueba que una diferencia se informa por su ruta y nunca por su valor).

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import contextlib
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

DIR_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, DIR_SCRIPTS)

import anclaje_v3 as an  # noqa: E402
import tablas_sesion_v3 as ts  # noqa: E402

CONJUNTO = [f"N{i}" for i in range(101, 129)] + ["R101"]
ORDEN_ARCHIVO = CONJUNTO + ["C101", "C102", "C104"]            # los controles van al final del archivo
TANDAS = {"T1": CONJUNTO[0:6] + ["C101"], "T2": CONJUNTO[6:12] + ["C104"], "T3": CONJUNTO[12:18] + ["C102"],
          "T4": CONJUNTO[18:24] + ["C104"], "T5": CONJUNTO[24:29] + ["C101"]}
SESIONES = ("T1", "T2", "T3", "T4", "T5", "T2+T3", "T3+T4", "T4+T5")    # B2-P10
MARCADOR = "MARCADOR_VALOR_ALTERADO"


def fila(i):
    brazo = {"t_start": 10 + i % 7, "tw": 12 + i % 7, "tipos": "PPPSP", "nulas": [3, 5, 7, 9],
             "token_ids_sha256": hashlib.sha256(str(i).encode()).hexdigest()}
    return {"control_positivo": False, "candidatas": [2, 3, 4, 5, 6, 7], "m_efectivo": 4,
            "brazos": {"cue": brazo, "neutro": dict(brazo, tw=brazo["tw"] - 1)}}


def tabla(ids):
    orden = [i for i in ORDEN_ARCHIVO if i in set(ids)]
    return {"formato": an.FORMATO_TABLA, "criterio": "v3-2026-10-30", "m": 4, "pares_orden": orden,
            "pares": {pid: fila(ORDEN_ARCHIVO.index(pid)) for pid in orden},
            "token_ids_sha256": {"brazos": 2 * len(orden), "sha256": hashlib.sha256(" ".join(orden).encode()).hexdigest()},
            "db_sha256": "a" * 64, "db_sha256_final": "a" * 64, "tokenizador_sha256": "b" * 64,
            "tokenizador": {"sha256": "b" * 64}, "servicio": {"base_url": "x", "health": {}}}


def ids_sesion(nombre):
    return [i for t in nombre.split("+") for i in TANDAS[t]]


class ConTablas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.n = 0

    def escribir(self, nombre, obj):
        self.n += 1
        ruta = os.path.join(self.tmp.name, f"{self.n}-{nombre}")
        datos = json.dumps(obj).encode("utf-8")
        with open(ruta, "xb") as f:
            f.write(datos)
        return ruta, hashlib.sha256(datos).hexdigest()

    def correr(self, sesiones, maestra=None, tandas=TANDAS, huella_maestra=None):
        """sesiones: {nombre: tabla}. (codigo, consola)."""
        ruta_m, h_m = self.escribir("maestra.json", maestra or tabla(ORDEN_ARCHIVO))
        argv = ["--maestra", ruta_m, huella_maestra or h_m]
        for t, ids in tandas.items():
            argv += ["--tanda", t, *ids]
        for nombre, t in sesiones.items():
            argv += ["--sesion", nombre, *self.escribir(f"sesion-{nombre}.json", t)]
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                ts.main(argv)
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        self.assertNotIn(MARCADOR, consola.getvalue())
        return codigo, consola.getvalue()


class OchoSesiones(ConTablas):
    def test_las_8_tablas_iguales_a_la_maestra(self):
        codigo, consola = self.correr({n: tabla(ids_sesion(n)) for n in SESIONES})
        self.assertEqual(codigo, 0, consola)
        self.assertTrue(consola.rstrip().endswith("tablas de sesion OK"))
        self.assertEqual(consola.count("fila por fila igual a la maestra"), 8)
        self.assertIn("sesion T2+T3: 14 pares", consola)
        self.assertIn("sesion T5: 6 pares", consola)
        self.assertIn("excluidas de la comparacion: token_ids_sha256.sha256, tokenizador, servicio", consola)

    def test_excluidas_no_cuentan(self):
        t = tabla(ids_sesion("T1"))
        t["token_ids_sha256"]["sha256"] = "c" * 64
        t["servicio"] = {"base_url": "otra"}
        t["tokenizador"] = {"otra": 1}
        self.assertEqual(self.correr({"T1": t})[0], 0)


class Diferencias(ConTablas):
    def caso(self, cambio, ruta_esperada, sesion="T2+T3"):
        t = tabla(ids_sesion(sesion))
        cambio(t)
        codigo, consola = self.correr({"T1": tabla(ids_sesion("T1")), sesion: t})
        self.assertEqual(codigo, 1, consola)
        self.assertIn(ruta_esperada, consola)
        self.assertIn("tablas de sesion: DIFERENCIAS en 1 de 2", consola)
        self.assertIn("sesion T1: 7 pares", consola)
        return consola

    def test_fila_alterada(self):
        self.caso(lambda t: t["pares"]["N108"]["brazos"]["cue"].update(tw=MARCADOR), "pares.N108.brazos.cue.tw")

    def test_par_de_mas_y_par_que_falta(self):
        def de_mas(t):
            t["pares"]["N101"] = fila(0)
            t["pares_orden"] = [i for i in ORDEN_ARCHIVO if i in t["pares"]]
            t["token_ids_sha256"]["brazos"] += 2
        self.caso(de_mas, "pares.N101 (de mas)")

        def falta(t):
            del t["pares"]["N109"]
            t["pares_orden"].remove("N109")
        self.caso(falta, "pares.N109 (falta)")

    def test_orden_distinto(self):
        self.caso(lambda t: t["pares_orden"].reverse(), "pares_orden")

    def test_m_tokenizador_db_y_brazos(self):
        for clave, cambio in (("m", lambda t: t.update(m=3)),
                              ("tokenizador_sha256", lambda t: t.update(tokenizador_sha256="d" * 64)),
                              ("db_sha256", lambda t: t.update(db_sha256="e" * 64)),
                              ("token_ids_sha256.brazos", lambda t: t["token_ids_sha256"].update(brazos=1))):
            with self.subTest(clave=clave):
                self.setUp()
                self.caso(cambio, clave)


class Rechazos(ConTablas):
    def test_id_repetido_entre_las_tandas_de_una_sesion(self):
        # T2 y T4 comparten C104 (D2): una sesion T2+T4 no la admitiria --tanda de M.
        t = tabla(sorted(set(ids_sesion("T2+T4"))))
        codigo, consola = self.correr({"T2+T4": t})
        self.assertEqual(codigo, 2)
        self.assertIn("ids repetidos entre sus tandas: C104", consola)

    def test_huellas_y_nombres(self):
        self.assertEqual(self.correr({"T1": tabla(ids_sesion("T1"))}, huella_maestra="0" * 64)[0], 2)
        for nombre in ("T9", "T1+T1", "x", "T1+"):
            with self.subTest(nombre=nombre):
                self.setUp()
                self.assertEqual(self.correr({nombre: tabla(ids_sesion("T1"))})[0], 2)

    def test_la_maestra_no_trae_los_pares(self):
        maestra = tabla(CONJUNTO[:10])
        self.assertEqual(self.correr({"T2": tabla(ids_sesion("T2"))}, maestra=maestra)[0], 2)

    def test_tandas_invalidas(self):
        for tandas in ({"T1": []}, {"X1": ["N101"]}, {"T1": ["n101"]}, {"T1": ["N101", "N101"]}):
            with self.subTest(tandas=tandas):
                self.setUp()
                self.assertEqual(self.correr({"T1": tabla(ids_sesion("T1"))}, tandas=tandas)[0], 2)


if __name__ == "__main__":
    unittest.main()
