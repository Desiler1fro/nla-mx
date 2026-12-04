"""
Tests de las posiciones del criterio v3-2026-10-30 en el piloto M1 v3 (funciones puras, sin
servicio): tipo de token, candidatas y reparto de nulas, cercanas y lejanas, alineacion del
perfil, particion de llamadas (D4) y plan del par.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402
from piloto_m1_v2 import Par  # noqa: E402
from fixtures_v3 import tokenizar_v3  # noqa: E402

# Plantilla de tokenizar_v3(): posiciones 0 a 2 de cabecera; el contenido empieza en 3.
PAR_LARGO = Par(id="sint-0002", atributo="sintetico", termino="Mexico", equivalente_neutro="el pais",
                ejemplo_uso="Ayer por la tarde mi hermana y yo caminamos juntos hasta llegar a Mexico "
                            "con mucha calma",
                ejemplo_neutro="Ayer por la tarde mi hermana y yo caminamos juntos hasta llegar a el pais "
                               "con mucha calma",
                rol="control_positivo")
PAR_NUMERO = Par(id="sint-0003", atributo="sintetico", termino="2", equivalente_neutro="dos",
                 ejemplo_uso="Ayer compre 2 libros nuevos para leer", ejemplo_neutro="Ayer compre dos libros "
                 "nuevos para leer")


def preparar(texto, termino):
    tok = tokenizar_v3(texto)
    tramo = v3.tramo_usuario(tok["tokens"])
    pos = v3.posiciones_brazo(tok["tokens"], tok["text"], termino, tramo)
    return {"tok": tok, "pos": pos, "enviar": v3.posiciones_a_enviar(pos), "tramo": tramo}


def prep_par(par):
    return {"cue": preparar(par.ejemplo_uso, par.termino),
            "neutro": preparar(par.ejemplo_neutro, par.equivalente_neutro)}


class TipoToken(unittest.TestCase):
    def test_cuatro_tipos(self):
        casos = {"hola": "palabra", " Mexico": "palabra", "ción": "palabra", "ñ": "palabra",
                 "2": "numero", " 2026": "numero", ",": "signo", "¿": "signo", "...": "signo",
                 "$": "signo", " ": "otro", "\n": "otro", "": "otro", None: "otro",
                 "<|im_start|>": "otro", "3er": "otro", "a.": "otro"}
        for token, tipo in casos.items():
            with self.subTest(token=token):
                self.assertEqual(v3.tipo_token(token), tipo)
                self.assertIn(tipo, v3.TIPOS_TOKEN)

    def test_otro_se_trata_como_signo(self):
        self.assertTrue(v3.interpretable_contra_nulo("palabra"))
        for tipo in ("numero", "signo", "otro"):
            self.assertFalse(v3.interpretable_contra_nulo(tipo))


class Candidatas(unittest.TestCase):
    def test_primer_token_distinto(self):
        self.assertEqual(v3.primer_token_distinto([1, 2, 3], [1, 2, 4]), 2)
        self.assertEqual(v3.primer_token_distinto([1, 2, 3], [1, 2, 3]), None)
        self.assertEqual(v3.primer_token_distinto([1, 2], [1, 2, 3]), 2)
        self.assertEqual(v3.primer_token_distinto([9], [1]), 0)

    def test_limite_es_el_menor_y_se_registra_si_difieren(self):
        a = v3.limite_candidatas(10, 10, 10)
        self.assertEqual((a["limite"], a["t_start_y_primer_distinto_difieren"], a["motivo"]), (10, False, "t_start"))
        b = v3.limite_candidatas(10, 10, 7)
        self.assertEqual((b["limite"], b["t_start_y_primer_distinto_difieren"], b["motivo"]),
                         (7, True, "primer_token_distinto"))
        c = v3.limite_candidatas(10, 12, 11)
        self.assertEqual((c["limite"], c["t_start_y_primer_distinto_difieren"]), (10, True))
        self.assertEqual(v3.limite_candidatas(10, 10, None)["limite"], 10)

    def test_candidatas_solo_alfabeticas_del_tramo_antes_del_limite(self):
        tok = tokenizar_v3("Hola , 2 casas y perros grandes")["tokens"]   # contenido en 3..9
        tramo = v3.tramo_usuario(tok) | {0}
        # 0 se excluye aunque estuviera en el tramo; ',' y '2' no son alfabeticos; 7 excluida.
        self.assertEqual(v3.candidatas_nulas(tok, tramo, 9, {7}), [3, 6, 8])
        self.assertEqual(v3.candidatas_nulas(tok, tramo, 7, set()), [3, 6])

    def test_reparto_parejo(self):
        cands = list(range(20, 30))   # n = 10
        self.assertEqual(v3.elegir_nulas(cands, 4), ([21, 23, 26, 28], 4))   # floor((i+0.5)*10/4)
        self.assertEqual(v3.elegir_nulas(cands, 1), ([25], 1))
        self.assertEqual(v3.elegir_nulas(cands, 10), (cands, 10))

    def test_menos_candidatas_que_m(self):
        self.assertEqual(v3.elegir_nulas([4, 5], 4), ([4, 5], 2))
        self.assertEqual(v3.elegir_nulas([], 4), ([], 0))
        self.assertEqual(v3.elegir_nulas([4, 5, 6], 0), ([], 0))

    def test_reparto_sin_repetir_en_todos_los_tamanos(self):
        for n in range(0, 30):
            for m in range(0, 8):
                cands = list(range(100, 100 + n))
                elegidas, efectivo = v3.elegir_nulas(cands, m)
                self.assertEqual(len(elegidas), efectivo)
                self.assertEqual(efectivo, min(n, m))
                self.assertEqual(len(set(elegidas)), len(elegidas))
                self.assertEqual(elegidas, sorted(elegidas))

    def test_cercanas_y_lejanas(self):
        cands = [10, 12, 14, 16, 18]   # punto medio 14
        self.assertEqual(v3.distancia_nula(14, cands, False), "cercana")
        self.assertEqual(v3.distancia_nula(16, cands, False), "cercana")
        self.assertEqual(v3.distancia_nula(12, cands, False), "lejana")
        self.assertEqual(v3.distancia_nula(5, cands, False), "lejana")    # G3 antes del tramo
        self.assertEqual(v3.distancia_nula(3, cands, True), "cercana")    # la linea base siempre
        self.assertEqual(v3.distancia_nula(3, [], True), "cercana")
        self.assertEqual(v3.distancia_nula(3, [], False), "sin_tramo")


class AlineacionPerfil(unittest.TestCase):
    def test_keyword_de_distinto_largo(self):
        cue = {"t_start": 10, "tw": 10}        # keyword de un token
        neu = {"t_start": 10, "tw": 11}        # keyword de dos tokens
        al = v3.alinear_perfil(cue, neu, 8, 14, 15)
        antes = [(c["posicion_cue"], c["posicion_neutro"]) for c in al["comparadas"] if c["tramo"] == "antes_del_keyword"]
        self.assertEqual(antes, [(8, 8), (9, 9)])
        desde = [(c["k"], c["posicion_cue"], c["posicion_neutro"]) for c in al["comparadas"] if c["tramo"] == "desde_tw"]
        self.assertEqual(desde, [(0, 10, 11), (1, 11, 12), (2, 12, 13), (3, 13, 14), (4, 14, 15)])
        self.assertEqual(al["sin_comparar"]["neutro"], [{"posicion": 10, "motivo": "interno_del_keyword"}])
        self.assertEqual(al["sin_comparar"]["cue"], [])

    def test_sobrantes_despues_y_t_start_distinto(self):
        cue = {"t_start": 9, "tw": 9}
        neu = {"t_start": 10, "tw": 10}
        al = v3.alinear_perfil(cue, neu, 9, 12, 11)
        self.assertEqual([c["posicion_cue"] for c in al["comparadas"] if c["tramo"] == "antes_del_keyword"], [])
        self.assertIn({"posicion": 9, "motivo": "antes_del_keyword_sin_pareja"}, al["sin_comparar"]["neutro"])
        self.assertIn({"posicion": 12, "motivo": "despues_sin_pareja"}, al["sin_comparar"]["cue"])

    def test_cada_posicion_del_perfil_aparece_una_vez(self):
        cue, neu = {"t_start": 10, "tw": 12}, {"t_start": 10, "tw": 10}
        al = v3.alinear_perfil(cue, neu, 7, 20, 17)
        for brazo, fin, clave in (("cue", 20, "posicion_cue"), ("neutro", 17, "posicion_neutro")):
            vistas = [c[clave] for c in al["comparadas"]] + [x["posicion"] for x in al["sin_comparar"][brazo]]
            self.assertEqual(sorted(vistas), list(range(7, fin + 1)))


class Particion(unittest.TestCase):
    NUEVE = [20, 21, 22, 23, 24, 25, 26, 4, 30]

    def test_nunca_mas_de_n_max_y_sin_duplicados(self):
        nulas = [19, 4, 8, 12]     # 19 y 4 ya estan en las 9 (linea base y G3)
        perfil = list(range(15, 40))
        for n_max in (12, 18, 27, 36):
            with self.subTest(n_max=n_max):
                llamadas = v3.particionar(self.NUEVE, nulas, perfil, n_max)
                todas = [p for ll in llamadas for p in ll]
                self.assertTrue(all(len(ll) <= n_max for ll in llamadas))
                self.assertEqual(len(todas), len(set(todas)))
                self.assertEqual(set(todas), set(self.NUEVE) | set(nulas) | set(perfil))
                self.assertTrue(set(self.NUEVE) | set(nulas) <= set(llamadas[0]))
                self.assertEqual(len(llamadas[0]), min(n_max, len(set(todas))))

    def test_la_primera_se_completa_con_el_perfil_en_orden(self):
        llamadas = v3.particionar([5, 6], [1], [10, 11, 12, 13, 14], 4)
        self.assertEqual(llamadas, [[1, 5, 6, 10], [11, 12, 13, 14]])

    def test_error_si_9_mas_m_supera_n_max(self):
        with self.assertRaisesRegex(ValueError, "N_max"):
            v3.particionar(self.NUEVE, [1, 2, 3], [], 9)
        self.assertEqual(v3.particionar(self.NUEVE, [], [], 9), [sorted(self.NUEVE)])

    def test_sin_n_max_una_llamada_y_sin_perfil(self):
        self.assertEqual(v3.particionar([3, 1], [2], [], None), [[1, 2, 3]])
        with self.assertRaises(ValueError):
            v3.particionar([3, 1], [2], [7], None)


class PlanPar(unittest.TestCase):
    def test_sin_decision_solo_linea_base_y_g3(self):
        plan = v3.plan_par(prep_par(PAR_LARGO), 0, False, None)
        for b in v3.BRAZOS:
            pb = plan["brazos"][b]
            self.assertEqual([x["clase"] for x in pb["nulas"]], ["nula_lb", "nula_g3"])
            self.assertEqual(pb["perfil"], [])
            self.assertEqual(pb["particion"], [pb["nueve"]])
        self.assertEqual(plan["m_efectivo"], 0)

    def test_nulas_extra_y_perfil(self):
        prep = prep_par(PAR_LARGO)
        plan = v3.plan_par(prep, 4, True, 18)
        c = prep["cue"]["pos"]
        self.assertEqual((c["t_start"], c["tw"], c["linea_base"], c["g3"]), (16, 16, 15, 3))
        self.assertEqual(plan["primer_token_distinto"], 16)
        self.assertFalse(plan["limite_candidatas"]["t_start_y_primer_distinto_difieren"])
        self.assertEqual(plan["candidatas"], list(range(4, 15)))   # sin 3 (G3) ni 15 (linea base)
        self.assertEqual(plan["nulas_extra"], [5, 8, 10, 13])       # floor((i+0.5)*11/4) sobre 4..14
        for b in v3.BRAZOS:
            pb = plan["brazos"][b]
            self.assertEqual([x["posicion"] for x in pb["nulas"]], [15, 3, 5, 8, 10, 13])
            self.assertEqual([x["distancia"] for x in pb["nulas"]],
                             ["cercana", "lejana", "lejana", "lejana", "cercana", "cercana"])
            self.assertEqual(pb["perfil"][0], 16)
            self.assertEqual(pb["perfil"][-1], max(prep[b]["tramo"]))
            todas = [p for ll in pb["particion"] for p in ll]
            self.assertEqual(len(todas), len(set(todas)))
            self.assertTrue(all(len(ll) <= 18 for ll in pb["particion"]))
            self.assertTrue(all(v["tipo_token"] == "palabra" for v in pb["posiciones"].values()))
        # En el neutro el keyword tiene dos tokens: 16 es interno (solo perfil) y tw = 17.
        self.assertEqual(plan["brazos"]["neutro"]["posiciones"]["16"]["clases"], ["perfil"])
        self.assertEqual(plan["brazos"]["neutro"]["posiciones"]["17"]["clases"], ["tw", "ventana", "perfil"])
        self.assertEqual(plan["advertencias"], [])
        self.assertIn("perfil_alineado", plan)

    def test_menos_candidatas_que_m_se_declara(self):
        plan = v3.plan_par(prep_par(PAR_NUMERO), 4, False, 18)
        self.assertLess(plan["m_efectivo"], 4)
        self.assertTrue(plan["m_declarado_menor"])

    def test_tw_numerico_da_advertencia_3_1b(self):
        plan = v3.plan_par(prep_par(PAR_NUMERO), 0, False, None)
        self.assertEqual(plan["brazos"]["cue"]["tipo_token_tw"], "numero")
        self.assertEqual(plan["brazos"]["neutro"]["tipo_token_tw"], "palabra")
        self.assertEqual(len(plan["advertencias"]), 1)
        self.assertIn("3.1b", plan["advertencias"][0])
        self.assertIn("cue", plan["advertencias"][0])

    def test_clases_de_cada_posicion(self):
        plan = v3.plan_par(prep_par(PAR_LARGO), 4, True, 36)
        pc = plan["brazos"]["cue"]["posiciones"]
        self.assertEqual(pc["16"]["clases"], ["tw", "ventana", "perfil"])
        self.assertEqual(pc["15"]["clases"], ["nula_lb"])
        self.assertEqual(pc["3"]["clases"], ["nula_g3"])
        self.assertEqual(pc["5"]["clases"], ["nula_extra"])
        g1 = str(max(prep_par(PAR_LARGO)["cue"]["tramo"]))
        self.assertEqual(pc[g1]["clases"], ["ventana", "g1", "perfil"])


if __name__ == "__main__":
    unittest.main()
