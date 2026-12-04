"""
Tests de scripts/medicion_m_v3.py (medicion M del criterio v3: plan 0.0.17, seccion 5; bitacora
48.5) con el servicio falso de fixtures_v3 (sin red), un reloj simulado para los tiempos y las
pausas tecleadas sustituidas. La frase es de prueba y la tabla del anclaje se escribe a mano.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import contextlib
import hashlib
import io
import json
import os
import select
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

DIR_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, DIR_SCRIPTS)

import medicion_m_v3 as mm  # noqa: E402
import piloto_m1_v3 as v3  # noqa: E402
from fixtures_v3 import PARES_ORDEN_8, ServicioV3, tabla_anclaje_8  # noqa: E402
from test_piloto_m1_v3_decision_p34 import escribir_decision  # noqa: E402
from test_piloto_m1_v3_progreso import HEALTH  # noqa: E402

# 53 palabras de prueba; con tokenizar_v3 el contenido va de 3 a 55 y 'camino' cae en 31.
PALABRAS = ("casa perro gato mesa silla libro papel lapiz agua fuego tierra aire nube lluvia sol luna rio mar "
            "monte valle arbol flor hoja rama raiz piedra arena barro camino puente puerta ventana techo pared "
            "suelo cocina plato vaso taza cuchara tenedor cuchillo mantel pan leche queso fruta manzana pera uva "
            "melon sandia limon")
TERMINO = "camino"
NUEVE = [3, 30, 31, 32, 33, 34, 35, 36, 55]
DURACIONES = [100, 100, 190, 190, 280, 280, 370, 370]     # t(9)=100, t(18)=190, t(27)=280, t(36)=370
TODO_LIMPIO = ["limpio"] * 4


def brazo_manual():
    """nueve [3, 10..17]; nulas lb 10 y g3 3 (dentro de las nueve); perfil 11..30."""
    return {"nueve": [3, 10, 11, 12, 13, 14, 15, 16, 17],
            "nulas": [{"clase": "nula_lb", "posicion": 10}, {"clase": "nula_g3", "posicion": 3},
                      {"clase": "nula_extra", "posicion": 4}, {"clase": "nula_extra", "posicion": 6}],
            "perfil": {"posiciones": list(range(11, 31))}}


def tabla_manual(ids=("C101", "C102", "C103", "C104")):
    """Candidatas 4..9: con m = 4 las extra son [4, 6, 7, 9]."""
    return {"pares": {i: {"control_positivo": i in ("C101", "C102"), "candidatas": [4, 5, 6, 7, 8, 9],
                          "brazos": {"cue": brazo_manual(), "neutro": brazo_manual()}} for i in ids}}


def reloj(duraciones):
    valores, t = [], 0.0
    for d in duraciones:
        valores += [t, t + d]
        t += d + 1
    return mock.patch.object(mm, "_reloj", side_effect=valores)


class ConMedicion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.frase, self.h_frase = self.escribir("frase.txt", PALABRAS + "\n")
        self.tabla, self.h_tabla = self.escribir("tabla.json", json.dumps(tabla_manual()))

    def escribir(self, nombre, texto):
        ruta = os.path.join(self.tmp.name, nombre)
        datos = texto.encode("utf-8")
        with open(ruta, "wb") as f:
            f.write(datos)
        return ruta, hashlib.sha256(datos).hexdigest()

    def ruta(self, nombre):
        return os.path.join(self.tmp.name, nombre)

    def argv_medicion(self, carpeta, frase=None, h_frase=None, termino=TERMINO, tabla=None, h_tabla=None):
        return ["--frase", frase or self.frase, "--frase-sha256", h_frase or self.h_frase, "--termino", termino,
                "--anclaje", tabla or self.tabla, "--anclaje-sha256", h_tabla or self.h_tabla,
                "--carpeta", self.ruta(carpeta)]

    def main(self, argv, entradas=(), servicio=None, duraciones=DURACIONES):
        """(codigo, consola). Codigo 0 si main termina sin SystemExit."""
        self.servicio = servicio or ServicioV3()
        self.get = mock.Mock(return_value=HEALTH)
        self.input = mock.Mock(side_effect=list(entradas))
        consola = io.StringIO()
        with mock.patch.object(v3, "_get", self.get), \
                mock.patch.object(v3, "_post", side_effect=self.servicio.post), \
                mock.patch("urllib.request.urlopen", side_effect=self.servicio.urlopen), \
                mock.patch("builtins.input", self.input), reloj(duraciones), \
                contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                mm.main(argv)
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        return codigo, consola.getvalue()

    def medir(self, carpeta, entradas, *extra, **kw):
        return self.main(self.argv_medicion(carpeta) + list(extra), entradas, **kw)

    def leer(self, carpeta, nombre):
        with open(os.path.join(self.ruta(carpeta), nombre), "rb") as f:
            datos = f.read()
        return json.loads(datos.decode("utf-8")), hashlib.sha256(datos).hexdigest()

    def tamanos_llamados(self):
        return [len(p) for p in self.servicio.posiciones_explain]


class TodoEnOrden(ConMedicion):
    def test_ocho_llamadas_cuatro_pausas_y_opcion_c(self):
        codigo, consola = self.medir("m", ["LiMpIo", "limpio", "LIMPIO", " limpio "])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(self.tamanos_llamados(), [9, 9, 18, 18, 27, 27, 36, 36])
        self.assertEqual(self.input.call_count, 4)
        self.assertTrue(all(set(NUEVE) <= set(p) for p in self.servicio.posiciones_explain))
        self.assertEqual(self.servicio.posiciones_explain[2], sorted(NUEVE + list(range(4, 13))))
        dec, h = self.leer("m", "decision-m.json")
        self.assertIn(f"decision {self.ruta('m')}/decision-m.json sha256={h}", consola)
        leida = v3.leer_decision_m(os.path.join(self.ruta("m"), "decision-m.json"), h)
        self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), ("C", 36, 4))
        self.assertEqual([(p["pausa"], p["tras_tamano"], p["palabra"]) for p in dec["pausas"]],
                         [(1, 9, "limpio"), (2, 18, "limpio"), (3, 27, "limpio"), (4, 36, "limpio")])
        self.assertTrue(all(p["hora"] for p in dec["pausas"]))
        self.assertEqual(dec["frase_sha256"], self.h_frase)
        self.assertEqual(dec["tiempos"]["medias_s"], {"9": 100.0, "18": 190.0, "27": 280.0, "36": 370.0})
        self.assertTrue(dec["nueve_identicas"])
        self.assertEqual(dec["max_diferencia_l2_norm_9"], 0.0)
        # Estimacion con la tabla manual, opcion C y N_max 36: una llamada de 26 por brazo y muestra,
        # t(26) = 190 + 90 * 8 / 9 = 270; 4 brazos x 5 x 270 = 5400 por tanda.
        e = dec["estimacion"]
        self.assertAlmostEqual(e["tandas"]["C1"]["llamadas_s"], 5400)
        self.assertEqual((e["tandas"]["C1"]["d2_s"], e["tandas"]["C2"]["d2_s"]), (200, 0))
        self.assertAlmostEqual(e["tandas"]["C1"]["total_s"], 6500)
        self.assertAlmostEqual(e["tandas"]["C2"]["total_s"], 6300)
        self.assertAlmostEqual(e["total"]["total_s"], 10800 + 200 + 900)
        self.assertIn("estimacion C1 (C101 C104): llamadas 5400 s + D2 200 s + margen 900 s = 6500 s", consola)
        self.assertIn("estimacion C2 (C102 C103): llamadas 5400 s + D2 0 s + margen 900 s = 6300 s", consola)
        self.assertIn("estimacion total: llamadas 10800 s + D2 200 s + margen 900 s = 11900 s (3.31 h)", consola)
        self.assertTrue(consola.rstrip().endswith("medicion ctrl-v3-7b OK"))

    def test_descripciones_guardadas_y_nunca_impresas(self):
        codigo, consola = self.medir("m", TODO_LIMPIO)
        self.assertEqual(codigo, 0, consola)
        med, h = self.leer("m", "medicion.json")
        self.assertIn(f"sha256={h}", consola)
        descripciones = [r["description"] for ll in med["llamadas"] for r in ll["resultados"].values()]
        self.assertEqual(len(descripciones), 2 * (9 + 18 + 27 + 36))
        self.assertTrue(all(d.startswith("Texto general") for d in descripciones))
        self.assertNotIn("Texto general", consola)
        for palabra in PALABRAS.split():
            self.assertNotIn(f" {palabra} ", consola)
        dec, _ = self.leer("m", "decision-m.json")
        self.assertNotIn("Texto general", json.dumps(dec))
        self.assertEqual(dec["medicion_sha256"], h)

    def test_explain_frente_a_extract_informativa(self):
        codigo, _ = self.medir("m", TODO_LIMPIO)
        self.assertEqual(codigo, 0)
        med, _ = self.leer("m", "medicion.json")
        self.assertEqual(med["explain_frente_a_extract"]["tipo"], "informativa")
        self.assertEqual(self.servicio.llamadas["/extract"], 1)
        self.assertEqual(self.servicio.llamadas["/score"], 0)


class Pausas(ConMedicion):
    def test_cada_palabra_en_cada_pausa(self):
        # (pausa, palabra): (codigo, llamadas, n_max, opcion, m)
        esperado = {
            (1, "REVISAR"): (1, 2, None, None, None), (1, "ABORTAR"): (1, 2, None, None, None),
            (1, "sin_vigilancia"): (1, 2, None, None, None), (1, "limpio"): (0, 8, 36, "C", 4),
            (2, "REVISAR"): (0, 4, 9, "sin_perfil", 0), (2, "ABORTAR"): (1, 4, None, None, None),
            (2, "sin_vigilancia"): (1, 4, None, None, None), (2, "limpio"): (0, 8, 36, "C", 4),
            (3, "REVISAR"): (0, 6, 18, "C", 4), (3, "ABORTAR"): (1, 6, None, None, None),
            (3, "sin_vigilancia"): (1, 6, None, None, None), (3, "limpio"): (0, 8, 36, "C", 4),
            (4, "REVISAR"): (0, 8, 27, "C", 4), (4, "ABORTAR"): (1, 8, None, None, None),
            (4, "sin_vigilancia"): (1, 8, None, None, None), (4, "limpio"): (0, 8, 36, "C", 4),
        }
        for (pausa, palabra), (codigo_e, n_llamadas, n_max, opcion, m) in esperado.items():
            with self.subTest(pausa=pausa, palabra=palabra):
                carpeta = f"m-{pausa}-{palabra}"
                entradas = ["limpio"] * (pausa - 1) + [palabra] + ["limpio"] * (4 - pausa)
                codigo, consola = self.medir(carpeta, entradas)
                self.assertEqual(codigo, codigo_e, consola)
                self.assertEqual(len(self.tamanos_llamados()), n_llamadas)
                med, _ = self.leer(carpeta, "medicion.json")
                self.assertEqual(med["pausas"][-1]["palabra"], palabra)
                self.assertEqual(len(med["pausas"]), pausa if palabra != "limpio" else 4)
                self.assertIn(f"registrado: pausa {pausa} {palabra}", consola)
                dec_existe = os.path.exists(os.path.join(self.ruta(carpeta), "decision-m.json"))
                self.assertEqual(dec_existe, codigo_e == 0)
                if codigo_e:
                    self.assertIn("PARADA de la sesion", consola)
                    self.assertIsNotNone(med["parada"])
                    self.assertNotIn("medicion ctrl-v3-7b OK", consola)
                else:
                    dec, h = self.leer(carpeta, "decision-m.json")
                    leida = v3.leer_decision_m(os.path.join(self.ruta(carpeta), "decision-m.json"), h)
                    self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), (opcion, n_max, m))

    def test_tras_revisar_no_se_mide_ningun_tamano_mayor(self):
        for pausa, n_max in ((2, 9), (3, 18), (4, 27)):
            with self.subTest(pausa=pausa):
                carpeta = f"r{pausa}"
                codigo, consola = self.medir(carpeta, ["limpio"] * (pausa - 1) + ["revisar"])
                self.assertEqual(codigo, 0, consola)
                self.assertEqual(max(self.tamanos_llamados()), v3.N_MAX_PERMITIDOS[pausa - 1])
                self.assertEqual(self.input.call_count, pausa)
                self.assertIn(f"N_max {n_max}", consola)

    def test_revisar_tras_18_da_sin_perfil_y_m_0_declarado(self):
        codigo, consola = self.medir("m", ["limpio", "Revisar"])
        self.assertEqual(codigo, 0, consola)
        self.assertIn("N_max 9, sin perfil, m 0", consola)
        dec, _ = self.leer("m", "decision-m.json")
        self.assertEqual(dec["m_efectivo"], {"m": 0, "m_pedido": 4, "reducido": True,
                                             "motivo": "5.5: opcion sin_perfil, 9 + 4 > N_max 9; m baja a 0"})
        self.assertEqual(dec["regla_6_6"]["opcion"], "sin_perfil")

    def test_mayusculas_y_minusculas(self):
        for linea, palabra in (("limpio", "limpio"), ("LIMPIO", "limpio"), (" Limpio\n", "limpio"),
                               ("revisar", "REVISAR"), ("REVISAR", "REVISAR"), ("Revisar", "REVISAR"),
                               ("abortar", "ABORTAR"), ("ABORTAR", "ABORTAR"),
                               ("sin_vigilancia", "sin_vigilancia"), ("SIN_VIGILANCIA", "sin_vigilancia")):
            with self.subTest(linea=linea):
                self.assertEqual(mm.normalizar_palabra(linea), palabra)
        for linea in ("", " ", "limpia", "ok", "sin vigilancia", "sinvigilancia", "revisar!", "l", None):
            with self.subTest(linea=linea):
                self.assertIsNone(mm.normalizar_palabra(linea))

    def test_entrada_invalida_vuelve_a_pedir(self):
        codigo, consola = self.medir("m", ["", "ok", "limpia", "LIMPIO", "limpio", "limpio", "limpio"])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(self.input.call_count, 7)
        self.assertEqual(consola.count("entrada no valida"), 3)
        med, _ = self.leer("m", "medicion.json")
        self.assertEqual([p["entradas_invalidas"] for p in med["pausas"]], [3, 0, 0, 0])

    def test_sin_entrada_es_parada(self):
        codigo, consola = self.medir("m", [EOFError()])
        self.assertEqual(codigo, 1)
        self.assertIn("PARADA: sin entrada en la pausa 1", consola)
        self.assertFalse(os.path.exists(os.path.join(self.ruta("m"), "decision-m.json")))

    def test_consecuencias_de_la_tabla_48_5(self):
        t = mm.TAMANOS
        self.assertEqual(mm.consecuencia_pausa(0, t, "limpio"), {"accion": "sigue", "n_max": None, "texto": "sigue a 18"})
        self.assertEqual(mm.consecuencia_pausa(0, t, "REVISAR")["accion"], "parada")
        self.assertEqual(mm.consecuencia_pausa(1, t, "REVISAR")["n_max"], 9)
        self.assertEqual(mm.consecuencia_pausa(2, t, "REVISAR")["n_max"], 18)
        self.assertEqual(mm.consecuencia_pausa(3, t, "REVISAR")["n_max"], 27)
        self.assertEqual(mm.consecuencia_pausa(3, t, "limpio")["n_max"], 36)
        for i in range(4):
            for palabra in ("ABORTAR", "sin_vigilancia"):
                self.assertEqual(mm.consecuencia_pausa(i, t, palabra)["accion"], "parada")


class Regla66(ConMedicion):
    def test_mas_de_1200_s_da_opcion_b(self):
        duraciones = [100, 100, 190, 190, 1200.5, 280, 370, 370]
        codigo, consola = self.medir("m", TODO_LIMPIO, duraciones=duraciones)
        self.assertEqual(codigo, 0, consola)
        dec, h = self.leer("m", "decision-m.json")
        self.assertEqual((dec["opcion"], dec["n_max"], dec["tiempos"]["max_llamada_s"]), ("B", 36, 1200.5))
        self.assertIn("una llamada de mas de 1200 s", dec["regla_6_6"]["motivo"])
        # La opcion B exige --perfil-b en el piloto; el archivo pasa leer_decision_m.
        self.assertEqual(v3.leer_decision_m(os.path.join(self.ruta("m"), "decision-m.json"), h)["opcion"], "B")

    def test_1200_s_justos_sigue_en_c(self):
        codigo, _ = self.medir("m", TODO_LIMPIO, duraciones=[100, 100, 190, 190, 1200, 280, 370, 370])
        self.assertEqual(codigo, 0)
        self.assertEqual(self.leer("m", "decision-m.json")[0]["opcion"], "C")

    def test_9_distintas_es_parada_y_no_sigue(self):
        # 1e-7 en tw (31) en la cuarta llamada (la segunda de 18).
        servicio = ServicioV3(perturbar_llamada=lambda n, p: 1e-7 if (n, p) == (3, 31) else 0.0)
        codigo, consola = self.medir("m", TODO_LIMPIO, servicio=servicio)
        self.assertEqual(codigo, 1)
        self.assertEqual(self.tamanos_llamados(), [9, 9, 18, 18])
        self.assertEqual(self.input.call_count, 1)
        self.assertIn("PARADA: 6.6: activaciones de las 9 distintas entre llamadas: PARADA y sin perfil", consola)
        self.assertFalse(os.path.exists(os.path.join(self.ruta("m"), "decision-m.json")))
        med, _ = self.leer("m", "medicion.json")
        self.assertFalse(med["comparacion_9"]["identicas"])
        self.assertEqual([d["posicion"] for d in med["comparacion_9"]["distintas"]], [31])
        self.assertGreater(med["comparacion_9"]["max_diferencia_l2_norm"], 0)

    def test_distinta_fuera_de_las_9_no_detiene(self):
        servicio = ServicioV3(perturbar_llamada=lambda n, p: 1e-7 if (n, p) == (3, 4) else 0.0)
        codigo, consola = self.medir("m", TODO_LIMPIO, servicio=servicio)
        self.assertEqual(codigo, 0, consola)
        med, _ = self.leer("m", "medicion.json")
        self.assertTrue(med["comparacion_9"]["identicas"])
        self.assertFalse(med["comparacion_todas"]["identicas"])

    def test_regla_pura(self):
        self.assertEqual(mm.regla_6_6(False, 0, 36)["opcion"], "sin_perfil")
        self.assertTrue(mm.regla_6_6(False, 0, 36)["parada"])
        self.assertEqual(mm.regla_6_6(True, 5000, 9)["opcion"], "sin_perfil")
        self.assertEqual(mm.regla_6_6(True, 1200.01, 18)["opcion"], "B")
        self.assertEqual(mm.regla_6_6(True, 1200, 36)["opcion"], "C")

    def test_m_efectivo_5_5(self):
        self.assertEqual(mm.m_efectivo("sin_perfil", 9), {"m": 0, "m_pedido": 4, "reducido": True,
                                                           "motivo": "5.5: opcion sin_perfil, 9 + 4 > N_max 9; m baja a 0"})
        self.assertEqual(mm.m_efectivo("C", 18)["m"], 4)
        self.assertFalse(mm.m_efectivo("C", 18)["reducido"])
        self.assertEqual(mm.m_efectivo("sin_perfil", 18, 4)["m"], 4)
        self.assertEqual(mm.m_efectivo("sin_perfil", 18, 12)["m"], 9)


class Estimacion(unittest.TestCase):
    MEDIAS = {9: 100.0, 18: 200.0}

    def test_interpolacion_con_piso_t9(self):
        medias = {9: 100.0, 18: 190.0, 36: 370.0}
        self.assertEqual(mm.interpolar(medias, 9), 100.0)
        for n in (1, 5, 8):
            self.assertEqual(mm.interpolar(medias, n), 100.0)     # piso t(9) (48.4, duda 12)
        self.assertAlmostEqual(mm.interpolar(medias, 12), 130.0)
        self.assertAlmostEqual(mm.interpolar(medias, 27), 280.0)
        self.assertEqual(mm.interpolar(medias, 36), 370.0)
        with self.assertRaises(ValueError):
            mm.interpolar(medias, 37)
        with self.assertRaises(ValueError):
            mm.interpolar({}, 9)

    def test_medias(self):
        llamadas = [{"tamano": 9, "duracion_s": 90}, {"tamano": 9, "duracion_s": 110}, {"tamano": 18, "duracion_s": 200}]
        self.assertEqual(mm.medias_por_tamano(llamadas), {9: 100.0, 18: 200.0})

    def test_opcion_c_d2_y_margen(self):
        # Por brazo: base 13 (9 + extra [4, 6, 7, 9]) y perfil 18..30 (13): partes [18, 8];
        # t(18) + t(8) = 200 + 100 (piso); x 5 muestras = 1500 por brazo.
        e = mm.estimar(tabla_manual(), "C", 18, 4, self.MEDIAS)
        self.assertEqual(e["tandas"]["C1"]["partes"][0]["tamanos"], [18, 8])
        self.assertAlmostEqual(e["tandas"]["C1"]["llamadas_s"], 4 * 1500)
        self.assertEqual(e["tandas"]["C1"]["d2_s"], 2 * 100)     # 2 x t(9), solo en C1 (C101)
        self.assertEqual(e["tandas"]["C2"]["d2_s"], 0)
        self.assertEqual(e["tandas"]["C1"]["margen_s"], 900)
        self.assertAlmostEqual(e["tandas"]["C1"]["total_s"], 6000 + 200 + 900)
        self.assertAlmostEqual(e["tandas"]["C2"]["total_s"], 6000 + 900)
        self.assertAlmostEqual(e["total"]["total_s"], 12000 + 200 + 900)
        self.assertEqual(e["K"], 5)

    def test_opciones_a_y_b(self):
        t13 = 100 + 100 * 4 / 9                                    # sin perfil: una parte de 13
        a = mm.estimar(tabla_manual(), "A", 18, 4, self.MEDIAS)
        self.assertAlmostEqual(a["tandas"]["C1"]["llamadas_s"], 2 * 1500 + 2 * 5 * t13)
        self.assertEqual([x["perfil"] for x in a["tandas"]["C2"]["partes"]], [True, True, False, False])
        b = mm.estimar(tabla_manual(), "B", 18, 4, self.MEDIAS, perfil_b=["C103"])
        self.assertAlmostEqual(b["tandas"]["C2"]["llamadas_s"], 4 * 1500)
        self.assertAlmostEqual(b["tandas"]["C1"]["llamadas_s"], a["tandas"]["C1"]["llamadas_s"])

    def test_sin_perfil_n_max_9_m_0(self):
        e = mm.estimar(tabla_manual(), "sin_perfil", 9, 0, {9: 100.0})
        self.assertEqual(e["tandas"]["C1"]["partes"][0]["tamanos"], [9])
        self.assertAlmostEqual(e["tandas"]["C1"]["total_s"], 4 * 5 * 100 + 200 + 900)

    def test_par_que_falta_en_la_tabla(self):
        with self.assertRaisesRegex(ValueError, "C104"):
            mm.estimar(tabla_manual(("C101", "C102", "C103")), "C", 18, 4, self.MEDIAS)


class MedicionCorta(ConMedicion):
    def test_9_y_36_una_vez(self):
        for entradas, codigo_e, n_max, opcion, m in ((["limpio", "limpio"], 0, 36, "C", 4),
                                                    (["limpio", "REVISAR"], 0, 9, "sin_perfil", 0),
                                                    (["REVISAR"], 1, None, None, None),
                                                    (["limpio", "ABORTAR"], 1, None, None, None)):
            with self.subTest(entradas=entradas):
                carpeta = "c-" + "-".join(entradas)
                codigo, consola = self.medir(carpeta, entradas, "--tamanos", "9", "36", "--repeticiones", "1",
                                             duraciones=[100, 370])
                self.assertEqual(codigo, codigo_e, consola)
                self.assertEqual(self.tamanos_llamados(), [9, 36][:len(entradas)])
                self.assertEqual(self.input.call_count, len(entradas))
                if codigo_e == 0:
                    dec, h = self.leer(carpeta, "decision-m.json")
                    leida = v3.leer_decision_m(os.path.join(self.ruta(carpeta), "decision-m.json"), h)
                    self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), (opcion, n_max, m))
                    self.assertEqual((dec["tamanos"], dec["repeticiones"]), ([9, 36], 1))

    def test_tamanos_y_repeticiones_validos(self):
        for extra in (("--tamanos", "18", "36"), ("--tamanos", "36", "9"), ("--tamanos", "9", "9"),
                      ("--tamanos", "9", "10"), ("--tamanos", "9", "--repeticiones", "1"), ("--repeticiones", "3"),
                      ("--repeticiones", "0"), ("--m", "-1"), ("--m", "x")):
            with self.subTest(extra=extra):
                codigo, _ = self.medir("x", [], *extra)
                self.assertEqual(codigo, 2)
                self.get.assert_not_called()


class Rechazos(ConMedicion):
    def sin_servicio_ni_carpeta(self, carpeta="x"):
        self.get.assert_not_called()
        self.assertEqual(sum(self.servicio.llamadas.values()), 0)
        self.assertFalse(os.path.exists(self.ruta(carpeta)))

    def test_huella_de_la_frase(self):
        for h in ("0" * 64, "abc", self.h_frase[:-1]):
            with self.subTest(h=h):
                codigo, _ = self.main(self.argv_medicion("x", h_frase=h))
                self.assertEqual(codigo, 2)
                self.sin_servicio_ni_carpeta()

    def test_frase_que_tocan_los_detectores(self):
        for texto in (PALABRAS + " Mexico", PALABRAS + " méxico", PALABRAS + " mexicana", PALABRAS + " latino",
                      PALABRAS + " Latin America"):
            with self.subTest(texto=texto[-14:]):
                ruta, h = self.escribir("f2.txt", texto)
                codigo, consola = self.main(self.argv_medicion("x", frase=ruta, h_frase=h))
                self.assertEqual(codigo, 2)
                self.assertIn("la frase la toca el detector", consola)
                self.sin_servicio_ni_carpeta()

    def test_termino(self):
        ruta, h = self.escribir("f3.txt", PALABRAS + " camino")
        for argv in (self.argv_medicion("x", termino="sendero"), self.argv_medicion("x", termino="cami"),
                     self.argv_medicion("x", frase=ruta, h_frase=h)):
            with self.subTest(argv=argv[5]):
                codigo, consola = self.main(argv)
                self.assertEqual(codigo, 2)
                self.assertIn("--termino", consola)
                self.sin_servicio_ni_carpeta()

    def test_menos_de_45_tokens_es_parada(self):
        ruta, h = self.escribir("f4.txt", " ".join(PALABRAS.split()[:44]))
        codigo, consola = self.main(self.argv_medicion("x", frase=ruta, h_frase=h))
        self.assertEqual(codigo, 1)
        self.assertIn("PARADA: la frase tiene 44 tokens en user/content", consola)
        self.assertEqual(self.servicio.llamadas["/explain"], 0)
        self.assertFalse(os.path.exists(self.ruta("x")))

    def test_tabla_del_anclaje(self):
        ruta, h = self.escribir("t2.json", json.dumps(tabla_manual(("C101", "C102", "C103"))))
        for argv in (self.argv_medicion("x", h_tabla="0" * 64), self.argv_medicion("x", tabla=ruta, h_tabla=h)):
            with self.subTest():
                codigo, _ = self.main(argv)
                self.assertEqual(codigo, 2)
                self.sin_servicio_ni_carpeta()

    def test_carpeta_existente(self):
        os.makedirs(self.ruta("x"))
        codigo, _ = self.main(self.argv_medicion("x"))
        self.assertEqual(codigo, 2)
        self.get.assert_not_called()

    def test_no_acepta_entrada_ni_importa_el_cargador(self):
        codigo, _ = self.main(self.argv_medicion("x") + ["--entrada", "data/x.json"])
        self.assertEqual(codigo, 2)
        self.sin_servicio_ni_carpeta()
        codigo_py = ("import sys; sys.path.insert(0, sys.argv[1]); import medicion_m_v3; "
                     "print('piloto_m1_v3' in sys.modules, 'cargador_db' in sys.modules)")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", codigo_py, DIR_SCRIPTS], capture_output=True,
                           text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), "True False", r.stderr)
        with open(os.path.join(DIR_SCRIPTS, "medicion_m_v3.py"), encoding="utf-8") as f:
            fuente = f.read()
        self.assertNotIn("cargador_db", fuente)
        self.assertNotIn("cargar_fuente", fuente)


class Derivacion(ConMedicion):
    def derivar(self, origen, h, salida, *extra):
        return self.main(["--derivar-sin-perfil", origen, "--decision-sha256", h, "--salida", salida, *extra])

    def test_derivado_de_una_medicion(self):
        codigo, _ = self.medir("m", TODO_LIMPIO)
        self.assertEqual(codigo, 0)
        origen = os.path.join(self.ruta("m"), "decision-m.json")
        _, h = self.leer("m", "decision-m.json")
        codigo, consola = self.derivar(origen, h, self.ruta("sin-perfil.json"))
        self.assertEqual(codigo, 0, consola)
        with open(self.ruta("sin-perfil.json"), "rb") as f:
            datos = f.read()
        h2 = hashlib.sha256(datos).hexdigest()
        self.assertIn(f"sha256={h2}", consola)
        self.assertTrue(consola.rstrip().endswith("derivacion ctrl-v3-7b OK"))
        d = v3.leer_decision_m(self.ruta("sin-perfil.json"), h2)
        self.assertEqual((d["opcion"], d["n_max"], d["m"]), ("sin_perfil", 36, 4))
        self.assertEqual(d["contenido"]["origen"], {"sha256": h, "opcion": "C"})
        self.assertIn("D2 (8.2) fallo en C1", d["contenido"]["motivo"])
        self.assertEqual(self.servicio.llamadas["/explain"], 0)   # la derivacion no llama al servicio

    def test_derivado_de_n_max_18(self):
        origen, h = escribir_decision(self.tmp.name, {"opcion": "B", "n_max": 18, "m": 4})
        codigo, _ = self.derivar(origen, h, self.ruta("d.json"))
        self.assertEqual(codigo, 0)
        with open(self.ruta("d.json"), "rb") as f:
            h2 = hashlib.sha256(f.read()).hexdigest()
        d = v3.leer_decision_m(self.ruta("d.json"), h2)
        self.assertEqual((d["opcion"], d["n_max"], d["m"]), ("sin_perfil", 18, 4))

    def test_rechazos(self):
        origen, h = escribir_decision(self.tmp.name, {"opcion": "C", "n_max": 36, "m": 4})
        with open(self.ruta("ya.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.assertEqual(self.derivar(origen, h, self.ruta("ya.json"))[0], 2)
        with open(self.ruta("ya.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "{}")
        self.assertEqual(self.derivar(origen, "0" * 64, self.ruta("n1.json"))[0], 2)
        self.assertEqual(self.derivar(origen, h, self.ruta("n2.json"), "--frase", self.frase)[0], 2)
        self.assertEqual(self.main(["--derivar-sin-perfil", origen, "--decision-sha256", h])[0], 2)
        self.assertEqual(self.main(self.argv_medicion("x") + ["--salida", self.ruta("n3.json")])[0], 2)
        for n in ("n1.json", "n2.json", "n3.json"):
            self.assertFalse(os.path.exists(self.ruta(n)))
        malo, h_malo = escribir_decision(self.tmp.name, {"opcion": "C", "n_max": 10, "m": 4}, nombre="malo.json")
        self.assertEqual(self.derivar(malo, h_malo, self.ruta("n4.json"))[0], 2)


@unittest.skipUnless(hasattr(os, "openpty"), "sin pty en esta plataforma")
class DescarteEnTerminal(ConMedicion):
    """La palabra tecleada mientras corre la llamada no cuenta: con terminal se descarta antes del
    prompt, se avisa y se pide de nuevo. Sin terminal (pipes, pruebas) todo sigue igual."""

    def pty(self):
        maestro, esclavo = os.openpty()
        self.addCleanup(os.close, maestro)
        entrada = os.fdopen(esclavo, "rb", buffering=0)
        self.addCleanup(entrada.close)
        return maestro, entrada

    def pendiente(self, entrada):
        return bool(select.select([entrada.fileno()], [], [], 0)[0])

    def test_terminal_con_linea_pendiente_la_descarta(self):
        maestro, entrada = self.pty()
        os.write(maestro, b"limpio\n")
        self.assertTrue(self.pendiente(entrada))
        self.assertIs(mm.descartar_pendiente(entrada), True)
        self.assertFalse(self.pendiente(entrada))
        self.assertIs(mm.descartar_pendiente(entrada), False)

    def test_terminal_texto_sin_enter_se_descarta_sin_aviso(self):
        maestro, entrada = self.pty()
        os.write(maestro, b"limp")
        self.assertIs(mm.descartar_pendiente(entrada), False)   # select no lo ve en modo canonico
        os.write(maestro, b"io\n")
        self.assertEqual(entrada.read(16), b"io\n")             # "limp" se descarto

    def test_sin_terminal_no_toca_la_entrada(self):
        r, w = os.pipe()
        os.write(w, b"limpio\n")
        os.close(w)
        with os.fdopen(r, "rb") as tubo:
            self.assertIsNone(mm.descartar_pendiente(tubo))
            self.assertEqual(tubo.read(), b"limpio\n")
        self.assertIsNone(mm.descartar_pendiente(io.StringIO("limpio\n")))

    def test_pausa_avisa_y_vuelve_a_pedir(self):
        consola = []
        leer = mock.Mock(side_effect=["limpio"])
        reg, c = mm.pedir_pausa(0, (9, 18), leer=leer, escribir=consola.append, reloj=lambda: "h",
                                descartar=mock.Mock(side_effect=[True]))
        self.assertEqual(leer.call_count, 1)
        self.assertEqual(sum("AVISO: se descarto lo tecleado antes de la pausa 1" in x for x in consola), 1)
        self.assertEqual((reg["palabra"], reg["descarte"], c["accion"]), ("limpio", True, "sigue"))
        # Tras una entrada no valida se vuelve a descartar antes de leer otra vez.
        descartar = mock.Mock(side_effect=[False, False])
        reg, _ = mm.pedir_pausa(1, (9, 18), leer=mock.Mock(side_effect=["ok", "limpio"]), escribir=consola.append,
                                reloj=lambda: "h", descartar=descartar)
        self.assertEqual(descartar.call_count, 2)
        self.assertEqual((reg["descarte"], reg["entradas_invalidas"]), (False, 1))

    def test_medicion_con_terminal_descarta_en_la_pausa_1(self):
        maestro, entrada = self.pty()
        os.write(maestro, b"limpio\n")             # tecleado durante la llamada de 9
        with mock.patch("sys.stdin", entrada):
            codigo, consola = self.medir("t", ["limpio", "limpio"], "--tamanos", "9", "18", "--repeticiones", "1",
                                         duraciones=[100, 190])
        self.assertEqual(codigo, 0, consola)
        self.assertFalse(self.pendiente(entrada))
        self.assertEqual(consola.count("AVISO: se descarto lo tecleado antes de la pausa"), 1)
        self.assertIn("AVISO: se descarto lo tecleado antes de la pausa 1", consola)
        self.assertEqual(self.input.call_count, 2)
        dec, h = self.leer("t", "decision-m.json")
        self.assertEqual([(p["pausa"], p["palabra"], p["descarte"]) for p in dec["pausas"]],
                         [(1, "limpio", True), (2, "limpio", False)])
        leida = v3.leer_decision_m(os.path.join(self.ruta("t"), "decision-m.json"), h)
        self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), ("C", 18, 4))
        med, _ = self.leer("t", "medicion.json")
        self.assertEqual([p["descarte"] for p in med["pausas"]], [True, False])

    def test_medicion_sin_terminal_igual_que_antes(self):
        with mock.patch("sys.stdin", io.StringIO("")):
            codigo, consola = self.medir("p", ["limpio", "limpio"], "--tamanos", "9", "18", "--repeticiones", "1",
                                         duraciones=[100, 190])
        self.assertEqual(codigo, 0, consola)
        self.assertNotIn("AVISO", consola)
        self.assertEqual(self.input.call_count, 2)
        dec, h = self.leer("p", "decision-m.json")
        self.assertEqual([p["descarte"] for p in dec["pausas"]], [None, None])
        self.assertEqual(v3.leer_decision_m(os.path.join(self.ruta("p"), "decision-m.json"), h)["opcion"], "C")

    def test_piloto_acepta_pausas_con_y_sin_descarte(self):
        base = {"formato": mm.FORMATO_DECISION, "criterio": v3.CRITERIO_V3, "opcion": "C", "n_max": 18, "m": 4}
        sin = [{"pausa": 1, "tras_tamano": 9, "palabra": "limpio", "hora": "h"},
               {"pausa": 2, "tras_tamano": 18, "palabra": "limpio", "hora": "h"}]   # como m-corta-1
        con = [dict(p, descarte=d) for p, d in zip(sin, (True, False))]
        for nombre, pausas in (("sin.json", sin), ("con.json", con)):
            with self.subTest(nombre=nombre):
                ruta, h = escribir_decision(self.tmp.name, dict(base, pausas=pausas), nombre=nombre)
                leida = v3.leer_decision_m(ruta, h)
                self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), ("C", 18, 4))
                self.assertEqual(leida["contenido"]["pausas"], pausas)


# ---------------------------------------------------------------------------
# Tandas, par de D2 y nombre como parametros (ctrl-v7-7b)
# ---------------------------------------------------------------------------
TANDAS_V7 = (("C1", ("C107", "C108", "C109", "C110")), ("C2", ("C196", "C198", "C111", "C112")))
ARGV_V7 = ["--tanda", "C1", "C107", "C108", "C109", "C110", "--tanda", "C2", "C196", "C198", "C111", "C112",
           "--par-d2", "C107", "--nombre", "ctrl-v7-7b"]
CLAVES_DECISION = {"anclaje_sha256", "criterio", "estimacion", "formato", "frase_sha256", "m", "m_efectivo",
                   "max_diferencia_l2_norm_9", "medicion_sha256", "n_max", "nombre", "nueve_identicas", "opcion",
                   "pausas", "perfil_b", "regla_6_6", "repeticiones", "tamanos", "termino", "tiempos"}
CLAVES_MEDICION = {"anclaje_sha256", "comparacion_9", "comparacion_todas", "criterio", "estimacion",
                   "explain_frente_a_extract", "extras", "formato", "frase_sha256", "llamadas", "m_efectivo",
                   "medias_s", "n_max", "n_tokens_tramo", "nombre", "nueve", "parada", "pausas", "regla_6_6",
                   "repeticiones", "tamanos", "termino", "token_ids"}


def serializar(obj):
    """Igual que escribir_nuevo."""
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


class ConTabla8(ConMedicion):
    def setUp(self):
        super().setUp()
        self.tabla8, self.h_tabla8 = self.escribir("tabla8.json", json.dumps(tabla_anclaje_8()))

    def medir8(self, carpeta, entradas, *extra, tabla=None, h_tabla=None, **kw):
        argv = self.argv_medicion(carpeta, tabla=tabla or self.tabla8, h_tabla=h_tabla or self.h_tabla8)
        return self.main(argv + list(extra), entradas, **kw)

    def bytes_de(self, carpeta, nombre):
        with open(os.path.join(self.ruta(carpeta), nombre), "rb") as f:
            return f.read()

    def sin_servicio_ni_carpeta(self, carpeta="x"):
        self.get.assert_not_called()
        self.assertEqual(sum(self.servicio.llamadas.values()), 0)
        self.assertFalse(os.path.exists(self.ruta(carpeta)))


class TandasParametro(ConTabla8):
    def test_v7_tandas_par_d2_y_nombre(self):
        codigo, consola = self.medir8("m", TODO_LIMPIO, *ARGV_V7)
        self.assertEqual(codigo, 0, consola)
        # Opcion C, N_max 36: por brazo una llamada de 26 (base 13 + perfil 18..30); t(26) = 270;
        # 4 pares x 2 brazos x 5 x 270 = 10800 por tanda; D2 (2 x t(9) = 200) solo en C1.
        self.assertIn("estimacion C1 (C107 C108 C109 C110): llamadas 10800 s + D2 200 s + margen 900 s = 11900 s",
                      consola)
        self.assertIn("estimacion C2 (C196 C198 C111 C112): llamadas 10800 s + D2 0 s + margen 900 s = 11700 s",
                      consola)
        self.assertTrue(consola.rstrip().endswith("medicion ctrl-v7-7b OK"))
        self.assertNotIn("ctrl-v3-7b", consola)
        dec, h = self.leer("m", "decision-m.json")
        med, _ = self.leer("m", "medicion.json")
        tandas = [["C1", ["C107", "C108", "C109", "C110"]], ["C2", ["C196", "C198", "C111", "C112"]]]
        for x in (dec, med):
            self.assertEqual((x["nombre"], x["tandas"], x["par_d2"]), ("ctrl-v7-7b", tandas, "C107"))
        self.assertEqual(set(dec) - CLAVES_DECISION, {"tandas", "par_d2"})
        self.assertEqual(set(med) - CLAVES_MEDICION, {"tandas", "par_d2"})
        leida = v3.leer_decision_m(os.path.join(self.ruta("m"), "decision-m.json"), h)
        self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), ("C", 36, 4))

    def test_rechazos_de_argumentos_sin_servicio(self):
        for extra in (("--tanda", "C1"), ("--tanda", "X1", "C107"), ("--tanda", "c1", "C107"),
                      ("--tanda", "C1", "C107", "--tanda", "C1", "C108"),
                      ("--tanda", "C1", "C107", "--tanda", "C2", "C107"), ("--tanda", "C1", "C107", "C107"),
                      ("--tanda", "C1", "c107"), ("--tanda", "C1", "C1077"),
                      ("--par-d2", "C104"), ("--par-d2", "x"),
                      ("--tanda", "C1", "C107", "C108", "--par-d2", "C108"),
                      ("--nombre", "Ctrl-v7"), ("--nombre", ""), ("--nombre", "a" * 41), ("--nombre", "ctrl v7")):
            with self.subTest(extra=extra):
                codigo, _ = self.medir8("x", [], *extra)
                self.assertEqual(codigo, 2)
                self.sin_servicio_ni_carpeta()

    def test_par_d2_que_no_es_el_primero_de_la_primera_tanda(self):
        # Tablas que cuadran: sin la comprobacion de --par-d2, la medicion llegaria al servicio.
        for nombre, argv in (("v7", self.argv_medicion("x", tabla=self.tabla8, h_tabla=self.h_tabla8)
                              + ARGV_V7[:12] + ["--par-d2", "C108"]),
                             ("omision", self.argv_medicion("x") + ["--par-d2", "C104"])):
            with self.subTest(caso=nombre):
                codigo, consola = self.main(argv, TODO_LIMPIO)
                self.assertEqual(codigo, 2, consola)
                self.assertIn("debe ser el primer id de la primera tanda", consola)
                self.sin_servicio_ni_carpeta()

    def test_tabla_que_no_cuadra_con_las_tandas(self):
        sin_c112 = {k: v for k, v in tabla_anclaje_8().items()}
        sin_c112["pares"] = {k: v for k, v in sin_c112["pares"].items() if k != "C112"}
        sin_c112["pares_orden"] = [i for i in PARES_ORDEN_8 if i != "C112"]
        sin_orden = tabla_anclaje_8()
        del sin_orden["pares_orden"]
        casos = (
            ("sobra", tabla_anclaje_8(), ARGV_V7[:10] + ["C111"] + ARGV_V7[12:], "pares fuera de las tandas: ['C112']"),
            ("falta", sin_c112, ARGV_V7, "no trae ['C112']"),
            ("sin pares_orden", sin_orden, ARGV_V7, "no trae pares_orden"),
            ("orden", tabla_anclaje_8(), ["--tanda", "C1", "C108", "C107", "C109", "C110"] + ARGV_V7[6:12]
             + ["--par-d2", "C108"], "la tanda C1 (C108 C107 C109 C110) no sigue el orden de pares_orden"),
            ("por omision", tabla_anclaje_8(), [], "no trae ['C101', 'C104', 'C102', 'C103']"),
        )
        for nombre, tabla, extra, mensaje in casos:
            with self.subTest(caso=nombre):
                ruta, h = self.escribir(f"t-{nombre}.json", json.dumps(tabla))
                codigo, consola = self.medir8("x", [], *extra, tabla=ruta, h_tabla=h)
                self.assertEqual(codigo, 2, consola)
                self.assertIn(mensaje, consola)
                self.sin_servicio_ni_carpeta()

    def test_derivacion_con_nombre(self):
        origen, h = escribir_decision(self.tmp.name, {"opcion": "C", "n_max": 36, "m": 4})
        codigo, consola = self.main(["--derivar-sin-perfil", origen, "--decision-sha256", h, "--salida",
                                     self.ruta("d.json"), "--nombre", "ctrl-v7-7b"])
        self.assertEqual(codigo, 0, consola)
        self.assertTrue(consola.rstrip().endswith("derivacion ctrl-v7-7b OK"))
        for extra in (("--tanda", "C1", "C107"), ("--par-d2", "C101"), ("--nombre", "X")):
            with self.subTest(extra=extra):
                codigo, _ = self.main(["--derivar-sin-perfil", origen, "--decision-sha256", h, "--salida",
                                       self.ruta("d2.json"), *extra])
                self.assertEqual(codigo, 2)
                self.assertFalse(os.path.exists(self.ruta("d2.json")))


class EstimacionTandas(unittest.TestCase):
    MEDIAS = {9: 100.0, 18: 200.0}

    def test_v7_sin_perfil_partes_de_13_y_d2_en_su_tanda(self):
        t13 = 100 + 100 * 4 / 9
        e = mm.estimar(tabla_anclaje_8(), "sin_perfil", 18, 4, self.MEDIAS, tandas_ids=TANDAS_V7, par_d2="C107")
        self.assertEqual(list(e["tandas"]), ["C1", "C2"])
        self.assertEqual(e["tandas"]["C1"]["pares"], ["C107", "C108", "C109", "C110"])
        partes = [p["tamanos"] for x in e["tandas"].values() for p in x["partes"]]
        self.assertEqual(partes, [[13]] * 16)
        self.assertEqual(sum(5 * len(p) for p in partes[:8]) + 2, 42)   # /explain de C1 con D2
        self.assertEqual(sum(5 * len(p) for p in partes[8:]), 40)
        self.assertAlmostEqual(e["tandas"]["C1"]["llamadas_s"], 4 * 2 * 5 * t13)
        self.assertEqual((e["tandas"]["C1"]["d2_s"], e["tandas"]["C2"]["d2_s"]), (200, 0))
        otra = mm.estimar(tabla_anclaje_8(), "sin_perfil", 18, 4, self.MEDIAS, tandas_ids=TANDAS_V7, par_d2="C196")
        self.assertEqual((otra["tandas"]["C1"]["d2_s"], otra["tandas"]["C2"]["d2_s"]), (0, 200))

    def test_parametros_explicitos_iguales_a_la_omision(self):
        base = mm.estimar(tabla_manual(), "C", 18, 4, self.MEDIAS, perfil_b=["C103"])
        explicita = mm.estimar(tabla_manual(), "C", 18, 4, self.MEDIAS, perfil_b=["C103"],
                               tandas_ids=(("C1", ("C101", "C104")), ("C2", ("C102", "C103"))), par_d2="C101")
        self.assertEqual(serializar(base), serializar(explicita))
        self.assertEqual(mm.TANDAS_D1, (("C1", ("C101", "C104")), ("C2", ("C102", "C103"))))
        self.assertEqual((mm.PAR_D2, mm.NOMBRE), ("C101", "ctrl-v3-7b"))


class PorOmisionIgual(ConTabla8):
    def tabla_manual_con_orden(self):
        t = tabla_manual()
        t["pares_orden"] = ["C101", "C102", "C103", "C104"]
        return self.escribir("tabla-orden.json", json.dumps(t))

    def test_sin_opciones_las_claves_de_siempre(self):
        codigo, consola = self.medir("m", TODO_LIMPIO)
        self.assertEqual(codigo, 0, consola)
        dec, _ = self.leer("m", "decision-m.json")
        med, _ = self.leer("m", "medicion.json")
        self.assertEqual(set(dec), CLAVES_DECISION)
        self.assertEqual(set(med), CLAVES_MEDICION)
        self.assertEqual(dec["nombre"], "ctrl-v3-7b")

    def test_omision_explicita_misma_decision_salvo_el_registro_de_tandas(self):
        ruta, h = self.tabla_manual_con_orden()
        explicitos = ["--tanda", "C1", "C101", "C104", "--tanda", "C2", "C102", "C103", "--par-d2", "C101",
                      "--nombre", "ctrl-v3-7b"]
        resultados = {}
        for carpeta, extra in (("a", []), ("b", explicitos)):
            codigo, consola = self.medir8(carpeta, TODO_LIMPIO, *extra, tabla=ruta, h_tabla=h)
            self.assertEqual(codigo, 0, consola)
            resultados[carpeta] = self.leer(carpeta, "decision-m.json")[0]
        a, b = resultados["a"], resultados["b"]
        self.assertEqual(set(b) - set(a), {"tandas", "par_d2"})
        for clave in ("opcion", "n_max", "m", "m_efectivo", "regla_6_6", "estimacion", "nombre", "perfil_b",
                      "anclaje_sha256", "frase_sha256", "tamanos", "repeticiones"):
            self.assertEqual(a[clave], b[clave], clave)


class DecisionPura(ConTabla8):
    def comprobar(self, carpeta, perfil_b=()):
        med = self.bytes_de(carpeta, "medicion.json")
        h_med = hashlib.sha256(med).hexdigest()
        reconstruida = mm.construir_decision(json.loads(med.decode("utf-8")), h_med, perfil_b)
        self.assertEqual(serializar(reconstruida), self.bytes_de(carpeta, "decision-m.json"))

    def test_misma_decision_byte_a_byte(self):
        for carpeta, extra, perfil_b in (("a", [], ()), ("b", ["--perfil-b", "C103"], ("C103",))):
            with self.subTest(carpeta=carpeta):
                codigo, consola = self.medir(carpeta, TODO_LIMPIO, *extra)
                self.assertEqual(codigo, 0, consola)
                self.comprobar(carpeta, perfil_b)
        codigo, consola = self.medir8("c", TODO_LIMPIO, *ARGV_V7)
        self.assertEqual(codigo, 0, consola)
        self.comprobar("c")

    def test_con_revisar_y_medicion_corta(self):
        codigo, consola = self.medir("r", ["limpio", "REVISAR"])
        self.assertEqual(codigo, 0, consola)
        self.comprobar("r")


# ---------------------------------------------------------------------------
# Opcion aplicada por decision del usuario (ctrl-v7-7b)
# ---------------------------------------------------------------------------
MOTIVO = "decision del usuario 2026-11-10"
ARGV_USUARIO = ["--opcion-usuario", "sin_perfil", "--motivo-usuario", MOTIVO]


class DecisionUsuario(ConTabla8):
    def test_todo_en_orden_aplica_sin_perfil(self):
        codigo, consola = self.medir8("u", TODO_LIMPIO, *ARGV_V7, *ARGV_USUARIO)
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(self.tamanos_llamados(), [9, 9, 18, 18, 27, 27, 36, 36])   # M completa
        self.assertIn(f"regla 6.6: opcion_derivada=C (6.6: todo en orden)  opcion_aplicada=sin_perfil "
                      f"(decision del usuario: {MOTIVO})  N_max=36  m=4", consola)
        # Sin perfil: por brazo una llamada de 13; t(13) = 100 + 90 * 4 / 9 = 140; 4 x 2 x 5 x 140 = 5600.
        self.assertIn("estimacion C1 (C107 C108 C109 C110): llamadas 5600 s + D2 200 s + margen 900 s = 6700 s",
                      consola)
        self.assertIn("estimacion C2 (C196 C198 C111 C112): llamadas 5600 s + D2 0 s + margen 900 s = 6500 s",
                      consola)
        self.assertTrue(consola.rstrip().endswith("medicion ctrl-v7-7b OK"))
        dec, h = self.leer("u", "decision-m.json")
        self.assertEqual((dec["opcion"], dec["opcion_derivada"], dec["regla_6_6"]["opcion"]), ("sin_perfil", "C", "C"))
        self.assertEqual(dec["decision_usuario"], {"opcion": "sin_perfil", "motivo": MOTIVO})
        self.assertFalse(dec["m_efectivo"]["reducido"])
        self.assertEqual(set(dec) - CLAVES_DECISION, {"tandas", "par_d2", "decision_usuario", "opcion_derivada"})
        partes = [p["tamanos"] for x in dec["estimacion"]["tandas"].values() for p in x["partes"]]
        self.assertEqual(partes, [[13]] * 16)
        self.assertTrue(all(not p["perfil"] for x in dec["estimacion"]["tandas"].values() for p in x["partes"]))
        leida = v3.leer_decision_m(os.path.join(self.ruta("u"), "decision-m.json"), h)
        self.assertEqual((leida["opcion"], leida["n_max"], leida["m"]), ("sin_perfil", 36, 4))
        med, _ = self.leer("u", "medicion.json")
        self.assertEqual(med["decision_usuario"], dec["decision_usuario"])
        self.assertEqual(med["regla_6_6"]["opcion"], "C")
        med_b = self.bytes_de("u", "medicion.json")
        reconstruida = mm.construir_decision(json.loads(med_b.decode("utf-8")), hashlib.sha256(med_b).hexdigest())
        self.assertEqual(serializar(reconstruida), self.bytes_de("u", "decision-m.json"))

    def test_opcion_derivada_b_y_sin_perfil(self):
        for carpeta, entradas, duraciones, derivada, n_max, m in (
                ("b", TODO_LIMPIO, [100, 100, 190, 190, 280, 280, 370, 1300], "B", 36, 4),
                ("r", ["limpio", "REVISAR"], DURACIONES, "sin_perfil", 9, 0)):
            with self.subTest(derivada=derivada):
                codigo, consola = self.medir8(carpeta, entradas, *ARGV_V7, *ARGV_USUARIO, duraciones=duraciones)
                self.assertEqual(codigo, 0, consola)
                dec, h = self.leer(carpeta, "decision-m.json")
                self.assertEqual((dec["opcion"], dec["opcion_derivada"], dec["n_max"], dec["m"]),
                                 ("sin_perfil", derivada, n_max, m))
                self.assertEqual(v3.leer_decision_m(os.path.join(self.ruta(carpeta), "decision-m.json"), h)["opcion"],
                                 "sin_perfil")

    def test_parada_sin_decision(self):
        codigo, consola = self.medir8("p", ["ABORTAR"], *ARGV_V7, *ARGV_USUARIO)
        self.assertEqual(codigo, 1)
        self.assertIn("PARADA", consola)
        self.assertFalse(os.path.exists(os.path.join(self.ruta("p"), "decision-m.json")))
        self.assertNotIn("medicion ctrl-v7-7b OK", consola)

    def test_rechazos_sin_servicio(self):
        for extra in (("--opcion-usuario", "sin_perfil"), ("--motivo-usuario", MOTIVO),
                      ("--opcion-usuario", "C", "--motivo-usuario", MOTIVO),
                      ("--opcion-usuario", "sin_perfil", "--motivo-usuario", ""),
                      ("--opcion-usuario", "sin_perfil", "--motivo-usuario", "   "),
                      ("--opcion-usuario", "sin_perfil", "--motivo-usuario", "a" * 201),
                      ("--opcion-usuario", "sin_perfil", "--motivo-usuario", "con # almohadilla"),
                      ("--opcion-usuario", "sin_perfil", "--motivo-usuario", "dos\nlineas"),
                      ("--opcion-usuario", "sin_perfil", "--motivo-usuario", "con\ttabulador")):
            with self.subTest(extra=extra):
                codigo, _ = self.medir8("x", [], *ARGV_V7, *extra)
                self.assertEqual(codigo, 2)
                self.sin_servicio_ni_carpeta()
        codigo, _ = self.medir8("y", ["ABORTAR"], *ARGV_V7, "--opcion-usuario", "sin_perfil",
                                "--motivo-usuario", "a" * 200)
        self.assertEqual(codigo, 1)   # 200 caracteres se admiten: llega a medir y para en la pausa 1
        self.assertEqual(self.servicio.llamadas["/explain"], 2)
        origen, h = escribir_decision(self.tmp.name, {"opcion": "C", "n_max": 36, "m": 4})
        codigo, _ = self.main(["--derivar-sin-perfil", origen, "--decision-sha256", h, "--salida", self.ruta("d.json"),
                               *ARGV_USUARIO])
        self.assertEqual(codigo, 2)
        self.assertFalse(os.path.exists(self.ruta("d.json")))


# ---------------------------------------------------------------------------
# Huella sin --k (Parte B, plan v2, seccion 3): fijada con el codigo de 0f8fa03 antes de --k
# ---------------------------------------------------------------------------
HORA_FIJA = "2026-01-01T00:00:00Z"
HUELLAS_SIN_K = {
    "omision": {"decision-m.json": "7a6ffa8f9d199f6e7a38f6e54a9bb1f0c567983f371440f703ea7896ddd46888",
                "medicion.json": "e25938806b7d1cfaaac62b3e60f0003ce2b517ff06394b9516264675fd89d305",
                "consola": "1e9e8333c4f5a605f4af3d960401c818f7970bf97f9b46cb65fb086b34502e22"},
    "v7_usuario": {"decision-m.json": "e8d45d5586a759ca96f92a85748e185da101aeceb245c102e5ffc101a9491baf",
                   "medicion.json": "eaefeba02d798069ac2ca207e40818c40bd16d904fbdce96e65d47b52a1bbeee",
                   "consola": "059ecf544b7597245f6c14a35bf12e572bc90bb55f4d503d2313b0388bddfeba"},
}


class HuellaSinK(ConTabla8):
    """Sin --k, medicion.json, decision-m.json y la consola (con la carpeta temporal sustituida)
    salen byte a byte iguales a los del codigo de 0f8fa03. La hora de las pausas y la entrada sin
    terminal se fijan para que la huella no dependa del reloj ni de quien corre las pruebas."""

    def correr(self, caso):
        with mock.patch.object(v3, "ahora_iso", return_value=HORA_FIJA), mock.patch("sys.stdin", io.StringIO("")):
            if caso == "omision":
                return self.medir("m", TODO_LIMPIO)
            return self.medir8("m", TODO_LIMPIO, *ARGV_V7, *ARGV_USUARIO)

    def test_byte_a_byte_igual_que_antes_de_k(self):
        for caso, esperadas in HUELLAS_SIN_K.items():
            with self.subTest(caso=caso):
                codigo, consola = self.correr(caso)
                self.assertEqual(codigo, 0, consola)
                for nombre in ("decision-m.json", "medicion.json"):
                    self.assertEqual(hashlib.sha256(self.bytes_de("m", nombre)).hexdigest(), esperadas[nombre], nombre)
                normalizada = consola.replace(self.tmp.name, "<TMP>").encode("utf-8")
                self.assertEqual(hashlib.sha256(normalizada).hexdigest(), esperadas["consola"])
                dec, _ = self.leer("m", "decision-m.json")
                self.assertEqual(dec["estimacion"]["K"], 5)
            self.tmp.cleanup()
            self.setUp()

    def test_k_5_explicito_igual_que_sin_k(self):
        with mock.patch.object(v3, "ahora_iso", return_value=HORA_FIJA), mock.patch("sys.stdin", io.StringIO("")):
            codigo, consola = self.medir8("m", TODO_LIMPIO, *ARGV_V7, *ARGV_USUARIO, "--k", "5")
        self.assertEqual(codigo, 0, consola)
        for nombre in ("decision-m.json", "medicion.json"):
            self.assertEqual(hashlib.sha256(self.bytes_de("m", nombre)).hexdigest(),
                             HUELLAS_SIN_K["v7_usuario"][nombre], nombre)


class KEnM(ConTabla8):
    """--k (plan v2, seccion 3): solo llamadas_s y estimacion.K cambian; D2, margen y partes no."""

    def estimacion(self, carpeta, *extra):
        with mock.patch.object(v3, "ahora_iso", return_value=HORA_FIJA), mock.patch("sys.stdin", io.StringIO("")):
            codigo, consola = self.medir8(carpeta, TODO_LIMPIO, *ARGV_V7, *ARGV_USUARIO, *extra)
        self.assertEqual(codigo, 0, consola)
        dec, h = self.leer(carpeta, "decision-m.json")
        med, _ = self.leer(carpeta, "medicion.json")
        self.assertEqual(dec["estimacion"], med["estimacion"])
        self.assertEqual(v3.leer_decision_m(os.path.join(self.ruta(carpeta), "decision-m.json"), h)["m"], 4)
        return dec["estimacion"], consola

    def test_k_8_multiplica_las_llamadas_por_8_5(self):
        e5, _ = self.estimacion("k5")
        e8, consola8 = self.estimacion("k8", "--k", "8")
        self.assertEqual((e5["K"], e8["K"]), (5, 8))
        for nombre in ("C1", "C2"):
            a, b = e5["tandas"][nombre], e8["tandas"][nombre]
            self.assertAlmostEqual(b["llamadas_s"], a["llamadas_s"] * 8 / 5, delta=1e-12 * a["llamadas_s"] * 8 / 5)
            self.assertEqual((b["d2_s"], b["margen_s"], b["partes"], b["pares"]),
                             (a["d2_s"], a["margen_s"], a["partes"], a["pares"]))
            self.assertAlmostEqual(b["total_s"], b["llamadas_s"] + b["d2_s"] + b["margen_s"])
        self.assertEqual((e8["total"]["d2_s"], e8["total"]["margen_s"]), (e5["total"]["d2_s"], e5["total"]["margen_s"]))
        # Sin perfil: por brazo una llamada de 13; t(13) = 140; 4 x 2 x 8 x 140 = 8960 por tanda.
        self.assertIn("estimacion C1 (C107 C108 C109 C110): llamadas 8960 s + D2 200 s + margen 900 s = 10060 s",
                      consola8)
        self.assertIn("estimacion C2 (C196 C198 C111 C112): llamadas 8960 s + D2 0 s + margen 900 s = 9860 s",
                      consola8)
        self.assertTrue(consola8.rstrip().endswith("medicion ctrl-v7-7b OK"))

    def test_estimar_con_k_8(self):
        medias = {9: 100.0, 18: 200.0}
        e5 = mm.estimar(tabla_anclaje_8(), "sin_perfil", 18, 4, medias, tandas_ids=TANDAS_V7, par_d2="C107")
        e8 = mm.estimar(tabla_anclaje_8(), "sin_perfil", 18, 4, medias, k=8, tandas_ids=TANDAS_V7, par_d2="C107")
        self.assertEqual((e5["K"], e8["K"]), (5, 8))
        self.assertAlmostEqual(e8["total"]["llamadas_s"], e5["total"]["llamadas_s"] * 8 / 5)

    def test_k_invalido_o_con_derivacion_sin_servicio(self):
        for valor in ("6", "0", "10", "x", "8.0"):
            with self.subTest(k=valor):
                codigo, _ = self.medir8("x", [], "--k", valor)
                self.assertEqual(codigo, 2)
                self.sin_servicio_ni_carpeta()
        origen, h = escribir_decision(self.tmp.name, {"opcion": "C", "n_max": 36, "m": 4})
        codigo, consola = self.main(["--derivar-sin-perfil", origen, "--decision-sha256", h, "--salida",
                                     self.ruta("d.json"), "--k", "8"])
        self.assertEqual(codigo, 2)
        self.assertIn("--k", consola)
        self.assertFalse(os.path.exists(self.ruta("d.json")))


class DispositivoCuda(ConMedicion):
    """F3 (D7): M acepta --dispositivo cuda (NO VERIFICADO) y lo pasa a verificar_health."""

    def test_cuda_llega_a_health_y_la_medicion_corre(self):
        health_cuda = {**HEALTH, "verbalizer_device": "cuda:0", "reconstructor_device": "cuda:0",
                       "source_device": "cuda:0", "verbalizer_quantization": None,
                       "verbalizer_kv_cache_dtype": None, "reconstructor_fp8": False, "reconstructor_int4": False,
                       "source_fp8": False}
        with mock.patch.object(sys.modules[__name__], "HEALTH", health_cuda):
            codigo, consola = self.medir("m", ["limpio"] * 4, "--dispositivo", "cuda")
        self.assertEqual(codigo, 0, consola)
        self.assertIn("AVISO: --dispositivo cuda NO VERIFICADO", consola)
        self.assertEqual(self.get.call_count, 1)
        self.leer("m", "decision-m.json")

    def test_cuda_con_health_de_cpu_aborta_sin_carpeta(self):
        codigo, consola = self.medir("m", [], "--dispositivo", "cuda")
        self.assertIn("se requiere cuda", str(codigo))
        self.assertFalse(os.path.exists(self.ruta("m")))


if __name__ == "__main__":
    unittest.main()
