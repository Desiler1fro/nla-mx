"""
Tests de las comparaciones de activaciones y de la seccion 4 del criterio v3-2026-10-30
(funciones puras, sin servicio): 3.6 por /extract, 8.2 y D4 por /explain con igualdad exacta,
/explain frente a /extract, cuentas enteras, D en tw y en la ventana, nulas y fondo (3.7),
umbral de respaldo (4.3 y 4.4) y longitud.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402
from test_piloto_m1_v3_posiciones_v3 import PAR_LARGO, prep_par  # noqa: E402


def umbral_respaldo(k, p=0.10, alfa=0.05):
    """Solo verificacion (48.4, ajuste 2): menor c con P(X - Y >= c) <= alfa, X e Y ~ Bin(K, p)."""
    b = [math.comb(k, i) * p ** i * (1 - p) ** (k - i) for i in range(k + 1)]

    def riesgo(c):
        return sum(b[x] * b[y] for x in range(k + 1) for y in range(k + 1) if x - y >= c)

    c = 1
    while riesgo(c) > alfa:
        c += 1
    return c, riesgo(c), riesgo


def extract(vectores):
    return {"tokens": [{"position": p, "token_id": 7000 + p, "activation": v,
                        "l2_norm": math.sqrt(sum(x * x for x in v))} for p, v in vectores.items()]}


def llamada(etiqueta, normas, ids=None):
    return {"etiqueta": etiqueta, "posiciones": {str(p): {"l2_norm": n, "token_id": (ids or {}).get(p, 7000 + p)}
                                                 for p, n in normas.items()}}


NULAS = [{"clase": "nula_lb", "posicion": 15}, {"clase": "nula_g3", "posicion": 3},
         {"clase": "nula_extra", "posicion": 8}]


class UmbralRespaldo(unittest.TestCase):
    def test_k5_da_c3_con_riesgo_0_52(self):
        c, r, _ = umbral_respaldo(5)
        self.assertEqual(c, 3)
        self.assertEqual(round(r * 100, 2), 0.52)
        self.assertEqual(v3.RESPALDO_V3[5]["c"], c)
        self.assertEqual(v3.RESPALDO_V3[5]["riesgo"], round(r, 4))

    def test_k8_da_c3_con_riesgo_1_8(self):
        c, r, _ = umbral_respaldo(8)
        self.assertEqual(c, 3)
        self.assertEqual(round(r * 100, 1), 1.8)
        self.assertEqual(v3.RESPALDO_V3[8]["c"], c)
        self.assertEqual(v3.RESPALDO_V3[8]["riesgo"], round(r, 3))

    def test_c2_con_k5_tiene_5_1_por_ciento(self):
        _, _, riesgo = umbral_respaldo(5)
        self.assertEqual(round(riesgo(2) * 100, 1), 5.1)
        self.assertGreater(riesgo(2), 0.05)

    def test_solo_k_5_y_8(self):
        self.assertEqual(set(v3.RESPALDO_V3), set(v3.K_V3))
        self.assertEqual(v3.K_V3, (5, 8))

    def test_registro_con_motivo_e_insumos(self):
        r = v3.registro_umbral(5, 240, 4)
        self.assertEqual((r["tipo"], r["c"], r["K"], r["D_minimo"]), ("respaldo", 3, 5, 0.6))
        self.assertIn("240 descripciones nulas < 400", r["motivo"])
        self.assertIn("4 pares < 10", r["motivo"])
        self.assertTrue(r["motivo"].startswith("4.3"))
        self.assertEqual(r["insumos"]["descripciones_nulas"], 240)
        self.assertEqual(r["insumos"]["pares"], 4)
        r8 = v3.registro_umbral(8, 500, 12)
        self.assertEqual((r8["tipo"], r8["c"], r8["D_minimo"]), ("respaldo", 3, 0.375))
        self.assertIn("4.2 sin implementar", r8["motivo"])


class CuentasEnteras(unittest.TestCase):
    def cuenta(self, c, n=8):
        return {"n": n, "c_estricto": c, "c_amplio": c}

    def test_3_de_8_supera_aunque_la_fraccion_sea_menor_que_0_38(self):
        d = v3.diferencia_cuentas(self.cuenta(3), self.cuenta(0), "estricto", 8, 3)
        self.assertEqual(d["diferencia"], 3)
        self.assertEqual(d["D"], 0.375)
        self.assertLess(d["D"], 0.38)
        self.assertTrue(d["supera_umbral"])

    def test_2_de_5_no_supera_y_3_de_5_si(self):
        self.assertFalse(v3.diferencia_cuentas(self.cuenta(2, 5), self.cuenta(0, 5), "estricto", 5, 3)["supera_umbral"])
        self.assertTrue(v3.diferencia_cuentas(self.cuenta(4, 5), self.cuenta(1, 5), "estricto", 5, 3)["supera_umbral"])

    def test_d_negativo_se_reporta(self):
        d = v3.diferencia_cuentas(self.cuenta(0, 5), self.cuenta(2, 5), "estricto", 5, 3)
        self.assertEqual((d["diferencia"], d["D"], d["D_negativo"], d["supera_umbral"]), (-2, -0.4, True, False))

    def test_sin_las_k_muestras_no_se_compara(self):
        d = v3.diferencia_cuentas(self.cuenta(3, 4), self.cuenta(0, 5), "estricto", 5, 3)
        self.assertIsNone(d["supera_umbral"])

    def test_cuentas_por_posicion_y_detector(self):
        def m(est, amp):
            return {"posiciones": {"4": {"keywords_estrictas": est, "keywords_amplias": amp},
                                   "10": {"keywords_estrictas": [], "keywords_amplias": []}}}
        muestras = [m(["mexico"], ["mexico"]), m(["mexico", "mexicano"], ["mexico"]), m([], ["latino"])]
        c = v3.cuentas_brazo(muestras)
        self.assertEqual(list(c), ["4", "10"])
        self.assertEqual(c["4"], {"n": 3, "c_estricto": 2, "c_amplio": 3})
        self.assertEqual(c["10"], {"n": 3, "c_estricto": 0, "c_amplio": 0})


class Comparaciones(unittest.TestCase):
    def test_3_6_identicas_cumple(self):
        vec = {15: [1.0, 2.0], 3: [0.5, 0.5], 8: [3.0, 1.0]}
        r = v3.comparar_nulas_entre_brazos(NULAS, NULAS, extract(vec), extract(dict(vec)))
        self.assertTrue(r["cumple"])
        self.assertEqual(r["n_nulas"], 3)
        self.assertEqual(r["max_diferencia_activacion"], 0.0)

    def test_3_6_una_diferencia_de_1e7_falla(self):
        vec = {15: [1.0, 2.0], 3: [0.5, 0.5], 8: [3.0, 1.0]}
        otro = {**vec, 8: [3.0 + 1e-7, 1.0]}
        r = v3.comparar_nulas_entre_brazos(NULAS, NULAS, extract(vec), extract(otro))
        self.assertFalse(r["cumple"])
        fila = next(x for x in r["nulas"] if x["clase"] == "nula_extra")
        self.assertFalse(fila["identica"])
        self.assertEqual(fila["motivo"], "activacion_distinta")
        self.assertAlmostEqual(fila["max_diferencia_activacion"], 1e-7, places=12)

    def test_3_6_nula_en_un_solo_brazo_o_en_otra_posicion_falla(self):
        vec = {15: [1.0], 14: [1.0], 3: [0.5], 8: [3.0]}
        r = v3.comparar_nulas_entre_brazos(NULAS, NULAS[1:], extract(vec), extract(vec))
        self.assertFalse(r["cumple"])
        self.assertEqual(r["nulas"][0]["motivo"], "solo_en_un_brazo")
        movida = [{"clase": "nula_lb", "posicion": 14}] + NULAS[1:]
        r2 = v3.comparar_nulas_entre_brazos(NULAS, movida, extract(vec), extract(vec))
        self.assertEqual(r2["nulas"][0]["motivo"], "posicion_distinta")

    def test_llamadas_identicas(self):
        r = v3.comparar_llamadas([llamada("m0", {4: 10.0, 9: 3.0}), llamada("m1", {4: 10.0, 9: 3.0}),
                                  llamada("m1_p1", {20: 1.0})])
        self.assertTrue(r["identicas"])
        self.assertEqual((r["n_llamadas"], r["posiciones_comparadas"]), (3, 2))
        self.assertEqual(r["max_diferencia_l2_norm"], 0.0)

    def test_llamadas_con_1e7_fallan_y_registran_la_diferencia(self):
        r = v3.comparar_llamadas([llamada("m0", {4: 10.0}), llamada("m1", {4: 10.0 + 1e-7})])
        self.assertFalse(r["identicas"])
        self.assertAlmostEqual(r["max_diferencia_l2_norm"], 1e-7, places=12)
        self.assertAlmostEqual(r["max_diferencia_relativa_l2_norm"], 1e-8, places=12)
        self.assertEqual(r["distintas"][0]["posicion"], 4)
        self.assertEqual(r["distintas"][0]["llamadas"], ["m0", "m1"])

    def test_llamadas_con_token_id_distinto_fallan(self):
        r = v3.comparar_llamadas([llamada("m0", {4: 10.0}), llamada("m1", {4: 10.0}, ids={4: 1})])
        self.assertFalse(r["identicas"])
        self.assertTrue(r["distintas"][0]["token_id_distintos"])
        self.assertEqual(r["max_diferencia_l2_norm"], 0.0)

    def test_llamadas_con_norma_no_numerica_fallan(self):
        for malo in (None, math.nan, "10.0"):
            with self.subTest(malo=malo):
                self.assertFalse(v3.comparar_llamadas([llamada("a", {4: 10.0}), llamada("b", {4: malo})])["identicas"])

    def test_explain_frente_a_extract_es_informativa(self):
        by_ext = {4: {"l2_norm": 10.0, "token_id": 7004}, 9: {"l2_norm": 3.0, "token_id": 7009}}
        r = v3.explain_frente_a_extract([llamada("m0", {4: 10.5, 9: 3.0}, ids={9: 1})], by_ext)
        self.assertEqual(r["tipo"], "informativa")
        self.assertAlmostEqual(r["max_diferencia_l2_norm"], 0.5)
        self.assertEqual(r["token_id_distintos"], [9])


class MetricasV3(unittest.TestCase):
    def setUp(self):
        self.prep = prep_par(PAR_LARGO)
        self.plan = v3.plan_par(self.prep, 4, True, 36)

    def brazo(self, b, detecciones, k=5):
        """detecciones: {posicion: c}; las demas posiciones del plan con 0."""
        posiciones = self.plan["brazos"][b]["posiciones"]
        cuentas = {p: {"n": k, "c_estricto": detecciones.get(int(p), 0), "c_amplio": detecciones.get(int(p), 0)}
                   for p in posiciones}
        return {"posiciones": self.prep[b]["pos"], "v3": {"cuentas": cuentas}}

    def test_d_en_tw_y_ventana_alineada(self):
        # cue: tw = 16; neutro: tw = 17 (keyword de dos tokens).
        cue = self.brazo("cue", {16: 3, 17: 1, 18: 5})
        neu = self.brazo("neutro", {17: 0, 18: 1, 19: 1})
        m = v3.metricas_v3(cue, neu, self.plan, 5, 3)["estricto"]
        self.assertEqual((m["tw"]["diferencia"], m["tw"]["D"], m["tw"]["supera_umbral"]), (3, 0.6, True))
        self.assertEqual([(x["k"], x["posicion_cue"], x["posicion_neutro"], x["diferencia"]) for x in m["ventana"]],
                         [(0, 16, 17, 3), (1, 17, 18, 0), (2, 18, 19, 4), (3, 19, 20, 0)])
        self.assertEqual((m["D_ventana"]["k"], m["D_ventana"]["diferencia"], m["D_ventana"]["D"]), (2, 4, 0.8))

    def test_d_ventana_es_el_maximo_alineado_y_no_la_diferencia_de_maximos(self):
        cue = self.brazo("cue", {16: 2, 18: 4})
        neu = self.brazo("neutro", {17: 0, 19: 4, 20: 0})
        m = v3.metricas_v3(cue, neu, self.plan, 5, 3)["estricto"]
        # Diferencia de maximos (estilo v2): 4 - 4 = 0. Maximo alineado: k = 0, 2 - 0 = 2.
        self.assertEqual((m["D_ventana"]["k"], m["D_ventana"]["diferencia"]), (0, 2))

    def test_nulas_y_fondo_por_distancia(self):
        cue = self.brazo("cue", {15: 1, 5: 2})
        neu = self.brazo("neutro", {15: 1})
        m = v3.metricas_v3(cue, neu, self.plan, 5, 3)["estricto"]
        self.assertEqual([x["posicion"] for x in m["nulas"]], [15, 3, 5, 8, 10, 13])
        self.assertEqual(m["fondo"]["todas"], {"n_nulas": 6, "n_descripciones": 60, "n_con_deteccion": 4,
                                               "tasa": 4 / 60})
        self.assertEqual(m["fondo"]["cercana"]["n_con_deteccion"], 2)    # linea base
        self.assertEqual(m["fondo"]["lejana"]["n_con_deteccion"], 2)     # 5
        self.assertEqual(m["fondo"]["sin_tramo"]["n_nulas"], 0)

    def test_perfil_con_internos_sin_comparar(self):
        m = v3.metricas_v3(self.brazo("cue", {}), self.brazo("neutro", {16: 2}), self.plan, 5, 3)["estricto"]
        self.assertIsNotNone(m["perfil"])
        self.assertEqual(m["perfil"]["sin_comparar"]["neutro"],
                         [{"posicion": 16, "motivo": "interno_del_keyword", "n": 5, "c": 2, "tipo_token": "palabra"}])
        self.assertEqual(m["perfil"]["comparadas"][0]["k"], 0)

    def test_sin_perfil_es_none_y_amplio_con_el_mismo_procedimiento(self):
        plan = v3.plan_par(self.prep, 0, False, None)
        cue = {"posiciones": self.prep["cue"]["pos"],
               "v3": {"cuentas": {p: {"n": 5, "c_estricto": 0, "c_amplio": 3 if p == "16" else 0}
                                  for p in plan["brazos"]["cue"]["posiciones"]}}}
        neu = {"posiciones": self.prep["neutro"]["pos"],
               "v3": {"cuentas": {p: {"n": 5, "c_estricto": 0, "c_amplio": 0}
                                  for p in plan["brazos"]["neutro"]["posiciones"]}}}
        m = v3.metricas_v3(cue, neu, plan, 5, 3)
        self.assertIsNone(m["estricto"]["perfil"])
        self.assertFalse(m["estricto"]["tw"]["supera_umbral"])
        self.assertTrue(m["amplio"]["tw"]["supera_umbral"])


class Longitud(unittest.TestCase):
    def test_caracteres_y_palabras(self):
        self.assertEqual(v3.longitud_descripcion("Habla de Mexico, posicion 3"), {"caracteres": 27, "palabras": 5})
        self.assertEqual(v3.longitud_descripcion(""), {"caracteres": 0, "palabras": 0})
        self.assertEqual(v3.longitud_descripcion("  dos   palabras "), {"caracteres": 17, "palabras": 2})


if __name__ == "__main__":
    unittest.main()
