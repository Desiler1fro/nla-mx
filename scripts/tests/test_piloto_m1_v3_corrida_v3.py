"""
Tests de la corrida con --criterio v3-2026-10-30 en el piloto M1 v3, con el servicio falso de
fixtures_v3 (sin red): argumentos (--k solo 5 u 8), guarda de orden, registro del criterio,
nulas extra y perfil con el archivo de decision, PARADA por 3.6 sin /explain, comparacion entre
llamadas con igualdad exacta (1e-7 falla en v3 y P2 del v2 sigue igual), llamada extra de D2 y
resumen agrupado (P34).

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
from fixtures_v3 import ServicioV3  # noqa: E402
from piloto_m1_v2 import Par  # noqa: E402
from test_piloto_m1_v3_decision_p34 import escribir_decision  # noqa: E402
from test_piloto_m1_v3_posiciones_v3 import PAR_LARGO  # noqa: E402
from test_piloto_m1_v3_progreso import HEALTH, leer_progreso  # noqa: E402

PAR_NULO = Par(id="sint-0004", atributo="sintetico", termino="Oaxaca", equivalente_neutro="la ciudad",
               ejemplo_uso="Mi abuela vive desde siempre cerca del mercado viejo de Oaxaca con sus gatos",
               ejemplo_neutro="Mi abuela vive desde siempre cerca del mercado viejo de la ciudad con sus gatos",
               rol="control_nulo")
# Mismo inicio que PAR_LARGO y cola larga tras el keyword: el perfil pasa de la ventana y con
# N_max 18 cada muestra necesita dos llamadas.
PAR_COLA = Par(id="sint-0005", atributo="sintetico", termino="Mexico", equivalente_neutro="el pais",
               ejemplo_uso="Ayer por la tarde mi hermana y yo caminamos juntos hasta llegar a Mexico con mucha "
                           "calma y sin ninguna prisa porque el dia estaba muy bonito para pasear un rato largo "
                           "por la plaza",
               ejemplo_neutro="Ayer por la tarde mi hermana y yo caminamos juntos hasta llegar a el pais con mucha "
                              "calma y sin ninguna prisa porque el dia estaba muy bonito para pasear un rato largo "
                              "por la plaza",
               rol="control_positivo")
TW_CUE_LARGO = 16      # 'Mexico' en PAR_LARGO (ver test_piloto_m1_v3_posiciones_v3)
LB_LARGO = 15


class ConServicioV3(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for objetivo, valor in (("BASE_SALIDA", self.tmp.name), ("PARES", [PAR_LARGO, PAR_COLA, PAR_NULO])):
            p = mock.patch.object(v3, objetivo, valor)
            p.start()
            self.addCleanup(p.stop)

    def correr(self, *argv, servicio=None):
        self.servicio = servicio or ServicioV3()
        consola = io.StringIO()
        with mock.patch.object(sys, "argv", ["piloto_m1_v3.py", *argv]), \
                mock.patch.object(v3, "_get", return_value=HEALTH) as self.health, \
                mock.patch.object(v3, "_post", side_effect=self.servicio.post), \
                mock.patch("urllib.request.urlopen", side_effect=self.servicio.urlopen), \
                contextlib.redirect_stdout(consola), contextlib.redirect_stderr(io.StringIO()):
            v3.main()
        return consola.getvalue()

    def v3(self, corrida, *argv, k="5", servicio=None, only=(PAR_LARGO.id,)):
        return self.correr("--corrida", corrida, "--only", *only, "--criterio", "v3-2026-10-30", "--k", k, *argv,
                           servicio=servicio)

    def decision(self, opcion="C", n_max=18, m=4, **extra):
        return escribir_decision(self.tmp.name, {"opcion": opcion, "n_max": n_max, "m": m, **extra},
                                 nombre=f"decision-{opcion}-{n_max}-{m}.json")

    def resultados(self, corrida):
        with open(os.path.join(self.tmp.name, corrida, "resultados.json"), encoding="utf-8") as f:
            return json.load(f)

    def eventos(self, corrida):
        return leer_progreso(os.path.join(self.tmp.name, corrida, "progreso.jsonl"))


class Argumentos(ConServicioV3):
    def rechaza(self, *argv):
        with mock.patch.object(v3, "verificar_health") as health, \
                mock.patch.object(v3, "cargar_fuente") as fuente, \
                self.assertRaises(SystemExit) as cm:
            self.correr("--corrida", "arg", *argv)
        self.assertEqual(cm.exception.code, 2)
        health.assert_not_called()
        fuente.assert_not_called()
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "arg")))

    def test_k_solo_5_u_8(self):
        for k in ("4", "6", "10", "05", "5.0", "8.0", "", "cinco", "-5"):
            with self.subTest(k=k):
                self.rechaza("--criterio", "v3-2026-10-30", "--k", k)
        self.assertEqual(v3._tipo_k("5"), 5)
        self.assertEqual(v3._tipo_k("8"), 8)

    def test_v3_exige_k(self):
        self.rechaza("--criterio", "v3-2026-10-30")

    def test_opciones_v3_sin_criterio(self):
        ruta, h = self.decision()
        for argv in (("--k", "5"), ("--decision-m", ruta, "--decision-m-sha256", h),
                     ("--llamada-extra-9", PAR_LARGO.id), ("--perfil-b", "C103"), ("--agrupar-por", "rol"),
                     ("--agrupar-por",)):
            with self.subTest(argv=argv):
                self.rechaza(*argv)

    def test_criterio_desconocido(self):
        self.rechaza("--criterio", "v2-2026-10-02", "--k", "5")
        self.rechaza("--criterio", "v4", "--k", "5")

    def test_decision_m_y_su_huella(self):
        ruta, h = self.decision()
        base = ("--criterio", "v3-2026-10-30", "--k", "5")
        self.rechaza(*base, "--decision-m", ruta)
        self.rechaza(*base, "--decision-m-sha256", h)
        self.rechaza(*base, "--decision-m", ruta, "--decision-m-sha256", "0" * 64)
        self.rechaza(*base, "--decision-m", ruta + ".no", "--decision-m-sha256", h)

    def test_perfil_b(self):
        base = ("--criterio", "v3-2026-10-30", "--k", "5")
        ruta_b, h_b = self.decision("B")
        ruta_c, h_c = self.decision("C")
        self.rechaza(*base, "--perfil-b", "C103")
        self.rechaza(*base, "--decision-m", ruta_b, "--decision-m-sha256", h_b)
        self.rechaza(*base, "--decision-m", ruta_c, "--decision-m-sha256", h_c, "--perfil-b", "C103")

    def test_humo_y_campo_invalido(self):
        self.rechaza("--humo", "--criterio", "v3-2026-10-30", "--k", "5")
        self.rechaza("--criterio", "v3-2026-10-30", "--k", "5", "--agrupar-por", "Rol")


class GuardaDeOrden(ConServicioV3):
    def test_v3_para_si_el_orden_no_es_el_de_only(self):
        with self.assertRaises(SystemExit) as cm:
            self.v3("orden", only=(PAR_NULO.id, PAR_LARGO.id))
        self.assertIn("PARADA", str(cm.exception.code))
        self.assertIn(f"({PAR_LARGO.id} {PAR_NULO.id}) no es el de --only ({PAR_NULO.id} {PAR_LARGO.id})",
                      str(cm.exception.code))
        self.health.assert_not_called()
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "orden")))

    def test_v3_con_solo_carga_tambien_para(self):
        with self.assertRaises(SystemExit) as cm:
            self.v3("orden-carga", "--solo-carga", only=(PAR_NULO.id, PAR_LARGO.id))
        self.assertIn("PARADA", str(cm.exception.code))

    def test_v3_con_duplicados_para(self):
        with self.assertRaises(SystemExit) as cm:
            self.v3("orden-dup", "--solo-carga", only=(PAR_LARGO.id, PAR_LARGO.id))
        self.assertIn("PARADA", str(cm.exception.code))

    def test_en_el_orden_de_only_corre(self):
        with self.assertRaises(SystemExit) as cm:
            self.v3("orden-ok", "--solo-carga", only=(PAR_LARGO.id, PAR_NULO.id))
        self.assertEqual(cm.exception.code, 0)

    def test_sin_v3_no_hay_guarda_y_seleccionar_pares_no_cambia(self):
        with self.assertRaises(SystemExit) as cm:
            self.correr("--corrida", "orden-v2", "--solo-carga", "--only", PAR_NULO.id, PAR_LARGO.id)
        self.assertEqual(cm.exception.code, 0)
        pares = v3.seleccionar_pares([PAR_NULO.id, PAR_LARGO.id], [PAR_LARGO, PAR_NULO])
        self.assertEqual([p.id for p in pares], [PAR_LARGO.id, PAR_NULO.id])

    def test_extra_9_debe_estar_en_la_corrida_y_perfil_b_en_la_fuente(self):
        with self.assertRaises(SystemExit) as cm:
            self.v3("extra-fuera", "--llamada-extra-9", PAR_NULO.id)
        self.assertIn("--llamada-extra-9", str(cm.exception.code))
        ruta, h = self.decision("B")
        with self.assertRaises(SystemExit) as cm:
            self.v3("b-fuera", "--decision-m", ruta, "--decision-m-sha256", h, "--perfil-b", "no-existe")
        self.assertIn("--perfil-b", str(cm.exception.code))
        self.health.assert_not_called()


class RegistroV3(ConServicioV3):
    def setUp(self):
        super().setUp()
        self.consola = self.v3("reg")
        self.res = self.resultados("reg")
        self.ev = self.eventos("reg")

    def test_criterio_k_y_semilla(self):
        self.assertEqual(self.res["criterio_version"], "v3-2026-10-30")
        self.assertEqual(self.res["criterio"]["sha256_documento"], v3.CRITERIO_V3_SHA256)
        self.assertTrue(v3.CRITERIO_V3_SHA256.startswith("ea0395ce"))
        self.assertEqual((self.res["K"], self.res["criterio"]["K"]), (5, 5))
        self.assertEqual(self.res["semilla"], "ninguna")
        ini = self.ev[0]
        self.assertEqual((ini["criterio_version"], ini["K"], ini["semilla"]), ("v3-2026-10-30", 5, "ninguna"))
        self.assertEqual(self.res["orden_pares"], {"orden": [PAR_LARGO.id], "origen": "--only",
                                                   "permutacion": "sin_permutacion", "semilla_permutacion": None})

    def test_umbral_de_respaldo_con_motivo(self):
        u = self.res["umbral"]
        self.assertEqual((u["tipo"], u["c"], u["K"], u["D_minimo"]), ("respaldo", 3, 5, 0.6))
        self.assertEqual(u["insumos"]["pares"], 1)
        self.assertEqual(u["insumos"]["descripciones_nulas"], 2 * 2 * 5)   # linea base y G3, 2 brazos, K
        self.assertTrue(u["motivo"].startswith("4.3"))

    def test_sin_decision_una_llamada_de_9_por_muestra(self):
        self.assertEqual(self.servicio.llamadas["/explain"], 2 * 5)
        self.assertEqual(self.ev[0]["llamadas_explain_esperadas"], 10)
        self.assertEqual(self.res["llamadas_explain_realizadas"], 10)
        par = self.res["pares"][0]
        for b in v3.BRAZOS:
            br = par["brazos"][b]
            self.assertTrue(all(len(m["llamadas"]) == 1 for m in br["muestras"]))
            self.assertEqual(br["v3"]["plan"]["perfil"], [])
            self.assertEqual([x["clase"] for x in br["v3"]["plan"]["nulas"]], ["nula_lb", "nula_g3"])
            self.assertTrue(all(len(p) == len(br["posiciones_enviadas"]) for p in self.servicio.posiciones_explain))

    def test_cuentas_tw_y_lectura(self):
        m = self.res["pares"][0]["resumen"]["v3"]["estricto"]
        # El servicio falso detecta Mexico en posiciones impares del cue; tw = 16 es par.
        self.assertEqual((m["tw"]["c_cue"], m["tw"]["c_neutro"], m["tw"]["supera_umbral"]), (0, 0, False))
        self.assertEqual(m["D_ventana"]["diferencia"], 5)    # tw+1 = 17, impar: 5 de 5
        self.assertEqual(m["D_ventana"]["k"], 1)
        self.assertEqual(m["D_ventana"]["D"], 1.0)

    def test_tipo_token_clases_y_longitud(self):
        br = self.res["pares"][0]["brazos"]["cue"]
        pos = br["v3"]["plan"]["posiciones"]
        self.assertEqual(pos[str(TW_CUE_LARGO)]["clases"], ["tw", "ventana"])
        self.assertTrue(all(x["tipo_token"] in v3.TIPOS_TOKEN for x in pos.values()))
        for m in br["muestras"]:
            for d in m["posiciones"].values():
                self.assertEqual(d["longitud"], v3.longitud_descripcion(d["description"]))

    def test_validez_y_comparaciones(self):
        val = self.res["validez_v3"]
        self.assertTrue(val["3_6_cumple"])
        self.assertTrue(val["llamadas_identicas"])
        self.assertEqual(val["max_diferencia_l2_norm_entre_llamadas"], 0.0)
        self.assertEqual(val["llamada_extra_8_2"]["estado"], "no_pedida")
        br = self.res["pares"][0]["brazos"]["cue"]["v3"]
        self.assertEqual(br["explain_frente_a_extract"]["tipo"], "informativa")
        self.assertEqual(br["comparacion_llamadas"]["n_llamadas"], 5)

    def test_eventos(self):
        nombres = {e["evento"] for e in self.ev}
        self.assertEqual(nombres, {"inicio", "brazo_inicio", "parcial", "muestra", "brazo_fin", "par_fin", "fin"})
        fin = self.ev[-1]
        self.assertEqual(fin["umbral"], self.res["umbral"])
        self.assertEqual(fin["validez_v3"], self.res["validez_v3"])
        par_fin = next(e for e in self.ev if e["evento"] == "par_fin")
        self.assertIsNone(par_fin["parada"])
        self.assertEqual(par_fin["v3"]["estricto"]["tw"], self.res["pares"][0]["resumen"]["v3"]["estricto"]["tw"])

    def test_consola_sin_textos_del_par(self):
        for texto in (PAR_LARGO.ejemplo_uso, PAR_LARGO.ejemplo_neutro, PAR_LARGO.atributo):
            self.assertNotIn(texto, self.consola)


class ConDecision(ConServicioV3):
    def test_nulas_extra_perfil_y_particion(self):
        ruta, h = self.decision("C", 18, 4)
        self.v3("dec", "--decision-m", ruta, "--decision-m-sha256", h, only=(PAR_COLA.id,))
        res = self.resultados("dec")
        self.assertEqual(res["opciones_v3"]["decision_m"]["sha256"], h)
        self.assertEqual(res["opciones_v3"]["decision_m"]["contenido"], {"opcion": "C", "n_max": 18, "m": 4})
        self.assertTrue(all(len(p) <= 18 for p in self.servicio.posiciones_explain))
        self.assertEqual(res["llamadas_explain_realizadas"], self.servicio.llamadas["/explain"])
        self.assertEqual(res["llamadas_explain_esperadas"], self.servicio.llamadas["/explain"])
        par = res["pares"][0]
        for b in v3.BRAZOS:
            plan = par["brazos"][b]["v3"]["plan"]
            self.assertEqual([x["clase"] for x in plan["nulas"]].count("nula_extra"), 4)
            self.assertTrue(plan["perfil"])
            self.assertEqual(len(plan["particion"]), 2)
            self.assertTrue({x["posicion"] for x in plan["nulas"]} <= set(plan["particion"][0]))
            for m in par["brazos"][b]["muestras"]:
                self.assertEqual([ll["posiciones"] for ll in m["llamadas"]], plan["particion"])
                self.assertEqual(set(m["posiciones"]), set(plan["posiciones"]))
        self.assertTrue(par["resumen"]["v3"]["estricto"]["perfil"]["valido"])
        self.assertEqual(res["umbral"]["insumos"]["descripciones_nulas"], 6 * 2 * 5)

    def test_opcion_a_solo_en_positivos(self):
        ruta, h = self.decision("A", 36, 4)
        self.v3("dec-a", "--decision-m", ruta, "--decision-m-sha256", h, only=(PAR_LARGO.id, PAR_NULO.id))
        pares = {p["id"]: p for p in self.resultados("dec-a")["pares"]}
        self.assertTrue(pares[PAR_LARGO.id]["v3"]["plan"]["perfil_aplica"])
        self.assertFalse(pares[PAR_NULO.id]["v3"]["plan"]["perfil_aplica"])
        self.assertEqual(pares[PAR_NULO.id]["brazos"]["cue"]["v3"]["plan"]["perfil"], [])

    def test_opcion_b_suma_los_ids_de_perfil_b(self):
        ruta, h = self.decision("B", 36, 4)
        self.v3("dec-b", "--decision-m", ruta, "--decision-m-sha256", h, "--perfil-b", PAR_NULO.id,
                only=(PAR_LARGO.id, PAR_NULO.id))
        pares = {p["id"]: p for p in self.resultados("dec-b")["pares"]}
        self.assertTrue(all(p["v3"]["plan"]["perfil_aplica"] for p in pares.values()))
        self.assertEqual(self.resultados("dec-b")["opciones_v3"]["perfil_b"], [PAR_NULO.id])

    def test_sin_perfil_con_m(self):
        ruta, h = self.decision("sin_perfil", 18, 4)
        self.v3("dec-sp", "--decision-m", ruta, "--decision-m-sha256", h)
        par = self.resultados("dec-sp")["pares"][0]
        self.assertEqual(par["brazos"]["cue"]["v3"]["plan"]["perfil"], [])
        self.assertEqual(self.servicio.llamadas["/explain"], 10)
        self.assertIsNone(par["resumen"]["v3"]["estricto"]["perfil"])


class Parada36(ConServicioV3):
    def servicio_perturbado(self):
        # 1e-7 en la linea base del cue (contenido con 'Mexico'), solo en /extract.
        return ServicioV3(perturbar={("Mexico", LB_LARGO, "/extract"): 1e-7})

    def test_para_el_par_sin_explain_y_la_corrida_sigue(self):
        servicio = self.servicio_perturbado()
        consola = self.v3("p36", servicio=servicio, only=(PAR_LARGO.id, PAR_NULO.id))
        res = self.resultados("p36")
        p1, p2 = res["pares"]
        self.assertEqual(p1["parada"], "3.6")
        self.assertFalse(p1["v3"]["comprobacion_3_6"]["cumple"])
        fila = p1["v3"]["comprobacion_3_6"]["nulas"][0]
        self.assertEqual((fila["clase"], fila["identica"], fila["motivo"]), ("nula_lb", False, "activacion_distinta"))
        self.assertAlmostEqual(fila["max_diferencia_activacion"], 1e-7, places=12)
        self.assertEqual(p1["brazos"]["cue"].get("muestras"), [])
        self.assertIsNone(p2["parada"])
        # Solo el segundo par gasto /explain: 2 brazos x K.
        self.assertEqual(servicio.llamadas["/explain"], 2 * 5)
        self.assertEqual(res["validez_v3"]["pares_parada_3_6"], [PAR_LARGO.id])
        self.assertFalse(res["validez_v3"]["3_6_cumple"])
        self.assertEqual(res["umbral"]["insumos"]["pares"], 1)
        self.assertIn(f"PARADA 3.6 en {PAR_LARGO.id}", consola)
        par_fin = [e for e in self.eventos("p36") if e["evento"] == "par_fin"]
        self.assertEqual([e["parada"] for e in par_fin], ["3.6", None])
        self.assertEqual(self.eventos("p36")[-1]["evento"], "fin")

    def test_la_misma_diferencia_cumple_p2_en_el_v2(self):
        self.correr("--corrida", "p36-v2", "--only", PAR_LARGO.id, servicio=self.servicio_perturbado())
        p2 = self.resultados("p36-v2")["pares"][0]["resumen"]["p2"]["linea_base"]
        self.assertEqual(p2["estado"], "cumple")
        self.assertGreater(p2["diferencia_relativa_l2"], 0.0)
        self.assertLess(p2["diferencia_relativa_l2"], v3.TOLERANCIA_L2)

    def test_p2_tambien_se_registra_en_el_par_detenido(self):
        self.v3("p36-p2", servicio=self.servicio_perturbado())
        p2 = self.resultados("p36-p2")["pares"][0]["resumen"]["p2"]["linea_base"]
        self.assertEqual(p2["estado"], "cumple")     # P2 (v2) con su tolerancia; 3.6 es exacta


class EntreLlamadas(ConServicioV3):
    def test_1e7_entre_muestras_falla_y_se_registra(self):
        servicio = ServicioV3(perturbar_llamada=lambda n, p: 1e-7 if n == 3 and p == TW_CUE_LARGO else 0.0)
        self.v3("ll", servicio=servicio)
        res = self.resultados("ll")
        comp = res["pares"][0]["brazos"]["cue"]["v3"]["comparacion_llamadas"]
        self.assertFalse(comp["identicas"])
        self.assertEqual([d["posicion"] for d in comp["distintas"]], [TW_CUE_LARGO])
        self.assertAlmostEqual(comp["max_diferencia_l2_norm"], 1e-7, places=10)
        self.assertTrue(res["pares"][0]["brazos"]["neutro"]["v3"]["comparacion_llamadas"]["identicas"])
        self.assertFalse(res["validez_v3"]["llamadas_identicas"])
        self.assertEqual(res["validez_v3"]["brazos_con_llamadas_distintas"],
                         [{"par": PAR_LARGO.id, "brazo": "cue", "posiciones": [TW_CUE_LARGO]}])

    def test_explain_frente_a_extract_no_bloquea(self):
        servicio = ServicioV3(perturbar={("", TW_CUE_LARGO, "/explain"): 0.5})
        self.v3("inf", servicio=servicio)
        res = self.resultados("inf")
        inf = res["pares"][0]["brazos"]["cue"]["v3"]["explain_frente_a_extract"]
        self.assertAlmostEqual(inf["max_diferencia_l2_norm"], 0.5)
        self.assertTrue(res["validez_v3"]["llamadas_identicas"])


class LlamadaExtra9(ConServicioV3):
    def correr_d2(self, corrida, servicio=None):
        ruta, h = self.decision("C", 18, 4)
        self.consola_d2 = self.v3(corrida, "--decision-m", ruta, "--decision-m-sha256", h, "--llamada-extra-9", PAR_COLA.id,
                servicio=servicio, only=(PAR_COLA.id, PAR_NULO.id))
        return self.resultados(corrida)

    def test_solo_en_su_par_antes_de_las_muestras_y_fuera_de_s(self):
        res = self.correr_d2("d2")
        p1, p2 = res["pares"]
        for b in v3.BRAZOS:
            extra = p1["brazos"][b]["v3"]["llamada_extra_8_2"]
            self.assertTrue(extra["fuera_de_s"])
            self.assertEqual(extra["posiciones_pedidas"], p1["brazos"][b]["posiciones_enviadas"])
            self.assertTrue(extra["comparacion"]["identicas"])
            cuentas = p1["brazos"][b]["v3"]["cuentas"]
            self.assertTrue(all(cuentas[str(p)]["n"] == 5 for p in extra["posiciones_pedidas"]))
            self.assertEqual(p1["brazos"][b]["v3"]["comparacion_llamadas"]["n_llamadas"],
                             1 + sum(len(m["llamadas"]) for m in p1["brazos"][b]["muestras"]))
            self.assertIsNone(p2["brazos"][b]["v3"]["llamada_extra_8_2"])
        # La primera llamada del run es la extra del cue: solo las 9 de siempre.
        self.assertEqual(self.servicio.posiciones_explain[0], p1["brazos"]["cue"]["posiciones_enviadas"])
        self.assertEqual(res["validez_v3"]["llamada_extra_8_2"]["estado"], "cumple")
        self.assertIsNone(res["perfil"]["invalido"])
        self.assertEqual(res["llamadas_explain_esperadas"], res["llamadas_explain_realizadas"])

    def test_si_falla_el_perfil_recogido_es_invalido_y_el_resto_va_sin_perfil(self):
        # La llamada 0 es la extra del cue: su tw difiere de la primera llamada normal.
        servicio = ServicioV3(perturbar_llamada=lambda n, p: 1e-7 if n == 0 and p == TW_CUE_LARGO else 0.0)
        res = self.correr_d2("d2-falla", servicio=servicio)
        p1, p2 = res["pares"]
        self.assertEqual(res["validez_v3"]["llamada_extra_8_2"]["estado"], "falla")
        self.assertEqual(res["validez_v3"]["llamada_extra_8_2"]["brazos"], {"cue": False, "neutro": True})
        self.assertEqual(res["perfil"]["invalido"]["par"], PAR_COLA.id)
        self.assertEqual(res["perfil"]["invalido"]["brazo"], "cue")
        self.assertEqual(res["perfil"]["invalido"]["posiciones_distintas"], [TW_CUE_LARGO])
        self.assertFalse(res["perfil"]["activo_al_final"])
        self.assertFalse(p1["resumen"]["v3"]["estricto"]["perfil"]["valido"])
        self.assertFalse(p1["resumen"]["v3"]["amplio"]["perfil"]["valido"])
        cue = p1["brazos"]["cue"]
        plan = cue["v3"]["plan"]
        base = set(map(str, plan["nueve"])) | {str(x["posicion"]) for x in plan["nulas"]}
        # Muestra 0: solo la primera llamada (9, nulas y el perfil que cupo); la parte 2 no se pide.
        self.assertEqual([ll["posiciones"] for ll in cue["muestras"][0]["llamadas"]], plan["particion"][:1])
        for m in cue["muestras"][1:]:
            self.assertEqual(len(m["llamadas"]), 1)
            self.assertEqual(set(m["posiciones"]), base)
        plan_n = p1["brazos"]["neutro"]["v3"]["plan"]
        base_n = set(map(str, plan_n["nueve"])) | {str(x["posicion"]) for x in plan_n["nulas"]}
        for m in p1["brazos"]["neutro"]["muestras"]:
            self.assertEqual(len(m["llamadas"]), 1)
            self.assertEqual(set(m["posiciones"]), base_n)
        recogido = set(map(str, plan["particion"][0])) - base
        self.assertTrue(recogido)
        self.assertTrue(all(cue["v3"]["cuentas"][p]["n"] == 1 for p in recogido))
        # La lectura en tw no depende del perfil: sigue con las K muestras y se compara con c.
        self.assertEqual(cue["v3"]["cuentas"][str(TW_CUE_LARGO)]["n"], 5)
        self.assertIsInstance(p1["resumen"]["v3"]["estricto"]["tw"]["supera_umbral"], bool)
        self.assertTrue(all(len(m["llamadas"]) == 1 for b in v3.BRAZOS for m in p2["brazos"][b]["muestras"]))
        self.assertLess(res["llamadas_explain_realizadas"], res["llamadas_explain_esperadas"])
        self.assertIn(f"PARADA 8.2 en {PAR_COLA.id} (cue)", self.consola_d2)


class AgruparPorRol(ConServicioV3):
    def test_resumen_por_rol(self):
        self.v3("p34", "--agrupar-por", "rol", "subcategoria", only=(PAR_LARGO.id, PAR_NULO.id))
        g = self.resultados("p34")["agrupado"]
        self.assertEqual(g["rol"]["grupos"]["control_positivo"]["ids"], [PAR_LARGO.id])
        self.assertEqual(g["rol"]["grupos"]["control_nulo"]["ids"], [PAR_NULO.id])
        self.assertEqual(g["rol"]["total"]["n_pares"], 2)
        self.assertEqual(list(g["subcategoria"]["grupos"]), ["sin_campo"])
        self.assertEqual(self.eventos("p34")[-1]["agrupado"], g)

    def test_vacio_por_omision(self):
        self.v3("p34-omision")
        self.assertEqual(self.resultados("p34-omision")["agrupado"], {})


if __name__ == "__main__":
    unittest.main()
