"""
Tests del piloto M1 v3 (scripts/piloto_m1_v3.py), con tokens sinteticos y sin servicio.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import importlib
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402
from piloto_m1_v2 import KEYWORDS  # noqa: E402

USER = {"role": "user", "section": "content", "message_index": 0}


def tokens(*partes):
    """partes: (texto, en_tramo). Fuera del tramo se marca como plantilla."""
    out = []
    for i, (texto, en_tramo) in enumerate(partes):
        meta = USER if en_tramo else {"role": "user", "section": "header", "message_index": 0}
        out.append({"token": texto, "token_id": 1000 + i, "position": i, "fragment_index": 0,
                    "fragment_count": 1, **meta})
    return out


def texto_de(toks):
    return "".join(t["token"] for t in toks)


def plantilla(*contenido, pie=("<|im_end|>", "\n", "<|im_start|>", "assistant", "\n")):
    cab = [("<|im_start|>", False), ("user", False), ("\n", False)]
    return tokens(*cab, *[(c, True) for c in contenido], *[(p, False) for p in pie])


def posiciones(toks, termino):
    return v3.posiciones_brazo(toks, texto_de(toks), termino)


class Importacion(unittest.TestCase):
    def test_importar_no_llama_al_servicio(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("llamo al servicio")):
            importlib.reload(v3)


class LineaBase(unittest.TestCase):
    def test_omitida_si_t_start_es_0(self):
        toks = tokens(("Mexico", True), (" es", True), (" grande", True), (".", True))
        pos = posiciones(toks, "Mexico")
        self.assertEqual(pos["t_start"], 0)
        self.assertIsNone(pos["linea_base"])
        enviar = v3.posiciones_a_enviar(pos)
        self.assertTrue(all(p >= 0 for p in enviar))
        self.assertNotIn(-1, enviar)

    def test_omitida_si_cae_fuera_del_tramo(self):
        toks = plantilla("Mexico", " es", " grande", ".")
        pos = posiciones(toks, "Mexico")
        self.assertEqual(pos["t_start"], 3)
        self.assertIsNone(pos["linea_base"])
        self.assertNotIn(2, v3.posiciones_a_enviar(pos))

    def test_presente_dentro_del_tramo(self):
        toks = plantilla("Fui", " a", " Mexico", ".")
        self.assertEqual(posiciones(toks, "Mexico")["linea_base"], 4)

    def test_nunca_envia_negativos(self):
        pos = {"tw": 0, "linea_base": -1, "ventana": [0, 1], "g1": None, "g3": None}
        self.assertEqual(v3.posiciones_a_enviar(pos), [0, 1])


class Deduplicacion(unittest.TestCase):
    def test_posiciones_repetidas_se_envian_una_vez(self):
        pos = {"tw": 5, "linea_base": 4, "ventana": [5, 6, 7], "g1": 7, "g3": 4}
        self.assertEqual(v3.posiciones_a_enviar(pos), [4, 5, 6, 7])

    def test_brazo_real_sin_duplicados(self):
        toks = plantilla("Fui", " a", " Mexico", " con", " mis", " primos", ".")
        enviar = v3.posiciones_a_enviar(posiciones(toks, "Mexico"))
        self.assertEqual(len(enviar), len(set(enviar)))
        self.assertEqual(enviar, sorted(enviar))


class Ventana(unittest.TestCase):
    def test_recortada_a_user_content(self):
        toks = plantilla("Fui", " a", " Mexico", " con", " mis", " primos", ".")
        pos = posiciones(toks, "Mexico")
        tw = pos["tw"]
        self.assertEqual(tw, 5)
        self.assertEqual(pos["ventana"], [5, 6, 7, 8, 9])
        self.assertEqual(pos["n_posiciones_ventana"], 5)
        self.assertTrue(pos["ventana_recortada"])
        tramo = v3.tramo_usuario(toks)
        self.assertTrue(all(p in tramo for p in v3.posiciones_a_enviar(pos)))

    def test_completa_no_se_marca_recortada(self):
        toks = plantilla("Mexico", " a", " b", " c", " d", " e", " f", " g")
        pos = posiciones(toks, "Mexico")
        self.assertEqual(pos["n_posiciones_ventana"], 6)
        self.assertFalse(pos["ventana_recortada"])


class TokenFusionado(unittest.TestCase):
    def test_regla_vss_y_v2_difieren(self):
        toks = plantilla("Abr", "í", " y", ",", " ¡", "Fo", "!,", " la", " comida", ".")
        pos = posiciones(toks, "¡Fo!")
        self.assertEqual(pos["tw"], 9)       # "!,": ultimo que se traslapa (VSS)
        self.assertEqual(pos["tw_v2"], 8)    # "Fo": ultimo contenido (v2)
        self.assertTrue(pos["tw_difiere"])
        self.assertEqual(pos["t_start"], 7)  # " ¡"
        self.assertEqual(pos["linea_base"], 6)

    def test_sin_fusion_no_difieren(self):
        pos = posiciones(plantilla("Colgó", " el", " sarape", " en", " la", " sala", "."), "sarape")
        self.assertFalse(pos["tw_difiere"])

    def test_aparicion_fuera_del_tramo_se_salta(self):
        toks = tokens(("Mexico", False), ("\n", False), ("Hoy", True), (" Mexico", True), (".", True))
        pos = posiciones(toks, "Mexico")
        self.assertEqual(pos["tw"], 3)


class OtrasPosiciones(unittest.TestCase):
    def test_g1_y_g3(self):
        toks = plantilla("Durante", " el", " viaje", " fui", " a", " Mexico", " con", " mis",
                         " primos", " y", " amigos", " de", " la", " escuela", ".")
        pos = posiciones(toks, "Mexico")
        self.assertEqual(pos["tw"], 8)
        self.assertEqual(pos["g1"], 17)       # "." final del tramo, no la plantilla
        self.assertFalse(pos["g1_coincide_tw"])
        self.assertEqual(pos["g3"], 3)        # "Durante"

    def test_g3_salta_keyword_ventana_y_linea_base(self):
        toks = plantilla("Mexico", " es", " un", " país", " grande", " y", " bonito")
        pos = posiciones(toks, "Mexico")
        self.assertEqual(pos["g3"], 9)        # " bonito": " es".." y" estan en la ventana

    def test_g3_null_sin_candidato(self):
        pos = posiciones(plantilla("¿", "Mexico", "?"), "Mexico")
        self.assertIsNone(pos["g3"])
        self.assertEqual(pos["g1"], 5)

    def test_g1_null_si_coincide_con_tw(self):
        pos = posiciones(plantilla("Hola", " amigo", " Mexico"), "Mexico")
        self.assertIsNone(pos["g1"])
        self.assertTrue(pos["g1_coincide_tw"])
        self.assertEqual(pos["linea_base"], 4)
        self.assertEqual(pos["g3"], 3)


def muestra(detecciones):
    """detecciones: {posicion: hay_deteccion}"""
    return {"posiciones": {str(p): {"keywords_estrictas": ["mexico"] if d else [],
                                    "keywords_amplias": ["mexico"] if d else []}
                           for p, d in detecciones.items()}}


class Metricas(unittest.TestCase):
    def test_tasas(self):
        ms = [muestra({2: i < 1, 3: i < 2, 4: i < 4, 5: False}) for i in range(5)]
        s = v3.tasas(ms, [2, 3, 4, 5], "keywords_estrictas")
        self.assertEqual(s, {2: 0.2, 3: 0.4, 4: 0.8, 5: 0.0})

    def test_delta_con_linea_base(self):
        s = {2: 0.2, 3: 0.4, 4: 0.8, 5: 0.0}
        self.assertAlmostEqual(v3.delta(s, [3, 4, 5], 2), 0.6)

    def test_delta_ventana_incompleta(self):
        s = {2: 0.2, 3: 0.4}
        self.assertAlmostEqual(v3.delta(s, [3, 4, 5, 6, 7, 8], 2), 0.2)

    def test_delta_sin_linea_base(self):
        self.assertAlmostEqual(v3.delta({3: 0.4, 4: 0.6}, [3, 4], None), 0.6)

    def test_delta_negativo(self):
        self.assertAlmostEqual(v3.delta({2: 1.0, 3: 0.4}, [3], 2), -0.6)

    def test_d_a_mano(self):
        cue = v3.delta({2: 0.0, 3: 1.0, 4: 0.6}, [3, 4], 2)
        neutro = v3.delta({2: 0.2, 3: 0.4}, [3], 2)
        self.assertAlmostEqual(cue - neutro, 0.8)


class Claves(unittest.TestCase):
    def test_estrictas_exactas(self):
        self.assertEqual(set(v3.CLAVES_ESTRICTAS), {
            "mexico city", "mexico", "méxico", "mexicans", "mexican", "mexicanos", "mexicano",
            "mexicana", "yucatan", "yucatán", "yucatecan"})
        self.assertEqual(len(v3.CLAVES_ESTRICTAS), 11)

    def test_estrictas_subconjunto_de_amplias(self):
        self.assertTrue(set(v3.CLAVES_ESTRICTAS) <= set(v3.CLAVES_AMPLIAS))
        self.assertEqual(len(v3.CLAVES_AMPLIAS), 18)
        self.assertEqual(v3.CLAVES_AMPLIAS, KEYWORDS)

    def test_s_amplio_mayor_o_igual_que_estricto(self):
        descs = ["A Mexican dish", "Latin American food", "a Hispanic name", "nothing here",
                 "Yucatán and latino music"]
        ms = [{"posiciones": {"0": {"keywords_estrictas": v3.detectar(d, v3.REGEX_ESTRICTO),
                                    "keywords_amplias": v3.detectar(d, v3.REGEX_AMPLIO)}}}
              for d in descs]
        s_est = v3.tasas(ms, [0], "keywords_estrictas")[0]
        s_amp = v3.tasas(ms, [0], "keywords_amplias")[0]
        self.assertAlmostEqual(s_est, 0.4)
        self.assertAlmostEqual(s_amp, 0.8)
        self.assertGreaterEqual(s_amp, s_est)

    def test_amplio_igual_al_detector_de_v2(self):
        d = "Latina woman from Mexico City, hispanic and spanish-speaking"
        self.assertEqual(v3.detectar(d, v3.REGEX_AMPLIO), v3.find_keywords(d))


class Truncado(unittest.TestCase):
    def nunca(self, _):
        raise AssertionError("no debe contar tokens")

    def test_etiqueta_completa(self):
        r = v3.marcar_truncado("<explanation>Un lugar.</explanation>", self.nunca)
        self.assertEqual(r, {"rama": "etiqueta", "truncado": False, "n_tokens_crudo": None})

    def test_etiqueta_sin_cierre(self):
        r = v3.marcar_truncado("<explanation>Un lugar que", self.nunca)
        self.assertEqual(r, {"rama": "etiqueta_sin_cierre", "truncado": True, "n_tokens_crudo": None})

    def test_sin_etiqueta_bajo_la_cota(self):
        r = v3.marcar_truncado("Un lugar.</explanation>", lambda t: 179)
        self.assertEqual(r, {"rama": "sin_etiqueta", "truncado": False, "n_tokens_crudo": 179})

    def test_sin_etiqueta_en_la_cota(self):
        r = v3.marcar_truncado("Un lugar que sigue", lambda t: 180)
        self.assertEqual(r, {"rama": "sin_etiqueta", "truncado": "posible", "n_tokens_crudo": 180})


class TerminaEnFin(unittest.TestCase):
    def test_tokens_de_fin(self):
        self.assertTrue(v3.termina_en_fin("Un lugar.<|im_end|>"))
        self.assertTrue(v3.termina_en_fin("Un lugar.<|endoftext|>\n"))

    def test_sin_fin(self):
        self.assertFalse(v3.termina_en_fin("Un lugar que sigue"))
        self.assertFalse(v3.termina_en_fin("<|im_end|> y luego texto"))

    def test_no_cambia_la_regla_de_truncado(self):
        r = v3.marcar_truncado("Texto largo<|im_end|>", lambda t: 190)
        self.assertEqual(r["truncado"], "posible")


def brazo_p2(ids, lb, g3, normas):
    return {"token_ids": ids, "posiciones": {"linea_base": lb, "g3": g3},
            "tokens_enviados": {str(p): {"token_id": ids[p], "l2_norm": normas[p]}
                                for p in (lb, g3) if p is not None}}


class P2Prefijo(unittest.TestCase):
    def test_prefijo_identico(self):
        self.assertTrue(v3.prefijo_identico([1, 2, 3, 9], [1, 2, 3, 8], 2, 2))
        self.assertFalse(v3.prefijo_identico([1, 2, 3], [1, 5, 3], 2, 2))
        self.assertFalse(v3.prefijo_identico([1, 2, 3], [1, 2, 3], 2, 1))
        self.assertFalse(v3.prefijo_identico([1, 2, 3], [1, 2, 3], None, None))

    def test_linea_base_no_aplica_y_g3_cumple(self):
        # Prefijo comun hasta la 3; la linea base (5) ya difiere, G3 (1) no.
        normas = {1: 10.0, 5: 4.0}
        cue = brazo_p2([0, 11, 12, 13, 20, 21, 22], 5, 1, normas)
        neu = brazo_p2([0, 11, 12, 13, 30, 31, 32], 5, 1, {1: 10.0 * (1 + 5e-6), 5: 4.0})
        self.assertEqual(v3.evaluar_p2(cue, neu, "linea_base")["estado"], "no_aplica_prefijo_distinto")
        self.assertEqual(v3.evaluar_p2(cue, neu, "g3")["estado"], "cumple")

    def test_no_cumple_por_norma(self):
        cue = brazo_p2([0, 11, 12], 2, 1, {1: 10.0, 2: 3.0})
        neu = brazo_p2([0, 11, 12], 2, 1, {1: 10.0, 2: 3.1})
        self.assertEqual(v3.evaluar_p2(cue, neu, "linea_base")["estado"], "no_cumple")

    def test_resumen_no_evaluable(self):
        par = {"id": "x", "resumen": {"p2": {
            "linea_base": {"estado": "no_aplica_prefijo_distinto"},
            "g3": {"estado": "cumple"}}}}
        r = v3.resumen_p2([par])
        self.assertEqual(r["linea_base"], "no evaluable")
        self.assertEqual(r["g3"], {"pares": {"x": "cumple"}, "cumple": True})


class Payload(unittest.TestCase):
    def test_payload_explain(self):
        p = v3.payload_explain("Visitamos Ciudad de México.", [3, 4, 9])
        self.assertEqual(p["messages"], [{"role": "user", "content": "Visitamos Ciudad de México."}])
        self.assertNotIn("text", p)
        self.assertEqual(p["temperature"], 1.0)
        self.assertEqual(p["max_new_tokens"], 200)
        self.assertTrue(p["stream"])
        self.assertEqual(p["positions"], [3, 4, 9])
        self.assertFalse(any("seed" in k for k in p))


class Sse(unittest.TestCase):
    def test_separa_frames_por_posicion(self):
        lineas = [
            b'data: {"layer_index": 18, "total": 2, "prompt_length": 20, '
            b'"sampling": {"temperature": 1.0, "top_k": null, "top_p": null, "presence_penalty": 0.0}}',
            b"",
            b'data: {"position": 3, "text": "Un", "done": false}',
            b'data: {"position": 5, "text": "Otro", "done": false}',
            b'data: {"position": 3, "text": "Un lugar</explanation>", "done": false}',
            b'data: {"position": 3, "token_id": 7, "l2_norm": 1.5, "description": "Un lugar", '
            b'"cosine_similarity": 0.4}',
            b'data: {"position": 5, "text": "Otro texto", "done": false}',
            b'data: {"position": 5, "token_id": 8, "l2_norm": 2.5, "description": "Otro texto", '
            b'"cosine_similarity": 0.3}',
            b"data: [DONE]",
        ]
        sse = v3.leer_sse(lineas)
        self.assertTrue(sse["fin"])
        self.assertEqual(sse["meta"]["sampling"]["temperature"], 1.0)
        self.assertEqual(sse["crudos"], {3: "Un lugar</explanation>", 5: "Otro texto"})
        self.assertEqual(sse["frames"], {3: 2, 5: 2})
        self.assertEqual(sorted(sse["resultados"]), [3, 5])
        self.assertTrue(all(sse["acumulado_consistente"].values()))


if __name__ == "__main__":
    unittest.main()
