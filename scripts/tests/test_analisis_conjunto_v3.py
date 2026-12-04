"""
Tests de scripts/analisis_conjunto_v3.py (plan v2 de la Parte B, secciones 2 y 5.2). Sin servicio
ni DB: el nucleo con valores del criterio y metodos independientes; la lectura con resultados.json
sinteticos de fixtures_analisis_v3 (con textos marcadores que no pueden aparecer en la consola).

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import math
import os
import sys
import unittest
from fractions import Fraction as Fr

DIR_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, DIR_SCRIPTS)

import analisis_conjunto_v3 as ac  # noqa: E402


def riesgo_por_enumeracion(c, k, p):
    """P(X - Y >= c) contando los 2^(2k) resultados de Bernoulli (independiente de pmf_binomial)."""
    p = Fr(p)
    por_unos = [0] * (2 * k + 1)        # resultados con x - y >= c, por numero total de exitos
    for mascara in range(1 << (2 * k)):
        x = bin(mascara & ((1 << k) - 1)).count("1")
        y = bin(mascara >> k).count("1")
        if x - y >= c:
            por_unos[x + y] += 1
    return sum(n * p ** u * (1 - p) ** (2 * k - u) for u, n in enumerate(por_unos))


def cdf_exacta(n, x, p):
    p = Fr(p)
    return sum(math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(x + 1))


def densidad_t(t, nu):
    return math.exp(math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2)) / math.sqrt(nu * math.pi) * \
        (1 + t * t / nu) ** (-(nu + 1) / 2)


def simpson(f, a, b, n=20000):
    h = (b - a) / n
    return h / 3 * (f(a) + f(b) + 4 * sum(f(a + (2 * i - 1) * h) for i in range(1, n // 2 + 1))
                    + 2 * sum(f(a + 2 * i * h) for i in range(1, n // 2)))


def frontera(c, k=8, bits=40):
    """Mayor diadico p <= 1/2 con R(c; p) <= 1/20 y el siguiente."""
    lo, hi = 0, 1 << (bits - 1)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ac.riesgo(c, Fr(mid, 1 << bits), k) <= ac.ALFA:
            lo = mid
        else:
            hi = mid
    return Fr(lo, 1 << bits), Fr(hi, 1 << bits)


class Riesgo(unittest.TestCase):
    """Prueba 5: R(c; K, p)."""

    def test_respaldo_registrado_4_4(self):
        # Criterio 4.4: K = 8, c = 3, riesgo 1.8 %; K = 5, c = 3, riesgo 0.52 % (tasa 10 %).
        self.assertEqual(round(float(ac.riesgo(3, Fr(1, 10), 8)), 3), 0.018)
        self.assertEqual(round(float(ac.riesgo(3, Fr(1, 10), 5)), 4), 0.0052)
        self.assertEqual(ac.c_modelo(Fr(1, 10), 8)["c_mod"], 3)
        self.assertEqual(ac.c_modelo(Fr(1, 10), 5)["c_mod"], 3)

    def test_tabla_15_del_criterio(self):
        # Criterio 15 (K = 5), en %, con el redondeo de la tabla; ~0 como < 0.005 %.
        tabla = {Fr(2, 100): (8.7, 0.35, 0.01, None), Fr(5, 100): (18, 1.8, 0.09, None),
                 Fr(10, 100): (27, 5.1, 0.52, 0.03), Fr(15, 100): (32, 8.4, 1.3, 0.1)}
        for p, fila in tabla.items():
            for c, esperado in zip((1, 2, 3, 4), fila):
                with self.subTest(p=float(p), c=c):
                    real = float(ac.riesgo(c, p, 5)) * 100
                    if esperado is None:
                        self.assertLess(real, 0.005)
                    else:
                        cifras = len(str(esperado).split(".")[1]) if "." in str(esperado) else 0
                        self.assertEqual(round(real, cifras), esperado)

    def test_contra_enumeracion_independiente(self):
        for k in range(2, 9):
            for p in (Fr(1, 20), Fr(3, 10)):
                for c in (1, 2, k):
                    with self.subTest(k=k, p=float(p), c=c):
                        self.assertEqual(ac.riesgo(c, p, k), riesgo_por_enumeracion(c, k, p))

    def test_valores_no_registrados_informativos(self):
        # Chat del 14 nov (no registrados; plan v2, 5.1): solo se comprueba que coinciden.
        self.assertAlmostEqual(float(ac.riesgo(2, Fr(5, 100))), 0.0396, places=4)
        self.assertAlmostEqual(float(ac.riesgo(3, Fr(10, 100))), 0.0184, places=4)
        for c, valor in ((1, 0.0067465), (2, 0.0589), (3, 0.1827)):
            lo, hi = frontera(c)
            self.assertAlmostEqual(float(lo), valor, places=4 if c > 1 else 7)
            self.assertEqual(ac.c_modelo(lo)["c_mod"], c)
            self.assertEqual(ac.c_modelo(hi)["c_mod"], c + 1)

    def test_c_mod_sin_ninguno(self):
        # Con K = 8, R(8; p) = p^8 (1 - p)^8 <= 2^-16: siempre hay c_mod <= 8. Con K = 1 y p = 1/2,
        # R(1) = 1/4 > 1/20: c_mod = K + 1.
        self.assertLessEqual(ac.riesgo(8, Fr(1, 2)), Fr(1, 1 << 16))
        self.assertEqual(ac.c_modelo(Fr(1, 2), 1)["c_mod"], 2)
        self.assertEqual(ac.riesgo(9, Fr(1, 2)), 0)


class ClopperPearson(unittest.TestCase):
    """Prueba 6."""

    def test_x_cero_forma_cerrada(self):
        for n in (96, 2784):
            with self.subTest(n=n):
                lo, hi = ac.clopper_pearson_superior(0, n)
                self.assertEqual(hi - lo, Fr(1, 1 << ac.BITS_P))
                self.assertAlmostEqual(float(hi), 1 - 0.05 ** (1 / n), delta=1e-15)

    def test_extremos_de_la_biseccion(self):
        for x, n in ((0, 96), (3, 96), (11, 96)):
            with self.subTest(x=x, n=n):
                lo, hi = ac.clopper_pearson_superior(x, n)
                self.assertGreaterEqual(cdf_exacta(n, x, lo), ac.ALFA)
                self.assertLess(cdf_exacta(n, x, hi), ac.ALFA)
        lo, hi = ac.clopper_pearson_superior(11, 2784)
        escala = 1 << ac.BITS_P
        self.assertTrue(ac.cdf_binomial_cumple(2784, 11, int(lo * escala)))
        self.assertFalse(ac.cdf_binomial_cumple(2784, 11, int(hi * escala)))

    def test_x_igual_a_n(self):
        self.assertEqual(ac.clopper_pearson_superior(5, 5), (1, 1))

    def test_frontera_de_c_1(self):
        # c1-fondo.txt (plan v2, 2.7): con SumN = 2784, Sumx = 11 queda bajo la frontera y 12 no.
        lo_f, hi_f = frontera(1, bits=64)
        self.assertLessEqual(ac.clopper_pearson_superior(11, 2784)[1], lo_f)
        self.assertGreater(ac.clopper_pearson_superior(12, 2784)[0], hi_f)


class TStudent(unittest.TestCase):
    """Prueba 7."""

    def test_cdf_contra_simpson(self):
        for nu in (1, 2, 10, 28):
            with self.subTest(nu=nu):
                t = float(ac.t_cuantil_95(nu))
                integral = 0.5 + simpson(lambda u: densidad_t(u, nu), 0.0, t)
                self.assertAlmostEqual(integral, 0.95, delta=1e-9)
                self.assertAlmostEqual(ac.t_cdf(t, nu), 0.5 + simpson(lambda u: densidad_t(u, nu), 0.0, t),
                                       delta=1e-9)

    def test_valor_de_tablas_informativo(self):
        # t(0.95, 28) = 1.7011 (tablas; no registrado).
        self.assertAlmostEqual(float(ac.t_cuantil_95(28)), 1.7011, places=4)

    def test_simetria(self):
        self.assertAlmostEqual(ac.t_cdf(-1.3, 5) + ac.t_cdf(1.3, 5), 1.0, places=14)


class Directo(unittest.TestCase):
    """Prueba 8: F1."""

    def test_sin_c_posible_con_j_18(self):
        # Con J = 18, (0 + 1) / 19 > 1/20 para todo c: c_dir = 9.
        self.assertEqual(ac.c_directo([0] * 18)["c_dir"], 9)

    def test_frontera_j_19(self):
        # Con J = 19 y ninguna posicion >= c, (0 + 1) / 20 = 1/20 <= 1/20: c_dir = 1.
        r = ac.c_directo([0] * 19)
        self.assertEqual(r["c_dir"], 1)
        self.assertEqual(r["por_c"][0]["riesgo"], Fr(1, 20))

    def test_frontera_j_174(self):
        siete = ac.c_directo([1] * 7 + [0] * 167)
        ocho = ac.c_directo([1] * 8 + [0] * 166)
        self.assertEqual((siete["J"], siete["c_dir"]), (174, 1))
        self.assertEqual(siete["por_c"][0]["riesgo"], Fr(8, 175))
        self.assertEqual(ocho["c_dir"], 2)
        self.assertEqual(ocho["por_c"][0]["riesgo"], Fr(9, 175))
        self.assertEqual(ac.riesgo_empirico([1] * 8 + [0] * 166, 1), Fr(9, 175))


class BinomialYHolm(unittest.TestCase):
    """Prueba 10 (parte del nucleo)."""

    def test_cola_superior_a_mano(self):
        self.assertEqual(ac.binomial_cola_superior(3, Fr(1, 2), 2), Fr(1, 2))
        self.assertEqual(ac.binomial_cola_superior(28, Fr(1, 7), 0), 1)
        self.assertEqual(ac.binomial_cola_superior(4, Fr(1, 3), 5), 0)
        self.assertEqual(ac.binomial_cola_superior(4, Fr(1, 3), 4), Fr(1, 81))

    def test_holm(self):
        self.assertEqual(ac.holm({"N": Fr(3, 100)}), {"N": Fr(3, 100)})
        self.assertEqual(ac.holm({"A": Fr(1, 100), "B": Fr(4, 100)}), {"A": Fr(2, 100), "B": Fr(4, 100)})
        self.assertEqual(ac.holm({"A": Fr(3, 100), "B": Fr(1, 100)}), {"B": Fr(2, 100), "A": Fr(3, 100)})
        self.assertEqual(ac.holm({"A": Fr(6, 10), "B": Fr(7, 10)}), {"A": 1, "B": 1})


class BenjaminiHochberg(unittest.TestCase):
    """Prueba 11."""

    def test_caso_de_libro(self):
        p = [("a", Fr(1, 100)), ("b", Fr(3, 100)), ("c", Fr(35, 1000)), ("d", Fr(2, 10)), ("e", Fr(1))]
        r = ac.benjamini_hochberg(p)
        self.assertEqual(r["umbrales"], [Fr(i, 50) for i in range(1, 6)])
        self.assertEqual((r["k"], r["candidatos"]), (3, ["a", "b", "c"]))

    def test_paso_hacia_arriba(self):
        r = ac.benjamini_hochberg([("x", Fr(7, 100)), ("y", Fr(6, 100))])
        self.assertEqual((r["k"], r["candidatos"]), (2, ["y", "x"]))   # 0.06 > 0.05, pero 0.07 <= 0.10

    def test_m_explicito_y_ninguno(self):
        r = ac.benjamini_hochberg([("x", Fr(2, 100))], m=29)
        self.assertEqual(r["umbrales"], [Fr(1, 290)])
        self.assertEqual((r["k"], r["candidatos"]), (0, []))


class Redondeo(unittest.TestCase):
    """Prueba 12 (B2-P15)."""

    def test_raiz_hacia_arriba(self):
        for q in (Fr(0), Fr(2), Fr(1, 3), Fr(7, 2784), Fr(10 ** 6)):
            with self.subTest(q=q):
                r = ac.raiz_arriba(q)
                self.assertGreaterEqual(r * r, q)
                paso = r - Fr(1, 1 << ac.BITS_P)
                self.assertTrue(paso < 0 or paso * paso < q)

    def test_t_hacia_arriba(self):
        for nu in (1, 5, 28):
            with self.subTest(nu=nu):
                t = ac.t_cuantil_95(nu)
                self.assertEqual((t * (1 << ac.BITS_T)).denominator, 1)
                self.assertGreaterEqual(ac.t_cdf(float(t), nu), 0.95)
                self.assertLess(ac.t_cdf(float(t - Fr(3, 1 << ac.BITS_T)), nu), 0.95)

    def test_t_hacia_arriba_contra_forma_cerrada(self):
        # Independiente de t_cdf: t(0.95, 1) = tan(0.45 pi); t(0.95, 2) = (2p - 1) / sqrt(2 p (1 - p)), p = 0.95.
        paso = Fr(1, 1 << ac.BITS_T)
        for nu, exacto_ in ((1, math.tan(0.45 * math.pi)), (2, 0.9 / math.sqrt(2 * 0.95 * 0.05))):
            with self.subTest(nu=nu):
                t = ac.t_cuantil_95(nu)
                self.assertGreaterEqual(float(t), exacto_)
                self.assertLessEqual(t - Fr(exacto_), 3 * paso)


# ---------------------------------------------------------------------------
# Lectura de las tandas (pruebas 9, 10 y 13 a 20 del plan v2, 5.2; enmienda 1; nota 1)
# ---------------------------------------------------------------------------
import contextlib  # noqa: E402
import hashlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import tempfile  # noqa: E402

import estado_tanda_v3 as et  # noqa: E402  (solo en la prueba de integracion, nunca para lo esperado)
import fixtures_analisis_v3 as fx  # noqa: E402


def estado_tanda(t, sha_resultados, bytes_resultados, estado="completa", modo="vigilada"):
    """Estado-tanda v1 armado a mano en la prueba (plan del PR 1b, v2, 2.2), sin estado_tanda_v3 (59.10.4)."""
    return {"esquema": "estado-tanda-v1", "modo": modo, "tanda": t, "estado": estado, "corrida": f"exp-c1-t{t}",
            "escrito_utc": "2026-11-20T23:59:59Z",
            "archivos": {"resultados": {"nombre": "resultados.json", "sha256": sha_resultados,
                                        "bytes": bytes_resultados},
                         "progreso": {"nombre": "progreso.jsonl", "sha256": "1" * 64, "bytes": 0},
                         "consolas": [{"nombre": f"consola-piloto-t{t}.txt", "sha256": "2" * 64, "bytes": 10}]}}


def escribir_bytes(carpeta, nombre, datos):
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "xb") as f:
        f.write(datos)
    return ruta, hashlib.sha256(datos).hexdigest()


class ConSerie(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.n = 0

    def ruta(self, nombre):
        return os.path.join(self.tmp.name, nombre)

    def argv(self, objs, extra=(), conjunto=None, centinelas=None, declaradas=5, orden=None, huellas=None,
             estados=None, estado=None, huellas_estado=None, transformar_estados=None):
        """argv del analisis. Por cada resultados escribe un estado-tanda (completa, vigilada, armado a mano)
        y pasa --estado-tanda. estados: {posicion: estado}; estado(i, obj): cambia el objeto de la posicion i
        en el sitio (devuelve None), o devuelve bytes (se escriben tal cual) u otro valor (se serializa);
        huellas_estado: {posicion: huella pasada}; transformar_estados: lista de (ruta, huella) -> lista."""
        self.n += 1
        escritos = [fx.escribir(self.tmp.name, o, f"r{self.n}-t{i + 1}.json") for i, o in enumerate(objs)]
        if orden is not None:
            escritos = [escritos[i] for i in orden]
        self.reales = list(escritos)
        e_escritos = []
        for i, (ruta, h) in enumerate(escritos):
            obj = estado_tanda(i + 1, h, os.path.getsize(ruta), (estados or {}).get(i, "completa"))
            nuevo = estado(i, obj) if estado is not None else None
            if not isinstance(nuevo, bytes):
                nuevo = json.dumps(obj if nuevo is None else nuevo, ensure_ascii=False, indent=2, sort_keys=True)
                nuevo = nuevo.encode("utf-8")
            datos = nuevo
            e_escritos.append(escribir_bytes(self.tmp.name, f"r{self.n}-estado-tanda-{i + 1}.json", datos))
        if huellas is not None:
            escritos = [(r, huellas.get(i, h)) for i, (r, h) in enumerate(escritos)]
        if huellas_estado is not None:
            e_escritos = [(r, huellas_estado.get(i, h)) for i, (r, h) in enumerate(e_escritos)]
        if transformar_estados is not None:
            e_escritos = transformar_estados(e_escritos)
        self.estados_escritos = e_escritos
        argv = []
        for ruta, h in escritos:
            argv += ["--resultados", ruta, h]
        for ruta, h in e_escritos:
            argv += ["--estado-tanda", ruta, h]
        self.salida = self.ruta(f"salida-{self.n}.json")
        return argv + ["--conjunto", *(conjunto or fx.CONJUNTO), "--centinelas", *(centinelas or fx.CENTINELAS),
                       "--k", "8", "--tandas-declaradas", str(declaradas), "--entrega-sha256", fx.ENTREGA,
                       "--salida", self.salida, *extra]

    def correr(self, objs, extra=(), **kw):
        """(codigo, consola, salida o None)."""
        return self.ejecutar(self.argv(objs, extra, **kw))

    def ejecutar(self, argv):
        """(codigo, consola, salida o None) de ac.main con un argv ya armado (salida en self.salida)."""
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                ac.main(argv)
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        texto = consola.getvalue()
        for m in fx.MARCADORES:
            self.assertNotIn(m, texto)
        salida = None
        if os.path.exists(self.salida):
            with open(self.salida, "rb") as f:
                datos = f.read()
            for m in fx.MARCADORES:
                self.assertNotIn(m, datos.decode("utf-8"))
            self.assertIn(f"sha256={hashlib.sha256(datos).hexdigest()}", texto)
            salida = json.loads(datos.decode("utf-8"))
        return codigo, texto, salida

    def negativa(self, codigo_n, objs, extra=(), **kw):
        codigo, consola, salida = self.correr(objs, extra, **kw)
        self.assertEqual(codigo, 2, consola)
        self.assertIsNone(salida)
        self.assertFalse(os.path.exists(self.salida))
        self.assertIn(f"NEGATIVA {codigo_n}:", consola)
        self.assertTrue(consola.rstrip().endswith(f"analisis exp-c1: NEGATIVA {codigo_n}"), consola)
        return consola


def exacto(x):
    if "exacto" in x:
        return Fr(x["exacto"])
    a, b = x["exacto_hex"].split("/")
    return Fr(int(a, 16), int(b, 16))


class LecturaCompleta(ConSerie):
    def test_serie_d2_se_lee_sin_n2(self):
        # Enmienda 1 (a): C104 en las tandas 2 y 4 y C101 en la 1 y la 5 no son N2.
        codigo, consola, s = self.correr(fx.serie())
        self.assertEqual(codigo, 0, consola)
        self.assertTrue(consola.rstrip().endswith("analisis exp-c1 OK"))
        self.assertEqual((s["tipo"], s["es_lectura"], s["contenido"]), ("lectura", True, "lectura"))
        self.assertEqual([x["centinela"] for x in s["tandas"]["detalle"]], fx.CENTINELAS_D2)
        self.assertEqual([len(x["ids"]) for x in s["tandas"]["detalle"]], [6, 6, 6, 6, 5])
        i = s["insumos"]
        self.assertEqual((i["n"], i["J"], i["suma_x"], i["suma_N"]), (29, 174, 58, 2784))
        self.assertEqual(i["histograma_dc_nulas"], {"-1": 29, "0": 116, "1": 29})
        self.assertEqual(s["f1"]["c_dir"], 2)                            # 30/175 > 1/20 >= 1/175
        self.assertEqual(exacto(s["f1"]["por_c"][0]["riesgo"]), Fr(30, 175))
        lo, hi = ac.clopper_pearson_superior(58, 2784)
        self.assertEqual(exacto(s["f2"]["p_CP"]), hi)
        self.assertEqual(exacto(s["f2"]["p_par"]), Fr(58, 2784))         # todos los p_i iguales: s = 0
        self.assertEqual(exacto(s["f2"]["p_U"]), hi)
        self.assertEqual(s["f2"]["c_mod"], 2)
        self.assertEqual((s["f3"]["c"], s["f3"]["regla"]), (2, "4.2"))
        q_u = max(ac.riesgo(2, hi), Fr(1, 175))
        self.assertEqual(exacto(s["f4"]["q_U"]), q_u)
        n = s["f4"]["con_numericos"]["probadas"]["N"]
        self.assertEqual((n["n_F"], n["S_F"], n["ids_sobre_c"]), (28, 3, ["N101", "N102", "N103"]))
        self.assertEqual(exacto(n["p_F"]), ac.binomial_cola_superior(28, q_u, 3))
        self.assertEqual(exacto(n["p_F_holm"]), exacto(n["p_F"]))         # una familia: Holm sin efecto
        self.assertIn("sin efecto", s["f4"]["con_numericos"]["holm"])
        self.assertEqual(exacto(n["esperados_por_azar"]), 28 * q_u)
        r = s["f4"]["con_numericos"]["descriptivas"]["R"]
        self.assertEqual((r["n_F"], r["S_F"]), (1, 1))                  # R101 descriptiva (9.8)
        self.assertNotIn("p_F", r)
        self.assertEqual(exacto(s["f5"]["p_i"]["N110"]), 1)                # dc <= 0
        self.assertEqual(exacto(s["f5"]["p_i"]["N101"]), max(ac.riesgo(5, hi), Fr(1, 175)))
        self.assertEqual(s["f5"]["bh"]["m"], 29)
        self.assertEqual(exacto(s["f5"]["esperados_por_azar"]), 29 * q_u)
        c3 = s["c3_informativo"]
        self.assertEqual((c3["c"], c3["decide"]), (3, False))
        self.assertEqual(c3["familias"]["probadas"]["N"]["S_F"], 2)
        self.assertEqual(s["redondeo"]["regla"], "B2-P15")
        self.assertTrue(s["atributo_frente_a_prefijo"]["uno_a_uno"])
        self.assertTrue(all(c["estado"] == "cumple" for c in s["centinelas_9_2"]))
        self.assertIn("enmienda 1", s["enmiendas"][0])

    def test_c_igual_1_con_aviso_y_cambio_con_c3(self):
        # Prueba 9 y 2.7: Sumx = 7 (<= 11) y 7 posiciones con dc >= 1 (<= 7): c = 1.
        con_det = set(fx.CONJUNTO[:7])
        cuentas = lambda pid: [(1, 0)] + [(0, 0)] * 5 if pid in con_det else [(0, 0)] * 6  # noqa: E731
        tw = lambda pid: (1, 0) if pid in fx.CONJUNTO[:12] else (0, 0)  # noqa: E731
        codigo, consola, s = self.correr(fx.serie(tw=tw, cuentas=cuentas))
        self.assertEqual(codigo, 0, consola)
        self.assertEqual((s["f1"]["c_dir"], s["f2"]["c_mod"], s["f3"]["c"]), (1, 1, 1))
        self.assertLessEqual(exacto(s["f2"]["p_U"]), Fr(67465, 10 ** 7))
        self.assertTrue(s["avisos"]["c_igual_1"])
        self.assertTrue(s["f4"]["con_numericos"]["probadas"]["N"]["significativa"])
        self.assertFalse(s["c3_informativo"]["familias"]["probadas"]["N"]["significativa"])
        self.assertTrue(s["c3_informativo"]["cambia_conclusion"])
        self.assertEqual(exacto(s["fondo"]["observado"]), Fr(7, 2784))

    def test_respaldo_con_menos_de_10_pares(self):
        conjunto = fx.CONJUNTO[:4]
        objs = fx.serie(conjunto=conjunto, tamanos=(2, 2), centinelas=["C101", "C104"])
        codigo, consola, s = self.correr(objs, conjunto=conjunto, declaradas=2)
        self.assertEqual(codigo, 0, consola)
        self.assertEqual((s["f3"]["c"], s["f3"]["regla"]), (3, "4.4"))
        self.assertIn("4 pares < 10", s["f3"]["motivo"])
        self.assertIn("384 descripciones nulas < 400", s["f3"]["motivo"])


class NovePuntoNueve(ConSerie):
    """Prueba 10 y B2-P2: sin numericos, solo n_F y S_F se recalculan."""

    def test_con_y_sin_numericos(self):
        objs = fx.serie()
        objs[0]["pares"][0]["brazos"]["cue"]["v3"]["plan"]["tipo_token_tw"] = "numero"   # N101, dc 5
        codigo, consola, s = self.correr(objs)
        self.assertEqual(codigo, 0, consola)
        f4 = s["f4"]
        self.assertEqual(f4["pares_numericos"], ["N101"])
        con, sin = f4["con_numericos"]["probadas"]["N"], f4["sin_numericos"]["probadas"]["N"]
        self.assertEqual((con["n_F"], con["S_F"], sin["n_F"], sin["S_F"]), (28, 3, 27, 2))
        q_u = exacto(f4["q_U"])
        self.assertEqual(exacto(sin["p_F"]), ac.binomial_cola_superior(27, q_u, 2))
        self.assertEqual(s["f3"]["c"], 2)
        self.assertEqual(f4["principal"], "con_numericos (9.9)")
        self.assertIsInstance(f4["cambia_conclusion"], bool)


class Negativas(ConSerie):
    """Prueba 13: N0 a N18, cada una con codigo 2, sin salida y sin textos del fixture."""

    def test_n0_json_invalido(self):
        objs = fx.serie()
        ruta, h = self.ruta("roto.json"), hashlib.sha256(b"{no es json").hexdigest()
        with open(ruta, "wb") as f:
            f.write(b"{no es json")
        argv = self.argv(objs)
        argv[1:3] = [ruta, h]
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), self.assertRaises(SystemExit) as e:
            ac.main(argv)
        self.assertEqual(e.exception.code, 2)
        self.assertIn("NEGATIVA N0:", consola.getvalue())

    def test_n1_huella(self):
        self.negativa("N1", fx.serie(), huellas={2: "0" * 64})

    def test_n2_par_del_conjunto_en_dos_tandas(self):
        # Enmienda 1 (b).
        objs = fx.serie()
        objs[1]["pares"].insert(0, fx.copia(objs[0]["pares"][0]))
        consola = self.negativa("N2", objs)
        self.assertIn("N101 del conjunto en la tanda 1 y en la 2", consola)

    def test_n2_par_dos_veces_en_una_tanda(self):
        objs = fx.serie()
        objs[0]["pares"].insert(1, fx.copia(objs[0]["pares"][0]))
        self.negativa("N2", objs)

    def test_n2_mismo_archivo_dos_veces(self):
        # Enmienda 1 (c).
        consola = self.negativa("N2", fx.serie(), orden=[0, 0, 2, 3, 4])
        self.assertIn("el mismo archivo en las tandas 1 y 2", consola)

    def test_n3_par_fuera_del_conjunto(self):
        objs = fx.serie()
        objs[0]["pares"].insert(0, fx.par("N200"))
        self.negativa("N3", objs)
        objs = fx.serie()
        objs[0]["pares"][0]["id"] = "MARCADOR_TOKEN"
        self.negativa("N3", objs)

    def test_n4_centinela_y_roles(self):
        self.negativa("N4", fx.serie(), centinelas=["C101", "C102", "C104", "N101"])
        objs = fx.serie()
        objs[0]["pares"][0]["rol"] = "control_nulo"
        self.negativa("N4", objs)
        objs = fx.serie()
        objs[0]["pares"][-1]["rol"] = "experimental"
        self.negativa("N4", objs)

    def test_n5_k(self):
        for donde in ("raiz", "opciones", "par"):
            with self.subTest(donde=donde):
                objs = fx.serie()
                if donde == "raiz":
                    objs[2]["K"] = 5
                elif donde == "opciones":
                    objs[2]["opciones_v3"]["K"] = 5
                else:
                    objs[2]["pares"][1]["resumen"]["v3"]["K"] = 5
                self.negativa("N5", objs)

    def test_n6_nulas_sin_cuentas(self):
        casos = {
            "n distinto de K": lambda p: p["resumen"]["v3"]["estricto"]["nulas"][0].update(n_cue=7),
            "cuenta no entera": lambda p: p["resumen"]["v3"]["estricto"]["nulas"][1].update(c_neutro=None),
            "sin nulas": lambda p: p["resumen"]["v3"]["estricto"].pop("nulas"),
            "lista vacia": lambda p: p["resumen"]["v3"]["estricto"].update(nulas=[]),
            "tw incompleto": lambda p: p["resumen"]["v3"]["estricto"]["tw"].update(n_neutro=4),
            "sin resumen": lambda p: p.pop("resumen"),
        }
        for nombre, cambio in casos.items():
            with self.subTest(caso=nombre):
                objs = fx.serie()
                cambio(objs[3]["pares"][2])
                self.negativa("N6", objs)

    def test_n7_falla_de_3_6(self):
        objs = fx.serie()
        objs[1]["pares"][0] = fx.par("N107", parada="3.6")
        self.negativa("N7", objs)
        objs = fx.serie()
        objs[1]["validez_v3"]["3_6_cumple"] = False
        self.negativa("N7", objs)

    def test_n8_mas_tandas_que_las_declaradas(self):
        objs = fx.serie()
        self.negativa("N8", objs + [fx.copia(objs[0])])

    def test_n9_conjunto_incompleto(self):
        objs = fx.serie()
        del objs[4]["pares"][0]
        consola = self.negativa("N9", objs)
        self.assertIn("faltan N125", consola)

    def test_n10_dos_centinelas_o_ninguno(self):
        # Enmienda 1 (d).
        objs = fx.serie()
        objs[0]["pares"].append(fx.par("C104", rol="control_nulo"))
        self.negativa("N10", objs)
        objs = fx.serie()
        objs[1]["pares"].pop()
        self.negativa("N10", objs)
        objs = fx.serie()
        objs[0]["pares"].append(fx.copia(objs[0]["pares"][-1]))     # el mismo centinela dos veces
        self.negativa("N10", objs)

    def test_n11_modelo(self):
        casos = {
            "1.5B sin --ensayo": fx.serie(modelo="1.5b"),
        }
        objs = fx.serie()
        objs[2]["health"]["mse_scale"] = 1.0
        casos["un solo campo"] = objs
        objs = fx.serie()
        objs[2]["configuracion_servicio"]["modelo"] = "1.5b"
        casos["configuracion_servicio"] = objs
        objs = fx.serie()
        objs[0]["criterio"]["capa"] = 18
        casos["criterio.capa"] = objs
        objs = fx.serie()
        objs[4]["health"]["source_model"] = "MARCADOR_TOKEN"
        casos["source_model"] = objs
        for nombre, objs in casos.items():
            with self.subTest(caso=nombre):
                self.negativa("N11", objs)

    def test_n12_criterio(self):
        objs = fx.serie()
        objs[1]["criterio_version"] = "v2-2026-10-02"
        self.negativa("N12", objs)

    def test_n13_entrega(self):
        for cambio in (lambda r: r.update(huella_cambiada=True), lambda r: r["fuente"].update(sha256="1" * 64),
                       lambda r: r["fuente"].update(sha256_final="1" * 64), lambda r: r.pop("huella_cambiada")):
            objs = fx.serie()
            cambio(objs[2])
            self.negativa("N13", objs)

    def test_n14_n15_n16(self):
        objs = fx.serie()
        objs[0]["validez_v3"]["llamadas_identicas"] = False
        self.negativa("N14", objs)
        objs = fx.serie()
        objs[3]["validez_v3"]["llamada_extra_8_2"]["estado"] = "falla"
        self.negativa("N15", objs)
        objs = fx.serie()
        objs[3]["validez_v3"]["llamada_extra_8_2"]["estado"] = "no_pedida"
        self.negativa("N15", objs)
        objs = fx.serie()
        objs[4]["opciones_v3"]["decision_m"]["opcion"] = "C"
        self.negativa("N16", objs)
        objs = fx.serie()
        objs[4]["opciones_v3"]["decision_m"] = None
        self.negativa("N16", objs)

    def test_n17_centinela_en_revisar(self):
        objs = fx.serie(centinela_tw={"C101": (6, 0), "C102": (2, 0), "C104": (0, 0)})   # T3, C102 con dc 2
        consola = self.negativa("N17", objs)
        self.assertIn("tanda 3", consola)
        objs = fx.serie(centinela_tw={"C101": (6, 0), "C102": (6, 0), "C104": (3, 0)})   # nulo con dc 3
        self.negativa("N17", objs)
        self.negativa("N17", fx.serie(), ["--acepta-tanda", "6", "bitacora 59.2"])

    def test_n18_m_distinto(self):
        objs = fx.serie()
        objs[1]["opciones_v3"]["decision_m"]["m"] = 0
        self.negativa("N18", objs)


class Ensayo(ConSerie):
    """Prueba 14 (B2-A1)."""

    def test_ensayo_completo_y_corto(self):
        codigo, consola, s = self.correr(fx.serie(modelo="1.5b"), ["--ensayo", "1.5b"])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual((s["tipo"], s["es_lectura"], s["contenido"]), ("ensayo", False, "lectura"))
        self.assertTrue(consola.rstrip().endswith("analisis exp-c1: ENSAYO (no es la lectura)"))
        self.assertIn("f3", s)
        objs = fx.serie(modelo="1.5b")[:2]
        codigo, consola, s = self.correr(objs, ["--ensayo", "1.5b"])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual((s["tipo"], s["es_lectura"], s["contenido"]), ("ensayo", False, "avance_descriptivo"))
        self.assertNotIn("f1", s)

    def test_ensayo_con_un_resultado_del_7b(self):
        objs = fx.serie(modelo="1.5b")
        objs[3] = fx.serie()[3]
        self.negativa("N11", objs, ["--ensayo", "1.5b"])

    def test_sin_ensayo_ningun_1_5b_es_lectura(self):
        self.negativa("N11", fx.serie(modelo="1.5b"))
        codigo, _, _ = self.correr(fx.serie(), ["--ensayo", "7b"])
        self.assertEqual(codigo, 2)                                        # --ensayo solo admite 1.5b


class AceptaTanda(ConSerie):
    """Prueba 15 (B2-P4)."""

    def test_acepta_la_tanda_en_revisar(self):
        objs = fx.serie(centinela_tw={"C101": (6, 0), "C102": (2, 0), "C104": (0, 0)})
        codigo, consola, s = self.correr(objs, ["--acepta-tanda", "3", "bitacora 59.2"])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["aceptaciones"], [{"tanda": 3, "referencia": "bitacora 59.2", "centinela_en_revisar": True}])
        t3 = [c for c in s["centinelas_9_2"] if c["tanda"] == 3][0]
        self.assertEqual((t3["id"], t3["estado"], t3["aceptada"]), ("C102", "revisar", True))

    def test_acepta_una_tanda_que_cumple(self):
        codigo, consola, s = self.correr(fx.serie(), ["--acepta-tanda", "2", "marca de la Parte C"])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["aceptaciones"][0]["centinela_en_revisar"], False)

    def test_referencias_invalidas(self):
        for ref in ("con # almohadilla", "", "   ", "a" * 201, "dos\nlineas", "con\ttabulador"):
            with self.subTest(ref=ref):
                codigo, _, s = self.correr(fx.serie(), ["--acepta-tanda", "3", ref])
                self.assertEqual(codigo, 2)
                self.assertIsNone(s)
        for extra in (["--acepta-tanda", "0", "x"], ["--acepta-tanda", "x", "y"],
                      ["--acepta-tanda", "2", "a", "--acepta-tanda", "2", "b"]):
            with self.subTest(extra=extra):
                self.assertEqual(self.correr(fx.serie(), extra)[0], 2)
        self.assertEqual(self.correr(fx.serie(), ["--acepta-tanda", "3", "a" * 200])[0], 0)


class Avance(ConSerie):
    """Prueba 16 (B0-5) y nota 1 de la aprobacion (N18 tambien en el avance)."""

    def test_dos_de_cinco_tandas(self):
        objs = fx.serie(centinela_tw={"C101": (6, 0), "C102": (6, 0), "C104": (5, 0)})[:2]   # T2 en revisar
        codigo, consola, s = self.correr(objs)
        self.assertEqual(codigo, 0, consola)
        self.assertEqual((s["tipo"], s["es_lectura"]), ("avance_descriptivo", False))
        self.assertTrue(consola.rstrip().endswith(
            "analisis exp-c1: AVANCE DESCRIPTIVO (2 de 5 tandas; no es la lectura)"))
        for clave in ("f1", "f2", "f3", "f4", "f5", "c3_informativo", "insumos"):
            self.assertNotIn(clave, s)
        self.assertNotIn("p_F", json.dumps(s))
        a = s["avance"]
        self.assertEqual((a["n_pares"], a["n_sobre_c3"], a["ids_sobre_c3"]), (12, 2, ["N101", "N102"]))
        self.assertEqual([c["estado"] for c in s["centinelas_9_2"]], ["cumple", "revisar"])   # N17 no aplica

    def test_n18_tambien_en_el_avance(self):
        objs = fx.serie()[:2]
        objs[1]["opciones_v3"]["decision_m"]["m"] = 3
        self.negativa("N18", objs)

    def test_negativas_que_si_aplican_en_el_avance(self):
        objs = fx.serie()[:2]
        objs[1]["validez_v3"]["llamada_extra_8_2"]["estado"] = "falla"
        self.negativa("N15", objs)
        objs = fx.serie()[:2]
        objs[0]["pares"].pop()
        self.negativa("N10", objs)


class CentinelasFuera(ConSerie):
    """Prueba 17: los centinelas no entran a F1 a F5; R101 si entra a J (B0-3)."""

    def lectura(self, objs):
        codigo, consola, s = self.correr(objs)
        self.assertEqual(codigo, 0, consola)
        return {c: s[c] for c in ("insumos", "f1", "f2", "f3", "f4", "f5")}

    def test_mover_y_cambiar_centinelas(self):
        base = self.lectura(fx.serie())
        movidos = self.lectura(fx.serie(centinelas=["C102", "C104", "C101", "C104", "C102"]))
        self.assertEqual(base, movidos)
        cargados = fx.serie()
        for r in cargados:
            r["pares"][-1]["resumen"]["v3"]["estricto"]["nulas"] = fx.nulas([(8, 0)] * 6)
        self.assertEqual(base, self.lectura(cargados))
        self.assertIn("R101", [p["id"] for p in base["insumos"]["pares"]])
        self.assertEqual(base["insumos"]["J"], 174)


class NulasNoPalabra(ConSerie):
    """Prueba 18 (B2-P13)."""

    def test_linea_base_en_un_signo_cuenta(self):
        objs = fx.serie()
        nulas = objs[0]["pares"][0]["resumen"]["v3"]["estricto"]["nulas"]
        nulas[0]["tipo_token"] = "signo"
        codigo, consola, s = self.correr(objs)
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["insumos"]["J"], 174)
        self.assertEqual(s["insumos"]["suma_x"], 58)
        self.assertEqual(s["insumos"]["nulas_no_palabra"], {"total": 1, "por_clase": {"nula_lb": 1, "nula_g3": 0,
                                                                                      "nula_extra": 0}})
        self.assertEqual(s["avisos"]["nulas_no_palabra"], 1)


class Fondo(ConSerie):
    """Prueba 19: fondo observado junto al registrado (56.6), siempre; c_igual_1 solo con c = 1."""

    def test_fondo_y_aviso(self):
        codigo, consola, s = self.correr(fx.serie())
        self.assertEqual(codigo, 0, consola)
        f = s["fondo"]
        self.assertEqual(exacto(f["observado"]), Fr(58, 2784))
        self.assertEqual(exacto(f["registrado"]), Fr(22, 480))
        self.assertIn("56.6", f["fuente_registrado"])
        self.assertEqual(exacto(f["cociente_observado_registrado"]), Fr(58, 2784) / Fr(22, 480))
        self.assertEqual(f["por_distancia"]["cercana"]["con_deteccion"], 29)      # lb en cercana
        self.assertEqual(f["por_distancia"]["lejana"]["con_deteccion"], 29)       # g3 en lejana
        self.assertFalse(s["avisos"]["c_igual_1"])


class Salida(ConSerie):
    """Prueba 20 y formato de las fracciones."""

    def test_salida_existente(self):
        objs = fx.serie()
        argv = self.argv(objs)
        with open(self.salida, "wb") as f:
            f.write(b"previo")
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), self.assertRaises(SystemExit) as e:
            ac.main(argv)
        self.assertEqual(e.exception.code, 2)
        with open(self.salida, "rb") as f:
            self.assertEqual(f.read(), b"previo")

    def test_fraccion_grande_en_hexadecimal(self):
        grande = Fr(1, 3 ** 3000)
        x = ac.fraccion_json(grande)
        self.assertIn("exacto_hex", x)
        self.assertEqual(Fr(int(x["exacto_hex"].split("/")[0], 16), int(x["exacto_hex"].split("/")[1], 16)), grande)
        self.assertEqual(ac.fraccion_json(Fr(1, 3)), {"decimal": "0.333333", "exacto": "1/3"})


def quitar(d, clave):
    del d[clave]


def en_posicion(i_objetivo, cambio):
    """estado(i, obj) para ConSerie.argv: aplica cambio(obj) solo en la posicion i_objetivo."""
    return lambda i, o: cambio(o) if i == i_objetivo else None


# Claves de primer nivel de la salida en 391ddc0 (antes del PR 1b), leidas del codigo de entonces.
CLAVES_COMUNES_HOY = {"formato", "nombre", "tipo", "es_lectura", "contenido", "criterio", "enmiendas", "K", "modelo",
                      "entrega_sha256", "conjunto", "centinelas", "tandas", "aceptaciones", "centinelas_9_2",
                      "redondeo", "atributo_frente_a_prefijo"}
CLAVES_LECTURA_HOY = CLAVES_COMUNES_HOY | {"insumos", "f1", "f2", "f3", "f4", "f5", "c3_informativo", "fondo", "avisos"}
CLAVES_AVANCE_HOY = CLAVES_COMUNES_HOY | {"avance"}
ENMIENDA_PR1B = ("PR 1b (15 nov): la nota N3 del plan v2 lee un estado-tanda por tanda (estado-tanda-v1) en lugar de "
                 "estado-cadena.txt; negativas N19 a N24 en lectura, avance y ensayo")
REF = "bitacora 59.2"


class EstadoTanda(ConSerie):
    """Plan del PR 1b, v2, 5.2: A1 a A12 (N19 a N24 y combinaciones). A12, ningun marcador en la consola
    ni en la salida, lo comprueba ConSerie.ejecutar en cada caso."""

    def esperado(self, t, estado="completa", modo="vigilada", motivos=(), aceptada=False):
        ruta, h = self.estados_escritos[t - 1]
        return {"tanda": t, "archivo": os.path.basename(ruta), "sha256": h, "modo": modo, "estado": estado,
                "corrida": f"exp-c1-t{t}", "motivos": list(motivos), "requiere_aceptacion": bool(motivos),
                "aceptada": aceptada}

    def test_a1_n19_falta_sobra_o_repetido(self):
        def de_mas(lista):
            extra = estado_tanda(6, "3" * 64, 1)
            return lista + [escribir_bytes(self.tmp.name, f"r{self.n}-extra.json", json.dumps(extra).encode("utf-8"))]

        def misma_huella(lista):
            with open(lista[0][0], "rb") as f:
                copia = escribir_bytes(self.tmp.name, f"r{self.n}-copia.json", f.read())
            return [lista[0], copia] + lista[2:]

        casos = {"uno_de_menos": lambda lista: lista[:-1], "uno_de_mas": de_mas,
                 "mismo_archivo": lambda lista: [lista[0], lista[0]] + lista[2:], "misma_huella": misma_huella}
        for caso, transformar in casos.items():
            with self.subTest(caso=caso):
                consola = self.negativa("N19", fx.serie(), transformar_estados=transformar)
                if caso.startswith("mismo") or caso.startswith("misma"):
                    self.assertIn("de estado-tanda en las tandas 1 y 2", consola)
        codigo, _, s = self.correr(fx.serie(), transformar_estados=lambda lista: [])     # sin ninguno: argparse
        self.assertEqual(codigo, 2)
        self.assertIsNone(s)

    def test_a2_n20_huella_o_inexistente(self):
        consola = self.negativa("N20", fx.serie(), huellas_estado={2: "0" * 64})
        self.assertIn("tanda 3", consola)
        self.negativa("N20", fx.serie(), transformar_estados=lambda lista: lista[:2] + [
            (self.ruta("no-existe.json"), lista[2][1])] + lista[3:])
        codigo, consola, s = self.correr(fx.serie(), huellas_estado={0: "A" * 64})     # formato: argparse
        self.assertEqual(codigo, 2)
        self.assertIsNone(s)
        self.assertNotIn("NEGATIVA", consola)

    def test_a3_n21_esquema_no_exacto(self):
        casos = {
            "json_invalido": lambda o: b"{no es json",
            "no_utf8": lambda o: b'\xff\xfe{"tanda": 3}',
            "raiz_lista": lambda o: [o],
            "clave_de_mas": lambda o: o.update(extra=1),
            "modificado_utc_de_mas": lambda o: o.update(modificado_utc="2026-11-20T23:59:59Z"),
            "falta_clave_arriba": lambda o: quitar(o, "corrida"),
            "falta_clave_en_resultados": lambda o: quitar(o["archivos"]["resultados"], "bytes"),
            "clave_de_mas_en_archivos": lambda o: o["archivos"].update(medicion={}),
            "tanda_booleana": lambda o: o.update(tanda=True),
            "esquema_v2": lambda o: o.update(esquema="estado-tanda-v2"),
            "estado_desconocido": lambda o: o.update(estado="otro"),
            "vigilada_con_sin_vigilancia": lambda o: o.update(estado="sin_vigilancia"),
            "consolas_vacia": lambda o: o["archivos"].update(consolas=[]),
            "sha256_en_mayusculas": lambda o: o["archivos"]["progreso"].update(sha256="A" * 64),
            "consola_llamada_progreso": lambda o: o["archivos"]["consolas"][0].update(nombre="progreso.jsonl"),
            "consola_repetida": lambda o: o["archivos"]["consolas"].append(dict(o["archivos"]["consolas"][0])),
            "bytes_booleano": lambda o: o["archivos"]["resultados"].update(bytes=True),
        }
        for caso, cambio in casos.items():
            with self.subTest(caso=caso):
                consola = self.negativa("N21", fx.serie(), estado=en_posicion(2, cambio))
                self.assertIn("tanda 3", consola)

    def test_a3_n21_clave_repetida(self):
        """PARADA C del PR 1b, punto 1: una clave repetida (con el mismo valor, que el esquema aceptaria si
        json.loads se quedara con la ultima) arriba y dentro de archivos es N21. El JSON se arma a mano."""
        def arriba(o):
            texto = json.dumps(o, ensure_ascii=False, sort_keys=True)
            return (texto[:-1] + ', "estado": ' + json.dumps(o["estado"]) + "}").encode("utf-8")

        def en_archivos(o):
            texto = json.dumps(o, ensure_ascii=False, sort_keys=True)
            repetida = '"archivos": {"progreso": ' + json.dumps(o["archivos"]["progreso"], sort_keys=True) + ", "
            self.assertEqual(texto.count('"archivos": {'), 1)
            return texto.replace('"archivos": {', repetida, 1).encode("utf-8")

        for caso, cambio in (("arriba", arriba), ("dentro_de_archivos", en_archivos)):
            with self.subTest(caso=caso):
                consola = self.negativa("N21", fx.serie(), estado=en_posicion(2, cambio))
                self.assertIn("tanda 3", consola)
                self.assertIn("clave repetida", consola)

    def test_a4_n22_tandas_intercambiadas(self):
        consola = self.negativa("N22", fx.serie(), transformar_estados=lambda lista: [lista[0], lista[2], lista[1]]
                                + lista[3:])
        self.assertIn("tanda 2: ", consola)
        self.assertIn("es de la tanda 3", consola)

    def test_a5_n23_resultados_de_otra_tanda(self):
        consola = self.negativa("N23", fx.serie(), estado=en_posicion(
            2, lambda o: o["archivos"]["resultados"].update(sha256=self.reales[1][1])))
        self.assertIn("tanda 3", consola)
        self.assertIn(self.reales[2][1], consola)

    def test_a6_n24_sin_aceptar_en_lectura_avance_y_ensayo(self):
        estados = (("vigilada", "revisar_servicio"), ("vigilada", "colgada"), ("cadena", "sin_vigilancia"))
        contextos = {"lectura": (fx.serie, 2, ()), "avance": (lambda: fx.serie()[:2], 1, ()),
                     "ensayo": (lambda: fx.serie(modelo="1.5b"), 2, ("--ensayo", "1.5b"))}
        for nombre, (objs, i, extra) in contextos.items():
            for modo, estado in estados:
                with self.subTest(contexto=nombre, estado=estado):
                    consola = self.negativa("N24", objs(), list(extra),
                                            estado=en_posicion(i, lambda o: o.update(modo=modo, estado=estado)))
                    self.assertIn(f"tanda {i + 1} ({estado}, ", consola)
        self.negativa("N24", fx.serie(), ["--acepta-tanda", "2", REF], estados={2: "colgada"})   # otra tanda

    def test_a7_revisar_servicio_aceptada(self):
        codigo, consola, s = self.correr(fx.serie(), ["--acepta-tanda", "3", REF], estados={2: "revisar_servicio"})
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["tipo"], "lectura")
        self.assertTrue(consola.rstrip().endswith("analisis exp-c1 OK"))
        self.assertEqual(s["estados_tanda"], [self.esperado(1), self.esperado(2),
                                              self.esperado(3, "revisar_servicio", motivos=["estado_no_completa"],
                                                            aceptada=True),
                                              self.esperado(4), self.esperado(5)])
        self.assertEqual(s["aceptaciones"], [{"tanda": 3, "referencia": REF, "centinela_en_revisar": False}])

    def test_a7_aceptada_sin_motivo_queda_registrada(self):
        codigo, consola, s = self.correr(fx.serie(), ["--acepta-tanda", "2", REF])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["estados_tanda"][1], self.esperado(2, aceptada=True))

    def test_a8_centinela_y_estado_con_un_solo_acepta(self):
        cent = {"C101": (6, 0), "C102": (2, 0), "C104": (0, 0)}                  # T3: C102 en revisar
        codigo, consola, s = self.correr(fx.serie(centinela_tw=cent), ["--acepta-tanda", "3", REF],
                                         estados={2: "revisar_servicio"})
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["tipo"], "lectura")
        self.assertEqual(s["estados_tanda"][2], self.esperado(3, "revisar_servicio", aceptada=True,
                                                              motivos=["centinela_en_revisar", "estado_no_completa"]))
        self.assertEqual(s["aceptaciones"], [{"tanda": 3, "referencia": REF, "centinela_en_revisar": True}])
        codigo, consola, s = self.correr(fx.serie(centinela_tw=cent), ["--acepta-tanda", "3", REF])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["estados_tanda"][2], self.esperado(3, aceptada=True, motivos=["centinela_en_revisar"]))
        self.negativa("N17", fx.serie(centinela_tw=cent), estados={2: "revisar_servicio"})   # N17 va antes

    def test_a9_avance_con_revisar_servicio_aceptada(self):
        objs = fx.serie(centinela_tw={"C101": (6, 0), "C102": (6, 0), "C104": (5, 0)})[:2]   # T2 en revisar
        codigo, consola, s = self.correr(objs, ["--acepta-tanda", "2", REF], estados={1: "revisar_servicio"})
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["tipo"], "avance_descriptivo")
        self.assertEqual(s["estados_tanda"], [self.esperado(1), self.esperado(
            2, "revisar_servicio", motivos=["estado_no_completa"], aceptada=True)])      # sin centinela: N17 no

    def test_a10_ensayo_con_colgada_aceptada(self):
        codigo, consola, s = self.correr(fx.serie(modelo="1.5b"), ["--ensayo", "1.5b", "--acepta-tanda", "4", REF],
                                         estados={3: "colgada"})
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["tipo"], "ensayo")
        self.assertTrue(consola.rstrip().endswith("analisis exp-c1: ENSAYO (no es la lectura)"))
        self.assertEqual(s["estados_tanda"][3], self.esperado(4, "colgada", motivos=["estado_no_completa"],
                                                              aceptada=True))

    def test_a11_todas_completa(self):
        codigo, consola, s = self.correr(fx.serie())
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(set(s), CLAVES_LECTURA_HOY | {"estados_tanda"})
        self.assertEqual(s["estados_tanda"], [self.esperado(t) for t in range(1, 6)])
        self.assertEqual(len(s["enmiendas"]), 2)
        self.assertIn("enmienda 1", s["enmiendas"][0])
        self.assertEqual(s["enmiendas"][1], ENMIENDA_PR1B)
        codigo, consola, s = self.correr(fx.serie()[:2])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(set(s), CLAVES_AVANCE_HOY | {"estados_tanda"})


class IntegracionEstadoTanda(ConSerie):
    """Plan del PR 1b, 5.2, integracion (declarada): estados-tanda escritos por la CLI de estado_tanda_v3
    (vigilada) sobre los fixtures son aceptados por el analisis. Ningun script calcula lo esperado: las
    huellas salen de hashlib sobre los archivos."""

    def preparar(self, estados):
        registros = self.ruta("sesion-1")
        os.mkdir(registros)
        argv, esperados = [], []
        for t, obj in enumerate(fx.serie(), start=1):
            corrida = self.ruta(f"exp-c1-t{t}")
            os.mkdir(corrida)
            ruta_r, h_r = fx.escribir(corrida, obj, "resultados.json")
            escribir_bytes(corrida, "progreso.jsonl", b'{"evento": "fin", "texto": "MARCADOR_DESCRIPCION"}\n')
            consola_t, _ = escribir_bytes(registros, f"consola-piloto-t{t}.txt", b"MARCADOR_PROMPT_CUE\nsalida=0\n")
            salida_e = os.path.join(registros, f"estado-tanda-{t}.json")
            consola = io.StringIO()
            with contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
                et.main(["--modo", "vigilada", "--tanda", str(t), "--estado", estados.get(t, "completa"),
                         "--corrida", corrida, "--consola", consola_t, "--salida", salida_e])
            for m in fx.MARCADORES:
                self.assertNotIn(m, consola.getvalue())
            with open(salida_e, "rb") as f:
                h_e = hashlib.sha256(f.read()).hexdigest()
            argv += ["--resultados", ruta_r, h_r, "--estado-tanda", salida_e, h_e]
            esperados.append((t, f"estado-tanda-{t}.json", h_e))
        self.salida = self.ruta("analisis.json")
        argv += ["--conjunto", *fx.CONJUNTO, "--centinelas", *fx.CENTINELAS, "--k", "8", "--tandas-declaradas", "5",
                 "--entrega-sha256", fx.ENTREGA, "--salida", self.salida]
        return argv, esperados

    def test_cli_vigilada_aceptada_por_el_analisis(self):
        argv, esperados = self.preparar({3: "revisar_servicio"})
        codigo, consola, s = self.ejecutar(argv)
        self.assertEqual(codigo, 2)
        self.assertIn("NEGATIVA N24:", consola)
        codigo, consola, s = self.ejecutar(argv + ["--acepta-tanda", "3", REF])
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(s["tipo"], "lectura")
        self.assertEqual(s["estados_tanda"], [
            {"tanda": t, "archivo": archivo, "sha256": h, "modo": "vigilada",
             "estado": "revisar_servicio" if t == 3 else "completa", "corrida": f"exp-c1-t{t}",
             "motivos": ["estado_no_completa"] if t == 3 else [], "requiere_aceptacion": t == 3, "aceptada": t == 3}
            for t, archivo, h in esperados])


if __name__ == "__main__":
    unittest.main()
