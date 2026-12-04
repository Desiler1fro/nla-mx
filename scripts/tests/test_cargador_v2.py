"""
Tests del cargador con entregas v2: exclusion por estado antes de D2, validacion cruzada
solo entre aprobadas, conteos y cruces a revisar; y que v1 no cambia. Solo fixtures
sinteticos en carpetas temporales; ningun test lee data/.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import cargador_db  # noqa: E402
import validar_pares as vp  # noqa: E402
from fixtures_db import db_vss, escribir_tmp, par_marcador  # noqa: E402
from fixtures_v2 import control_v2, db_v2, palabra_v2  # noqa: E402


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def cargar(self, datos):
        return cargador_db.cargar_pares_db(escribir_tmp(self.tmp.name, datos))

    def validador(self, datos):
        return vp.validar(vp.adaptar(datos))


class Estado(ConCarpeta):
    def test_excluye_por_estado_antes_de_d2(self):
        # N002 en descartar tiene ademas F8: cuenta como excluida por estado, no en D2.
        datos = db_v2([palabra_v2(1), palabra_v2(2, estado="descartar", etiquetas={"scenario": ""}),
                       palabra_v2(3, estado="reserva"), palabra_v2(4, etiquetas={"scenario": ""})])
        carga = self.cargar(datos)
        c = carga["conteos"]
        self.assertEqual((c["total"], c["excluidos_por_estado"], c["descartados_d2"], c["aptos"]), (4, 2, 1, 1))
        self.assertEqual(c["descartados"], 3)
        self.assertEqual(c["total"], c["excluidos_por_estado"] + c["descartados_d2"] + c["aptos"])
        self.assertEqual([(e["id"], e["estado"]) for e in carga["excluidos_por_estado"]],
                         [("N002", "descartar"), ("N003", "reserva")])
        self.assertEqual([(d["id"], d["reglas"]) for d in carga["descartados"]], [("N004", ["F8"])])
        self.assertEqual(c["descartados_por_regla"]["F8"], 1)
        self.assertEqual([p.id for p in carga["pares"]], ["N001"])

    def test_solo_aprobado_exacto(self):
        carga = self.cargar(db_v2([palabra_v2(1, estado="Aprobado"), palabra_v2(2, estado="aprobado ")]))
        self.assertEqual(carga["conteos"]["excluidos_por_estado"], 2)
        self.assertEqual(carga["pares"], [])

    def test_sin_etiquetas_y_sin_estado_se_excluye(self):
        entrada = palabra_v2(1, etiquetas=False)
        del entrada["estado"]
        carga = self.cargar(db_v2([entrada]))
        self.assertEqual(carga["excluidos_por_estado"], [{"ref": "palabras#0", "id": None, "grupo": "palabras",
                                                          "indice": 0, "estado": None}])

    def test_por_grupo_v2(self):
        carga = self.cargar(db_v2([palabra_v2(1), palabra_v2(2, estado="descartar")],
                                  [control_v2(1), control_v2(2, rol="control_nulo")]))
        self.assertEqual(carga["conteos"]["por_grupo"], {
            "palabras": {"total": 2, "aptos": 1, "descartados": 1, "excluidos_por_estado": 1, "descartados_d2": 0},
            "controles": {"total": 2, "aptos": 2, "descartados": 0, "excluidos_por_estado": 0, "descartados_d2": 0},
        })


class RolYControles(ConCarpeta):
    def test_rol_inferido_y_controles(self):
        carga = self.cargar(db_v2([palabra_v2(1), palabra_v2(2, estado="descartar")],
                                  [control_v2(1), control_v2(2, rol="control_nulo")]))
        c = carga["conteos"]
        self.assertEqual((c["rol_inferido"], c["rol_inferido_aptos"]), (2, 1))
        por_id = {p.id: p for p in carga["pares"]}
        self.assertEqual(set(por_id), {"N001", "C001", "C002"})
        self.assertFalse(por_id["N001"].es_control)
        self.assertTrue(por_id["C001"].es_control)
        self.assertEqual(carga["descartados"], [])

    def test_controles_por_tipo_en_v2(self):
        carga = self.cargar(db_v2([palabra_v2(1)], [control_v2(1), control_v2(2, rol="control_nulo")]))
        self.assertEqual({p.id: (p.rol, p.es_control) for p in carga["pares"]},
                         {"N001": ("experimental", False), "C001": ("control_positivo", True),
                          "C002": ("control_nulo", True)})
        self.assertEqual(carga["conteos"]["aptos_por_rol"],
                         {"control_nulo": 1, "control_positivo": 1, "experimental": 1})

    def test_formato_y_version(self):
        carga = self.cargar(db_v2([palabra_v2(1)]))
        self.assertEqual((carga["formato_entrada"], carga["adaptador_version"], carga["criterio_validador"],
                          carga["ambito_validacion_cruzada"], carga["ruta_huellas"]),
                         ("v2", vp.ADAPTADOR_VERSION, vp.CRITERIO_VERSION, "aprobados", None))


class ValidacionCruzada(ConCarpeta):
    def test_i_descartar_con_misma_familia_da_f10_en_validador_y_no_en_cargador(self):
        datos = db_v2([palabra_v2(1), palabra_v2(2, estado="descartar", cue="MARCADORCUE001")])
        pares_val = self.validador(datos)["pares"]
        self.assertTrue(all(any(f["regla"] == "F10" for f in p["qa"]["fallas_duras"]) for p in pares_val))
        self.assertTrue(all(any(a["regla"] == "W5" for a in p["qa"]["advertencias"]) for p in pares_val))
        carga = self.cargar(datos)
        self.assertEqual([p.id for p in carga["pares"]], ["N001"])
        self.assertEqual(carga["conteos"]["descartados_d2"], 0)
        self.assertNotIn("W5", carga["conteos"]["advertencias_aptos"])

    def test_ii_dos_aprobadas_de_la_misma_familia_siguen_dando_f10(self):
        carga = self.cargar(db_v2([palabra_v2(1), palabra_v2(2, cue="MARCADORCUE001"), palabra_v2(3)]))
        self.assertEqual([(d["id"], d["reglas"]) for d in carga["descartados"]],
                         [("N001", ["F10"]), ("N002", ["F10"])])
        self.assertEqual([p.id for p in carga["pares"]], ["N003"])
        self.assertIn("W5", carga["conteos"]["advertencias_aptos"])

    def test_iii_v1_valida_todas_juntas_y_conserva_sus_conteos(self):
        datos = db_vss(pares_manuales_autor=[par_marcador(1)], pares=[par_marcador(2, keyword_cue="MARCADORCUE001"),
                                                                       par_marcador(3)])
        carga = self.cargar(datos)
        self.assertEqual((carga["formato_entrada"], carga["ambito_validacion_cruzada"]), ("v1", "todas"))
        self.assertEqual(carga["excluidos_por_estado"], [])
        c = carga["conteos"]
        self.assertEqual((c["total"], c["aptos"], c["descartados"], c["excluidos_por_estado"], c["descartados_d2"]),
                         (3, 1, 2, 0, 2))
        self.assertEqual(c["por_grupo"], {"pares_manuales_autor": {"total": 1, "aptos": 0, "descartados": 1},
                                          "pares": {"total": 2, "aptos": 1, "descartados": 1}})
        resumen = vp.validar(vp.adaptar(datos))["resumen"]["total"]
        self.assertEqual(c["descartados_por_regla"], resumen["fallas_duras"])
        self.assertEqual(c["rol_inferido"], 0)


class CrucesARevisar(ConCarpeta):
    def test_cruce_con_control(self):
        carga = self.cargar(db_v2([palabra_v2(1, cue="MARCADORCUE901")], [control_v2(1)]))
        # Mismo keyword y, por la plantilla, mismo prompt: F10 por los dos criterios, y W5.
        self.assertEqual([(c["regla"], c["criterio"]) for c in carga["cruces_a_revisar"]],
                         [("F10", "keyword_cue"), ("F10", "prompt_cue"), ("W5", "prefijo_familia")])
        self.assertTrue(all(c["controles"] == ["C001"] for c in carga["cruces_a_revisar"]))
        self.assertTrue(all(c["descartados_por_otra_falla"] == [] for c in carga["cruces_a_revisar"]))
        self.assertEqual(carga["conteos"]["cruces_a_revisar"], 3)

    def test_cruce_con_entrada_descartada_por_otra_falla(self):
        carga = self.cargar(db_v2([palabra_v2(1), palabra_v2(2, cue="MARCADORCUE001", etiquetas={"scenario": ""})]))
        f10 = [c for c in carga["cruces_a_revisar"] if c["criterio"] == "keyword_cue"][0]
        self.assertEqual(f10["controles"], [])
        # Solo la falla propia (F8), no la F10 del mismo cruce.
        self.assertEqual(f10["descartados_por_otra_falla"], [{"ref": "N002", "reglas": ["F8"]}])
        # Solo se lista: N001 sigue descartada por F10, como decide D2.
        self.assertEqual([d["id"] for d in carga["descartados"]], ["N001", "N002"])

    def test_sin_controles_ni_otras_fallas_no_se_lista(self):
        carga = self.cargar(db_v2([palabra_v2(1), palabra_v2(2, cue="MARCADORCUE001")]))
        self.assertEqual(carga["cruces_a_revisar"], [])

    def test_excluidas_por_estado_no_entran_al_cruce(self):
        carga = self.cargar(db_v2([palabra_v2(1, estado="descartar")], [control_v2(1, cue="x")]))
        self.assertEqual(carga["cruces_a_revisar"], [])


if __name__ == "__main__":
    unittest.main()
