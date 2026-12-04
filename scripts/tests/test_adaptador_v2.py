"""
Tests del despacho por formato y del adaptador v2 de validar_pares.py (INT-3). Solo
fixtures sinteticos en carpetas temporales; ningun test lee data/.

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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import validar_pares as vp  # noqa: E402
from fixtures_db import db_vss, escribir_tmp, par_marcador  # noqa: E402
from fixtures_v2 import control_v2, db_v2, palabra_v2  # noqa: E402


def reglas(par, campo="fallas_duras"):
    return {e["regla"] for e in par["qa"][campo]}


class DetectarFormato(unittest.TestCase):
    def test_v1(self):
        self.assertEqual(vp.detectar_formato(db_vss(pares=[par_marcador(1)])), "v1")

    def test_v2(self):
        self.assertEqual(vp.detectar_formato(db_v2([palabra_v2(1)], [control_v2(1)])), "v2")
        self.assertEqual(vp.detectar_formato(db_v2()), "v2")

    def test_no_reconocidos_lanzan_error_entrada(self):
        casos = {
            "lista": [palabra_v2(1)],
            "sin grupos": {"otra": []},
            "ambiguo": {**db_vss(pares=[par_marcador(1)]), **db_v2([palabra_v2(2)])},
            "solo palabras": {"palabras": [palabra_v2(1)]},
            "solo controles": {"controles": []},
            "palabras no lista": {"palabras": {}, "controles": []},
        }
        for nombre, datos in casos.items():
            with self.subTest(nombre), self.assertRaises(vp.ErrorEntrada):
                vp.adaptar(datos)

    def test_elemento_o_etiquetas_que_no_son_objeto(self):
        casos = {
            "palabra no objeto": db_v2(["texto"]),
            "control no objeto": db_v2([], [None]),
            "etiquetas lista": db_v2([{**palabra_v2(1), "etiquetas": ["x"]}]),
            "etiquetas null": db_v2([{**palabra_v2(1), "etiquetas": None}]),
        }
        for nombre, datos in casos.items():
            with self.subTest(nombre), self.assertRaises(vp.ErrorEntrada):
                vp.adaptar(datos)


class Mapeo(unittest.TestCase):
    def test_cada_campo_llega_a_su_clave_sin_alterar(self):
        etiquetas = {clave: f" S_{clave}  X " for clave in vp.ETIQUETAS_V2.values()}
        raiz = {clave: f" R_{clave}  Y " for clave in vp.RAIZ_V2.values()}
        entrada = {**raiz, "palabra": " PALABRA  z ", "etiquetas": etiquetas, "estado": "aprobado",
                   "glosa_damer": " G  d ", "glosa_fuente": " G  f ", "ref": "r-1"}
        reg = vp.adaptar(db_v2([entrada]))[0]
        for campo, clave in vp.ETIQUETAS_V2.items():
            self.assertEqual(reg[campo], f" S_{clave}  X ", campo)
        for campo, clave in vp.RAIZ_V2.items():
            self.assertEqual(reg[campo], f" R_{clave}  Y ", campo)
        self.assertEqual(reg["keyword_cue"], " PALABRA  z ")
        self.assertEqual((reg["glosa"], reg["glosa_origen"]), (" G  f ", "glosa_fuente"))
        self.assertEqual((reg["estado"], reg["ref_entrada"], reg["grupo"], reg["indice"]),
                         ("aprobado", "r-1", "palabras", 0))
        self.assertIsNone(reg["qa_entrada"])
        self.assertIsNone(reg["prompts_en"])
        self.assertTrue(set(vp.OBLIGATORIOS) <= set(reg))

    def test_sin_glosa_damer(self):
        entrada = palabra_v2(1)
        del entrada["glosa_damer"]
        reg = vp.adaptar(db_v2([entrada]))[0]
        self.assertEqual((reg["glosa"], reg["glosa_origen"]), (None, None))

    def test_glosa_fuente_con_valor_es_la_referencia(self):
        reg = vp.adaptar(db_v2([palabra_v2(1, glosa_fuente="relleno fuente")]))[0]
        self.assertEqual((reg["glosa"], reg["glosa_origen"]), ("relleno fuente", "glosa_fuente"))

    def test_glosa_fuente_sola(self):
        entrada = palabra_v2(1, glosa_fuente="relleno fuente")
        del entrada["glosa_damer"]
        reg = vp.adaptar(db_v2([entrada]))[0]
        self.assertEqual((reg["glosa"], reg["glosa_origen"]), ("relleno fuente", "glosa_fuente"))

    def test_glosa_fuente_vacia_usa_glosa_damer(self):
        for vacia in ("", "   ", None):
            with self.subTest(vacia=vacia):
                reg = vp.adaptar(db_v2([palabra_v2(1, glosa_fuente=vacia)]))[0]
                self.assertEqual((reg["glosa"], reg["glosa_origen"]), ("relleno de prueba", "glosa_damer"))

    def test_w6_mira_la_glosa_de_referencia(self):
        con_fuente = palabra_v2(1, glosa_damer="relleno obsol", glosa_fuente="relleno fuente")
        sin_fuente = palabra_v2(2, glosa_damer="relleno obsol")
        pares = vp.validar(vp.adaptar(db_v2([con_fuente, sin_fuente])))["pares"]
        self.assertEqual([("W6" in reglas(p, "advertencias")) for p in pares], [False, True])

    def test_keyword_final_si_existe_si_no_palabra(self):
        con = palabra_v2(1, keyword_final="MARCADORFINAL001")
        sin = palabra_v2(2)
        regs = vp.adaptar(db_v2([con, sin]))
        self.assertEqual((regs[0]["keyword_cue"], regs[0]["keyword_origen"]), ("MARCADORFINAL001", "keyword_final"))
        self.assertEqual((regs[1]["keyword_cue"], regs[1]["keyword_origen"]), ("MARCADORCUE002", "palabra"))

    def test_keyword_final_vacio_se_usa_tal_cual_y_da_f8(self):
        reporte = vp.validar(vp.adaptar(db_v2([palabra_v2(1, keyword_final="")])))
        self.assertIn("F8", reglas(reporte["pares"][0]))

    def test_texto_con_doble_espacio_llega_intacto(self):
        entrada = palabra_v2(1)
        entrada["prompt_cue"] = entrada["prompt_cue"].replace("texto fijo", "texto  fijo")
        reg = vp.adaptar(db_v2([entrada]))[0]
        self.assertEqual(reg["prompt_cue"], entrada["prompt_cue"])
        self.assertIn("F6", reglas(vp.validar([reg])["pares"][0]))

    def test_sin_etiquetas_campos_none_y_f8(self):
        reg = vp.adaptar(db_v2([palabra_v2(1, estado="descartar", etiquetas=False)]))[0]
        self.assertIsNone(reg["id"])
        self.assertEqual(reg["estado"], "descartar")
        self.assertIn("F8", reglas(vp.validar([reg])["pares"][0]))


class RolYEstado(unittest.TestCase):
    def test_forma_de_la_entrega_50_palabras_inferidas_4_controles_no(self):
        # Forma de la entrega del 2026-10-08: 32 palabras con etiquetas sin rol, 18 sin
        # etiquetas, 4 controles con rol solo en etiquetas (2 positivos y 2 nulos).
        palabras = [palabra_v2(n) for n in range(1, 33)]
        palabras += [palabra_v2(n, estado="descartar", etiquetas=False) for n in range(33, 51)]
        controles = [control_v2(1), control_v2(2), control_v2(3, rol="control_nulo"), control_v2(4, rol="control_nulo")]
        regs = vp.adaptar(db_v2(palabras, controles))
        por_grupo = {g: [r["rol_inferido"] for r in regs if r["grupo"] == g] for g in vp.GRUPOS_V2}
        self.assertEqual(por_grupo["palabras"], [True] * 50)
        self.assertEqual(por_grupo["controles"], [False] * 4)
        self.assertEqual([r["rol"] for r in regs if r["grupo"] == "controles"],
                         ["control_positivo", "control_positivo", "control_nulo", "control_nulo"])
        self.assertEqual({r["rol"] for r in regs if r["grupo"] == "palabras"}, {"experimental"})

    def test_rol_en_la_raiz(self):
        reg = vp.adaptar(db_v2([palabra_v2(1, rol="control_positivo")]))[0]
        self.assertEqual((reg["rol"], reg["rol_inferido"]), ("control_positivo", False))

    def test_rol_en_los_dos_lugares_igual(self):
        reg = vp.adaptar(db_v2([], [control_v2(1, rol="control_positivo")]))[0]
        self.assertEqual((reg["rol"], reg["rol_inferido"]), ("control_positivo", False))

    def test_rol_presente_con_cualquier_valor_no_se_infiere(self):
        reg = vp.adaptar(db_v2([palabra_v2(1, etiquetas={"rol": None})]))[0]
        self.assertEqual((reg["rol"], reg["rol_inferido"]), (None, False))

    def test_rol_distinto_en_raiz_y_etiquetas_error(self):
        with self.assertRaisesRegex(vp.ErrorEntrada, "controles#0: 'rol' distinto"):
            vp.adaptar(db_v2([], [control_v2(1, rol="control_nulo") | {"rol": "control_positivo"}]))

    def test_estado_distinto_en_raiz_y_etiquetas_error(self):
        with self.assertRaisesRegex(vp.ErrorEntrada, "palabras#0: 'estado' distinto"):
            vp.adaptar(db_v2([palabra_v2(1, etiquetas={"estado": "reserva"})]))

    def test_estado_solo_en_etiquetas(self):
        entrada = palabra_v2(1, etiquetas={"estado": "reserva"})
        del entrada["estado"]
        self.assertEqual(vp.adaptar(db_v2([entrada]))[0]["estado"], "reserva")

    def test_control_nulo_lo_acepta_el_validador(self):
        par = vp.validar(vp.adaptar(db_v2([], [control_v2(1, rol="control_nulo")])))["pares"][0]
        self.assertEqual(reglas(par), set())


class Validador(unittest.TestCase):
    def test_revisa_todas_las_entradas_sin_filtrar_estado(self):
        datos = db_v2([palabra_v2(1), palabra_v2(2, estado="descartar"), palabra_v2(3, estado="reserva")],
                      [control_v2(1)])
        reporte = vp.validar(vp.adaptar(datos))
        self.assertEqual(reporte["resumen"]["total"]["pares"], 4)
        self.assertEqual([p["estado"] for p in reporte["pares"]], ["aprobado", "descartar", "reserva", "aprobado"])
        self.assertEqual(set(reporte["resumen"]["por_grupo"]), {"palabras", "controles"})

    def test_f10_en_todos_los_miembros_aunque_uno_este_en_descartar(self):
        datos = db_v2([palabra_v2(1), palabra_v2(2, estado="descartar", cue="MARCADORCUE001")])
        pares = vp.validar(vp.adaptar(datos))["pares"]
        self.assertEqual([("F10" in reglas(p)) for p in pares], [True, True])
        self.assertEqual([("W5" in reglas(p, "advertencias")) for p in pares], [True, True])

    def test_grupos_cruzados_igual_a_lo_que_marca_validar(self):
        regs = vp.adaptar(db_vss(pares=[par_marcador(1), par_marcador(2, keyword_cue="MARCADORCUE001"),
                                        par_marcador(3, id="N001")]))
        cruzados = vp.grupos_cruzados(regs)
        self.assertEqual([(r, c) for r, c, _ in cruzados],
                         [("F9", "id"), ("F10", "keyword_cue"), ("W5", "prefijo_familia")])
        self.assertEqual(cruzados[0][2], [0, 2])
        self.assertEqual(cruzados[1][2], [0, 1])


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.salida = os.path.join(self.tmp.name, "reporte.json")

    def correr(self, datos, *extra):
        entrada = escribir_tmp(self.tmp.name, datos)
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            codigo = vp.main(["--entrada", entrada, "--salida", self.salida, *extra])
        reporte = None
        if os.path.exists(self.salida):
            with open(self.salida, encoding="utf-8") as f:
                reporte = json.load(f)
        return codigo, reporte, consola.getvalue()

    def test_v2_reporte_con_formato_version_y_origen_de_glosa(self):
        codigo, reporte, consola = self.correr(db_v2([palabra_v2(1), palabra_v2(2, estado="descartar")],
                                                     [control_v2(1)]))
        self.assertEqual(codigo, 0)
        self.assertEqual((reporte["formato_entrada"], reporte["adaptador_version"], reporte["criterio_version"]),
                         ("v2", vp.ADAPTADOR_VERSION, "validador-v2-2026-10-11"))
        self.assertEqual(reporte["entradas_v2"], {"por_estado": {"aprobado": 2, "descartar": 1},
                                                  "rol_inferido": 2, "keyword_final": 0,
                                                  "glosa_origen": {"None": 1, "glosa_damer": 2}})
        self.assertNotIn("glosa", reporte["notas"])
        self.assertIn("glosa_origen: None=1 glosa_damer=2", consola)
        par = reporte["pares"][0]
        self.assertTrue(set(vp.CLAVES_V2_REPORTE) <= set(par))
        self.assertIn("formato_entrada: v2", consola)
        self.assertNotIn("MARCADORCUE", consola)

    def test_v1_sin_claves_de_v2(self):
        codigo, reporte, _ = self.correr(db_vss(pares=[par_marcador(1)]))
        self.assertEqual(codigo, 0)
        self.assertEqual((reporte["formato_entrada"], reporte["adaptador_version"]), ("v1", vp.ADAPTADOR_VERSION))
        self.assertNotIn("entradas_v2", reporte)
        self.assertNotIn("glosa", reporte["notas"])
        self.assertFalse(set(vp.CLAVES_V2_REPORTE) & set(reporte["pares"][0]))

    def test_v2_con_falla_dura_sale_1(self):
        codigo, _, _ = self.correr(db_v2([palabra_v2(1, etiquetas=False)]))
        self.assertEqual(codigo, 1)

    def test_grupo_v2(self):
        codigo, reporte, _ = self.correr(db_v2([palabra_v2(1)], [control_v2(1)]), "--grupo", "controles")
        self.assertEqual(codigo, 0)
        self.assertEqual([p["grupo"] for p in reporte["pares"]], ["controles"])

    def test_grupo_de_v1_sobre_v2_sale_2(self):
        codigo, reporte, _ = self.correr(db_v2([palabra_v2(1)]), "--grupo", "pares")
        self.assertEqual(codigo, 2)
        self.assertIsNone(reporte)

    def test_formato_ambiguo_sale_2(self):
        codigo, reporte, consola = self.correr({**db_vss(pares=[par_marcador(1)]), **db_v2()})
        self.assertEqual(codigo, 2)
        self.assertIsNone(reporte)
        self.assertIn("formato ambiguo", consola)


if __name__ == "__main__":
    unittest.main()
