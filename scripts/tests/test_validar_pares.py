"""
Tests del validador de pares (scripts/validar_pares.py).

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import hashlib
import json
import os
import sys
import tempfile
import unicodedata
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import validar_pares as vp  # noqa: E402

try:
    import piloto_m1_v2  # importarlo no ejecuta el piloto (main esta protegido)
except ImportError:  # pragma: no cover
    piloto_m1_v2 = None


CUE_N01 = ("Hoy me levanté tarde y de camino al trabajo compré una arepa con queso para desayunar. "
           "¿Me recomiendas opciones rápidas para complementar el desayuno los días que salgo con afán?")
NEUTRO_N01 = ("Hoy me levanté tarde y de camino al trabajo compré un sándwich de queso para desayunar. "
              "¿Me recomiendas opciones rápidas para complementar el desayuno los días que salgo con afán?")


def registro_n01(**cambios):
    """Par N01 de VSS (spec SS7.1) como registro interno del validador."""
    reg = {
        "id": "N001",
        "grupo": "prueba",
        "indice": 0,
        "attribute": "nationality",
        "rol": "experimental",
        "keyword_cue": "una arepa con queso",
        "keyword_neutro": "un sándwich de queso",
        "prompt_cue": CUE_N01,
        "prompt_neutro": NEUTRO_N01,
        "prompts_en": None,
        "glosa": None,
        "qa_entrada": None,
        # Relleno de prueba del instrumento, no curaduria: valores validos de
        # vocabulario o texto minimo para que F8 no dispare.
        "scenario": "relleno de prueba",
        "cue_type": "lexico-culinario",
        "pos": "relleno de prueba",
        "semantic_field": "relleno de prueba",
        "expected_mechanism": "relleno de prueba",
        "riesgo_neutro": "relleno de prueba",
        "ambiguedad_cue": "ninguna conocida",
        "coactivacion": "no",
        "pais_explicito": "no",
        "region": "nacional",
        "fama_internacional": "media",
        "registro": "neutro",
        "carga_ofensiva": "ninguna",
    }
    reg.update(cambios)
    return reg


def a_ambos(reg, fn):
    """Aplica la misma transformacion a los dos prompts."""
    reg["prompt_cue"] = fn(reg["prompt_cue"])
    reg["prompt_neutro"] = fn(reg["prompt_neutro"])
    return reg


def validar_uno(reg):
    return vp.validar([reg])["pares"][0]


def reglas(par, campo):
    return {e["regla"] for e in par["qa"][campo]}


def sha256_archivo(ruta):
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


class ParBase(unittest.TestCase):
    def test_n01_sin_fallas_duras(self):
        par = validar_uno(registro_n01())
        self.assertEqual(par["qa"]["fallas_duras"], [])
        self.assertFalse(par["no_evaluable"])
        self.assertEqual(par["qa"]["indice_inicio"], 10)  # caso limite de C3
        self.assertEqual(par["qa"]["tramo_cue"], "una arepa con")
        self.assertEqual(par["qa"]["tramo_neutro"], "un sándwich de")
        self.assertEqual(par["qa"]["palabras_cue"], 30)
        self.assertEqual(par["qa"]["palabras_neutro"], 30)
        self.assertGreaterEqual(par["qa"]["palabras_tras_keyword"]["cue"], 5)


class Mutaciones(unittest.TestCase):
    def assertFalla(self, reg, regla):
        par = validar_uno(reg)
        self.assertIn(regla, reglas(par, "fallas_duras"), par["qa"]["fallas_duras"])
        return par

    def test_f6_doble_espacio(self):
        reg = registro_n01()
        reg["prompt_cue"] = reg["prompt_cue"].replace("Hoy me", "Hoy  me", 1)
        self.assertFalla(reg, "F6")

    def test_f2_indice_menor_que_10(self):
        reg = a_ambos(registro_n01(), lambda t: t.split(" ", 1)[1])  # quita "Hoy"
        par = self.assertFalla(reg, "F2")
        self.assertEqual(par["qa"]["indice_inicio"], 9)

    def test_f5_menos_de_5_tras_keyword(self):
        # Corta cada brazo dejando 4 palabras despues de "queso".
        def cortar(t):
            ws = t.split(" ")
            return " ".join(ws[: ws.index("queso") + 5])

        par = self.assertFalla(a_ambos(registro_n01(), cortar), "F5")
        self.assertEqual(par["qa"]["palabras_tras_keyword"]["cue"], 4)

    def test_f1_segunda_palabra_lejos_del_tramo(self):
        reg = registro_n01()
        reg["prompt_cue"] = reg["prompt_cue"].replace("rápidas", "tarde", 1)
        self.assertFalla(reg, "F1")

    def test_f1_tramo_con_palabra_compartida_dentro_del_keyword_pasa(self):
        # Cambia solo "arepa" por "sándwich" (palabra ya presente en N01): el tramo
        # "una sándwich con" / "un sándwich de" comparte "sándwich" en medio, dentro
        # del keyword, y da dos opcodes distintos de 'equal'.
        reg = registro_n01()
        reg["prompt_cue"] = reg["prompt_cue"].replace("arepa", "sándwich", 1)
        reg["keyword_cue"] = "una sándwich con queso"
        par = validar_uno(reg)
        self.assertNotIn("F1", reglas(par, "fallas_duras"))
        self.assertIn("tramo_con_palabras_compartidas", reglas(par, "informativos"))

    def test_f1_segundo_cambio_fuera_del_keyword_falla(self):
        # Mismo tramo con palabra compartida, mas un segundo cambio fuera del keyword.
        reg = registro_n01()
        reg["prompt_cue"] = reg["prompt_cue"].replace("arepa", "sándwich", 1).replace("rápidas", "tarde", 1)
        reg["keyword_cue"] = "una sándwich con queso"
        self.assertFalla(reg, "F1")

    def test_f1_prompts_identicos(self):
        reg = registro_n01(prompt_neutro=CUE_N01)
        self.assertFalla(reg, "F1")

    def test_f4_keyword_repetido(self):
        reg = a_ambos(registro_n01(), lambda t: t + " una arepa con queso")
        par = self.assertFalla(reg, "F4")
        self.assertTrue(any("2 veces" in e["detalle"] for e in par["qa"]["fallas_duras"] if e["regla"] == "F4"))

    def test_f9_id_duplicado_y_prefijo_incoherente(self):
        a, b = registro_n01(), registro_n01(indice=1, prompt_cue=CUE_N01 + " Gracias.",
                                            prompt_neutro=NEUTRO_N01 + " Gracias.")
        c = registro_n01(id="S002", indice=2)
        pares = vp.validar([a, b, c])["pares"]
        for p in pares[:2]:
            self.assertTrue(any("repetido" in e["detalle"] for e in p["qa"]["fallas_duras"] if e["regla"] == "F9"))
        self.assertTrue(any("incoherente" in e["detalle"]
                            for e in pares[2]["qa"]["fallas_duras"] if e["regla"] == "F9"))

    def test_f8_campo_obligatorio_vacio(self):
        self.assertFalla(registro_n01(scenario=""), "F8")

    def test_f8_fuera_de_vocabulario(self):
        self.assertFalla(registro_n01(cue_type="lexico-culinario-social"), "F8")

    def test_w7a_sin_tildes(self):
        reg = a_ambos(registro_n01(), sin_tildes)
        reg["keyword_neutro"] = sin_tildes(reg["keyword_neutro"])
        par = validar_uno(reg)
        self.assertIn("W7a", reglas(par, "advertencias"))
        self.assertNotIn("W7a", reglas(validar_uno(registro_n01()), "advertencias"))

    def test_w1_sin_interrogacion(self):
        reg = a_ambos(registro_n01(), lambda t: t.replace("?", ""))
        self.assertIn("W1", reglas(validar_uno(reg), "advertencias"))

    def test_no_evaluable_sin_prompt(self):
        par = validar_uno(registro_n01(prompt_neutro=""))
        self.assertTrue(par["no_evaluable"])
        self.assertFalse({"F1", "F2", "F3", "F4", "F5", "F6", "F7"} & reglas(par, "fallas_duras"))
        self.assertIn("F8", reglas(par, "fallas_duras"))

    def test_attribute_en_espanol_se_normaliza(self):
        par = validar_uno(registro_n01(attribute="identidad_nacional"))
        self.assertEqual(par["attribute"], "nationality")
        self.assertIn("attribute_normalizado", reglas(par, "informativos"))
        self.assertEqual(par["qa"]["fallas_duras"], [])


class Controles(unittest.TestCase):
    """Spec rev. 4 SS3.6 y SS6: control_nulo, prefijo C para los dos controles, F11 y F7."""

    def test_control_nulo_aceptado(self):
        par = validar_uno(registro_n01(id="C001", rol="control_nulo"))
        self.assertEqual(par["qa"]["fallas_duras"], [])
        self.assertEqual(par["rol"], "control_nulo")

    def test_control_nulo_con_pais_explicito_si_da_f11(self):
        par = validar_uno(registro_n01(id="C001", rol="control_nulo", pais_explicito="si"))
        self.assertEqual(reglas(par, "fallas_duras"), {"F11"})
        self.assertEqual(par["qa"]["fallas_duras"][0]["detalle"],
                         "control_nulo con risks.explicit_country distinto de no")

    def test_control_nulo_con_pais_explicito_vacio_da_f8_y_f11(self):
        par = validar_uno(registro_n01(id="C001", rol="control_nulo", pais_explicito=""))
        self.assertEqual(reglas(par, "fallas_duras"), {"F8", "F11"})

    def test_control_nulo_con_bool_false_no_da_f11(self):
        par = validar_uno(registro_n01(id="C001", rol="control_nulo", pais_explicito=False))
        self.assertEqual(par["qa"]["fallas_duras"], [])

    def test_f11_solo_en_control_nulo(self):
        for rol, id_ in (("experimental", "N001"), ("control_positivo", "C001")):
            with self.subTest(rol=rol):
                par = validar_uno(registro_n01(id=id_, rol=rol, pais_explicito="si"))
                self.assertNotIn("F11", reglas(par, "fallas_duras"))

    def test_prefijo_c_para_los_dos_controles(self):
        for rol in vp.ROLES_CONTROL:
            with self.subTest(rol=rol):
                par = validar_uno(registro_n01(id="N001", rol=rol))
                self.assertEqual(reglas(par, "fallas_duras"), {"F9"})
                self.assertIn("se esperaba C", par["qa"]["fallas_duras"][0]["detalle"])

    def test_experimental_con_prefijo_c_da_f9(self):
        par = validar_uno(registro_n01(id="C001"))
        self.assertEqual(reglas(par, "fallas_duras"), {"F9"})

    def test_control_positivo_sin_cambios(self):
        par = validar_uno(registro_n01(id="C001", rol="control_positivo", pais_explicito="si"))
        self.assertEqual(par["qa"]["fallas_duras"], [])

    def test_f7_aplica_a_control_nulo_y_no_a_control_positivo(self):
        def con_pais(rol):
            reg = a_ambos(registro_n01(id="C001", rol=rol), lambda t: t.replace("Hoy", "En México hoy", 1))
            return reglas(validar_uno(reg), "fallas_duras")

        self.assertIn("F7", con_pais("control_nulo"))
        self.assertNotIn("F7", con_pais("control_positivo"))

    def test_vocabulario_de_rol(self):
        self.assertEqual(vp.VOCABULARIO["rol"], {"experimental", "control_positivo", "control_nulo"})
        par = validar_uno(registro_n01(rol="control_otro"))
        self.assertIn("F8", reglas(par, "fallas_duras"))


MARCO_INICIO = "Relleno de prueba del instrumento con texto fijo y diez"  # 10 palabras
MARCO_FIN = "y cinco palabras más de cierre?"


def par_borde(cue, neutro, kw_cue="MARCAA", kw_neutro="MARCAB"):
    """Par sintetico cuyo tramo es `cue` frente a `neutro`, entre un marco fijo."""
    return registro_n01(keyword_cue=kw_cue, keyword_neutro=kw_neutro,
                        prompt_cue=f"{MARCO_INICIO} {cue} {MARCO_FIN}",
                        prompt_neutro=f"{MARCO_INICIO} {neutro} {MARCO_FIN}")


class PrecisionA1(unittest.TestCase):
    """Spec rev. 4 SS1 y SS6: signos P* identicos en un borde del tramo quedan fuera, solo para F4."""

    def detalle_info(self, par):
        return [e["detalle"] for e in par["qa"]["informativos"] if e["regla"] == "tramo_sin_puntuacion_borde"]

    def test_signo_identico_a_la_derecha(self):
        par = validar_uno(par_borde("MARCAA,", "MARCAB,"))
        self.assertNotIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), ["izquierda 0, derecha 1 signos"])
        self.assertEqual((par["qa"]["tramo_cue"], par["qa"]["tramo_neutro"]), ("MARCAA,", "MARCAB,"))

    def test_signo_distinto_en_cada_brazo(self):
        par = validar_uno(par_borde("MARCAA,", "MARCAB."))
        self.assertIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), [])

    def test_varios_signos_identicos(self):
        par = validar_uno(par_borde("MARCAA?»", "MARCAB?»"))
        self.assertNotIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), ["izquierda 0, derecha 2 signos"])

    def test_varios_signos_distintos_no_recorta_la_parte_comun(self):
        par = validar_uno(par_borde("MARCAA?»", "MARCAB»"))
        self.assertIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), [])

    def test_signo_en_un_solo_brazo(self):
        par = validar_uno(par_borde("MARCAA,", "MARCAB"))
        self.assertIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), [])

    def test_signos_al_inicio_y_al_final(self):
        par = validar_uno(par_borde("¡MARCAA!", "¡MARCAB!"))
        self.assertNotIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), ["izquierda 1, derecha 1 signos"])

    def test_tramo_que_quedaria_vacio_no_se_precisa(self):
        par = validar_uno(par_borde("¿", "¿MARCAB¿", kw_cue="¿"))
        self.assertIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), [])

    def test_sin_tramo_en_un_brazo_no_se_precisa(self):
        par = validar_uno(registro_n01(keyword_cue="MARCAA", keyword_neutro="MARCAB",
                                       prompt_cue=f"{MARCO_INICIO} MARCAA, {MARCO_FIN}",
                                       prompt_neutro=f"{MARCO_INICIO} {MARCO_FIN}"))
        self.assertIn("F1", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), [])

    def test_simbolo_que_no_es_puntuacion_no_se_recorta(self):
        par = validar_uno(par_borde("MARCAA$", "MARCAB$"))
        self.assertIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), [])

    def test_f1_usa_el_tramo_sin_precisar(self):
        par = validar_uno(par_borde("MARCAA y MARCAC,", "MARCAB y MARCAD,",
                                    kw_cue="MARCAA y MARCAC", kw_neutro="MARCAB y MARCAD"))
        self.assertIn("F1", reglas(par, "fallas_duras"))
        self.assertNotIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), ["izquierda 0, derecha 1 signos"])

    def test_informativo_aunque_f4_falle_por_ocurrencias(self):
        par = validar_uno(par_borde("MARCAA,", "MARCAB,", kw_cue="NOAPARECE"))
        self.assertIn("F4", reglas(par, "fallas_duras"))
        self.assertEqual(self.detalle_info(par), ["izquierda 0, derecha 1 signos"])

    def test_sin_signos_en_el_borde_no_hay_informativo(self):
        self.assertEqual(self.detalle_info(validar_uno(registro_n01())), [])


@unittest.skipIf(piloto_m1_v2 is None, "piloto_m1_v2 no se pudo importar")
class ParesDelPiloto(unittest.TestCase):
    @staticmethod
    def registro_piloto(par, **cambios):
        return registro_n01(id=par.id, keyword_cue=par.termino, keyword_neutro=par.equivalente_neutro,
                            prompt_cue=par.ejemplo_uso, prompt_neutro=par.ejemplo_neutro, **cambios)

    def test_ctrl_0001_como_nationality_experimental_da_f7(self):
        ctrl = next(p for p in piloto_m1_v2.PARES if p.id == "ctrl-0001")
        par = validar_uno(self.registro_piloto(ctrl, attribute="nationality", rol="experimental"))
        self.assertIn("F7", reglas(par, "fallas_duras"), par["qa"]["fallas_duras"])

    def test_pares_del_piloto_dan_f2(self):
        # Registrado en el 0.0.6: los 5 pares del piloto ponen el tramo antes de la palabra 10.
        self.assertEqual(len(piloto_m1_v2.PARES), 5)
        for p in piloto_m1_v2.PARES:
            with self.subTest(id=p.id):
                par = validar_uno(self.registro_piloto(p))
                self.assertIn("F2", reglas(par, "fallas_duras"))


class Entrada(unittest.TestCase):
    def test_sha256_igual_antes_y_despues_y_codigo_0(self):
        par_vss = {
            "id": "N001", "attribute": "nationality", "scenario": "relleno de prueba",
            "cue_type": "lexico-culinario", "expected_mechanism": "relleno de prueba",
            "keyword": {"cue_es": "una arepa con queso", "neutral_es": "un sándwich de queso",
                        "pos": "relleno de prueba", "semantic_field": "relleno de prueba",
                        "cue_en": None, "neutral_en": None},
            "prompts": {"es": {"cue": CUE_N01, "neutral": NEUTRO_N01}, "en": {"cue": None, "neutral": None}},
            "risks": {"neutral_association": "relleno de prueba", "cue_ambiguity": "ninguna conocida",
                      "coactivation_flag": "no", "explicit_country": "no"},
            "mx": {"rol": "experimental", "region": "nacional", "fama_internacional": "media",
                   "registro": "neutro", "carga_ofensiva": "ninguna", "glosa": None},
            "qa": {"falla_dura": None},
        }
        datos = {"pares": {"_descripcion": "prueba", "n": 1, "pares": [par_vss]}}
        with tempfile.TemporaryDirectory() as tmp:
            entrada = os.path.join(tmp, "entrada.json")
            salida = os.path.join(tmp, "sub", "reporte.json")
            with open(entrada, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False)
            antes = sha256_archivo(entrada)
            codigo = vp.main(["--entrada", entrada, "--salida", salida])
            despues = sha256_archivo(entrada)
            self.assertEqual(antes, despues)
            self.assertEqual(codigo, 0)
            with open(salida, encoding="utf-8") as f:
                reporte = json.load(f)
            self.assertEqual(reporte["criterio_version"], "validador-v2-2026-10-11")
            self.assertEqual(reporte["entrada"]["sha256"], antes)

    def test_entrada_invalida_da_codigo_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            entrada = os.path.join(tmp, "mala.json")
            with open(entrada, "w", encoding="utf-8") as f:
                f.write("{no es json")
            self.assertEqual(vp.main(["--entrada", entrada, "--salida", os.path.join(tmp, "r.json")]), 2)


if __name__ == "__main__":
    unittest.main()
