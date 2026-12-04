"""
Tests de scripts/anclaje_v3.py (anclaje previo del criterio v3, plan 0.0.17, 2.2 y bloque A) con
el servicio falso de fixtures_v3 (sin red) y una DB sintetica en carpeta temporal, verificada
con P27 contra un HUELLAS.sha256 propio. Ningun test lee data/.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import anclaje_v3 as an  # noqa: E402
import piloto_m1_v3 as v3  # noqa: E402
from db_verificada import sha256_archivo  # noqa: E402
from fixtures_db import escribir_tmp  # noqa: E402
from fixtures_v2 import PLANTILLA, control_v2, db_v2  # noqa: E402
from fixtures_v3 import ServicioV3  # noqa: E402
from test_piloto_m1_v3_posiciones_v3 import preparar  # noqa: E402
from test_piloto_m1_v3_progreso import HEALTH  # noqa: E402

CONTROLES = [control_v2(101), control_v2(102), control_v2(103, "control_nulo"), control_v2(104, "control_nulo")]
IDS = ["C101", "C102", "C103", "C104"]
RESPUESTA_TOKENIZADOR = {"prompt_length": 3, "sampling": None, "text": "abc",
                         "tokens": [{"position": i, "token_id": 7 + i} for i in range(3)]}
# Palabras de los textos de los fixtures (cue, neutro y plantilla): ninguna puede salir.
PALABRAS_FIXTURE = sorted({w for c in CONTROLES for campo in ("palabra", "neutro", "prompt_cue", "prompt_neutro")
                           for w in re.findall(r"\w{5,}", c[campo])} | set(re.findall(r"\w{5,}", PLANTILLA)))


class ServicioAnclaje(ServicioV3):
    """/tokenize en formato text (la huella del tokenizador) con una respuesta fija."""

    def post(self, base_url, path, payload, timeout):
        if path == "/tokenize" and "text" in payload:
            self.llamadas[path] += 1
            self.frase_tokenizador = payload["text"]
            return json.loads(json.dumps(RESPUESTA_TOKENIZADOR))
        return super().post(base_url, path, payload, timeout)


class ConAnclaje(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = escribir_tmp(self.tmp.name, db_v2(controles=CONTROLES))
        self.huellas = self.escribir_huellas(sha256_archivo(self.db))
        self.enterContext(mock.patch.object(an, "HUELLA_TOKENIZADOR_S2",
                                            an.huella_tokenizador(RESPUESTA_TOKENIZADOR)[:16]))

    def escribir_huellas(self, huella, nombre="HUELLAS.sha256"):
        ruta = os.path.join(self.tmp.name, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(f"{huella}  {self.db}\n")
        return ruta

    def ruta(self, nombre):
        return os.path.join(self.tmp.name, nombre)

    def correr(self, salida, *extra, only=IDS, m="4", huellas=None, servicio=None):
        """(codigo, consola). El codigo es 0 si main termina sin SystemExit."""
        self.servicio = servicio or ServicioAnclaje()
        self.get = mock.Mock(return_value=HEALTH)
        argv = ["--entrada", self.db, "--huellas", huellas or self.huellas, "--only", *only, "--m", m,
                "--salida", salida, *extra]
        consola = io.StringIO()
        with mock.patch.object(v3, "_get", self.get), \
                mock.patch.object(v3, "_post", side_effect=self.servicio.post), \
                mock.patch("urllib.request.urlopen", side_effect=self.servicio.urlopen), \
                contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                an.main(argv)
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        return codigo, consola.getvalue()

    def tabla(self, ruta):
        with open(ruta, "rb") as f:
            datos = f.read()
        return json.loads(datos.decode("utf-8")), hashlib.sha256(datos).hexdigest()


class Tabla(ConAnclaje):
    def test_tabla_por_par_y_brazo(self):
        codigo, consola = self.correr(self.ruta("t.json"))
        self.assertEqual(codigo, 0, consola)
        t, h = self.tabla(self.ruta("t.json"))
        self.assertIn(f"sha256={h}", consola)
        self.assertTrue(consola.rstrip().endswith("anclaje v3 OK"))
        self.assertEqual(t["pares_orden"], IDS)
        self.assertEqual((t["m"], t["criterio"], t["db_sha256"], t["db_sha256_final"]),
                         (4, v3.CRITERIO_V3, sha256_archivo(self.db), sha256_archivo(self.db)))
        # PLANTILLA en tokenizar_v3: contenido en 3..20 y el termino en 14.
        p = t["pares"]["C101"]
        self.assertEqual((p["primer_token_distinto"], p["limite_candidatas"]["limite"],
                          p["limite_candidatas"]["motivo"]), (14, 14, "t_start"))
        self.assertEqual(p["candidatas"], list(range(4, 13)))         # sin 3 (G3) ni 13 (linea base)
        self.assertEqual((p["nulas_extra"], p["m_efectivo"], p["m_declarado_menor"]), ([5, 7, 9, 11], 4, False))
        # El marcador del fixture lleva digitos: tw es 'otro' en los dos brazos (3.1b).
        self.assertEqual(p["advertencia_3_1b"], ["cue", "neutro"])
        for b in v3.BRAZOS:
            x = p["brazos"][b]
            self.assertEqual((x["t_start"], x["tw"], x["tokens_keyword"], x["linea_base"], x["g3"], x["g1"]),
                             (14, 14, 1, 13, 3, 20))
            self.assertEqual(x["ventana"], list(range(14, 20)))
            self.assertEqual(x["nueve"], [3, 13, 14, 15, 16, 17, 18, 19, 20])
            self.assertEqual(x["tramo_usuario"], {"inicio": 3, "fin": 20, "n": 18})
            self.assertEqual(x["perfil"], {"inicio": 14, "fin": 20, "n": 7, "posiciones": list(range(14, 21))})
            self.assertEqual([(n["clase"], n["posicion"], n["distancia"], n["tipo_token"]) for n in x["nulas"]],
                             [("nula_lb", 13, "C", "P"), ("nula_g3", 3, "L", "P"), ("nula_extra", 5, "L", "P"),
                              ("nula_extra", 7, "L", "P"), ("nula_extra", 9, "C", "P"), ("nula_extra", 11, "C", "P")])
            self.assertEqual((len(x["tipos_token"]), x["n_tokens"]), (26, 26))
            # Cabecera O P O; contenido 3..13 palabras, 14 el marcador (otro), 15..19 palabras,
            # 20 'cierre?' (otro); pie O O O P O.
            self.assertEqual(x["tipos_token"], "OPO" + "P" * 11 + "O" + "P" * 5 + "O" + "OOOPO")
            self.assertEqual(x["tipo_token_tw"], "O")
            self.assertRegex(x["token_ids_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(p["brazos"]["cue"]["token_ids_sha256"], p["brazos"]["neutro"]["token_ids_sha256"])
        self.assertEqual([t["pares"][i]["control_positivo"] for i in IDS], [True, True, False, False])
        self.assertEqual(t["token_ids_sha256"]["brazos"], 8)

    def test_reusa_preparar_par_v3_y_plan_par_del_piloto(self):
        with mock.patch.object(v3, "preparar_par_v3", wraps=v3.preparar_par_v3) as prep, \
                mock.patch.object(v3, "plan_par", wraps=v3.plan_par) as plan:
            codigo, consola = self.correr(self.ruta("t.json"))
        self.assertEqual(codigo, 0, consola)
        self.assertEqual([c.args[1].id for c in prep.call_args_list], IDS)
        self.assertEqual(plan.call_count, 4)
        self.assertTrue(all(c.args[1:] == (4, True, 36) for c in plan.call_args_list))
        # La tabla es la de plan_par: con la misma tokenizacion (sin servicio), mismas posiciones.
        t, _ = self.tabla(self.ruta("t.json"))
        c = CONTROLES[0]
        directo = v3.plan_par({"cue": preparar(c["prompt_cue"], c["palabra"]),
                               "neutro": preparar(c["prompt_neutro"], c["neutro"])}, 4, True, 36)
        self.assertEqual(t["pares"]["C101"]["candidatas"], directo["candidatas"])
        self.assertEqual(t["pares"]["C101"]["brazos"]["neutro"]["perfil"]["posiciones"],
                         directo["brazos"]["neutro"]["perfil"])

    def test_solo_health_y_tokenize(self):
        codigo, consola = self.correr(self.ruta("t.json"))
        self.assertEqual(codigo, 0, consola)
        self.assertEqual(self.servicio.llamadas, {"/tokenize": 9, "/extract": 0, "/explain": 0, "/score": 0})
        self.get.assert_called_once()
        self.assertEqual(self.servicio.frase_tokenizador, an.FRASE_TOKENIZADOR)

    def test_salida_sin_textos_de_los_fixtures(self):
        codigo, consola = self.correr(self.ruta("t.json"))
        self.assertEqual(codigo, 0, consola)
        with open(self.ruta("t.json"), encoding="utf-8") as f:
            archivo = f.read()
        self.assertGreater(len(PALABRAS_FIXTURE), 8)
        for palabra in PALABRAS_FIXTURE:
            with self.subTest(palabra=palabra):
                self.assertNotIn(palabra.lower(), consola.lower())
                self.assertNotIn(palabra.lower(), archivo.lower())

    def test_m_menor_y_m_0(self):
        codigo, _ = self.correr(self.ruta("t0.json"), m="0")
        self.assertEqual(codigo, 0)
        t, _ = self.tabla(self.ruta("t0.json"))
        self.assertEqual([n["clase"] for n in t["pares"]["C102"]["brazos"]["cue"]["nulas"]], ["nula_lb", "nula_g3"])
        codigo, _ = self.correr(self.ruta("t20.json"), m="20")
        t, _ = self.tabla(self.ruta("t20.json"))
        self.assertEqual((t["pares"]["C102"]["m_efectivo"], t["pares"]["C102"]["m_declarado_menor"]), (9, True))


class Rechazos(ConAnclaje):
    def sin_servicio(self):
        self.get.assert_not_called()
        self.assertEqual(sum(self.servicio.llamadas.values()), 0)

    def test_no_sobrescribe(self):
        with open(self.ruta("t.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        codigo, _ = self.correr(self.ruta("t.json"))
        self.assertEqual(codigo, 2)
        self.sin_servicio()
        with open(self.ruta("t.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "{}")

    def test_p27_huella_distinta(self):
        codigo, consola = self.correr(self.ruta("t.json"), huellas=self.escribir_huellas("0" * 64, "H2.sha256"))
        self.assertEqual(codigo, 2)
        self.assertIn("P27", consola)
        self.sin_servicio()
        self.assertFalse(os.path.exists(self.ruta("t.json")))

    def test_huella_final_de_la_db(self):
        with mock.patch.object(v3, "sha256_final", return_value=("f" * 64, True)):
            codigo, consola = self.correr(self.ruta("t.json"))
        self.assertIn("huella de la DB cambio", str(codigo))
        self.assertIn("cambiada=True", consola)
        self.assertNotIn("anclaje v3 OK", consola)
        t, _ = self.tabla(self.ruta("t.json"))
        self.assertEqual(t["db_sha256_final"], "f" * 64)

    def test_tokenizador_distinto_es_parada(self):
        with mock.patch.object(an, "HUELLA_TOKENIZADOR_S2", "35e8ec2187c8cdc7"):
            codigo, consola = self.correr(self.ruta("t.json"))
        self.assertIn("PARADA", str(codigo))
        self.assertNotIn("anclaje v3 OK", consola)
        t, _ = self.tabla(self.ruta("t.json"))
        self.assertFalse(t["tokenizador"]["coincide_s2"])

    def test_m_invalido_y_only_obligatorio(self):
        for m in ("-1", "1.5", "cuatro", ""):
            with self.subTest(m=m):
                self.assertEqual(self.correr(self.ruta("t.json"), m=m)[0], 2)
        self.assertEqual(self.correr(self.ruta("t.json"), only=())[0], 2)
        self.sin_servicio()


class Comparar(ConAnclaje):
    def referencia(self, **cambios):
        codigo, consola = self.correr(self.ruta("ref.json"))
        self.assertEqual(codigo, 0, consola)
        t, h = self.tabla(self.ruta("ref.json"))
        if not cambios:
            return self.ruta("ref.json"), h
        for ruta, valor in cambios.items():
            obj = t
            *camino, ultima = ruta.split(".")
            for c in camino:
                obj = obj[c]
            obj[ultima] = valor
        datos = json.dumps(t).encode("utf-8")
        with open(self.ruta("ref2.json"), "wb") as f:
            f.write(datos)
        return self.ruta("ref2.json"), hashlib.sha256(datos).hexdigest()

    def test_ok(self):
        ref, h = self.referencia()
        codigo, consola = self.correr(self.ruta("act.json"), "--comparar", ref, "--comparar-sha256", h,
                                      servicio=ServicioAnclaje())
        self.assertEqual(codigo, 0, consola)
        self.assertIn("OK, sin diferencias", consola)
        self.assertTrue(consola.rstrip().endswith("anclaje v3 OK"))

    def test_ok_aunque_cambie_el_servicio(self):
        ref, h = self.referencia(**{"servicio.modelo": "7b", "servicio.d_model": 3584})
        codigo, consola = self.correr(self.ruta("act.json"), "--comparar", ref, "--comparar-sha256", h)
        self.assertEqual(codigo, 0, consola)

    def test_falla_y_lista_en_numeros(self):
        ref, h = self.referencia(**{"pares.C103.brazos.cue.tw": 15, "pares.C101.nulas_extra": [5, 7, 9, 12],
                                    "pares.C104.brazos.neutro.tipos_token": "O" * 26})
        codigo, consola = self.correr(self.ruta("act.json"), "--comparar", ref, "--comparar-sha256", h)
        self.assertIn("PARADA", str(codigo))
        self.assertIn("3 diferencias", consola)
        self.assertIn("pares.C103.brazos.cue.tw: referencia=15 actual=14", consola)
        self.assertIn("pares.C101.nulas_extra[3]: referencia=12 actual=11", consola)
        self.assertIn("pares.C104.brazos.neutro.tipos_token:", consola)
        self.assertNotIn("anclaje v3 OK", consola)

    def test_falla_con_otro_m(self):
        ref, h = self.referencia()
        codigo, consola = self.correr(self.ruta("act.json"), "--comparar", ref, "--comparar-sha256", h, m="3")
        self.assertIn("PARADA", str(codigo))
        self.assertIn("m: referencia=4 actual=3", consola)

    def test_huella_de_la_referencia(self):
        ref, h = self.referencia()
        for extra in (("--comparar", ref, "--comparar-sha256", "0" * 64), ("--comparar", ref),
                      ("--comparar-sha256", h), ("--comparar", ref + ".no", "--comparar-sha256", h)):
            with self.subTest(extra=extra):
                codigo, _ = self.correr(self.ruta("act.json"), *extra)
                self.assertEqual(codigo, 2)
                self.get.assert_not_called()
                self.assertFalse(os.path.exists(self.ruta("act.json")))


class Receta(unittest.TestCase):
    def test_canonico_de_la_sesion_2(self):
        obj = {"b": [1, 2], "a": {"ñ": "portón"}, "c": None}
        esperado = hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                             ensure_ascii=False).encode("utf-8")).hexdigest()
        self.assertEqual(an.huella_tokenizador(obj), esperado)
        self.assertEqual(an.canonico(obj), b'{"a":{"\xc3\xb1":"port\xc3\xb3n"},"b":[1,2],"c":null}')

    def test_constantes_de_la_receta(self):
        self.assertEqual(an.HUELLA_TOKENIZADOR_S2, "35e8ec2187c8cdc7")
        # Frase de equivalencia_7b.py (FRASE), fijada por su huella.
        self.assertEqual(hashlib.sha256(an.FRASE_TOKENIZADOR.encode("utf-8")).hexdigest()[:16], "3533e025906e5d24")
        self.assertEqual(v3.detectar(an.FRASE_TOKENIZADOR, v3.REGEX_AMPLIO), [])


class DispositivoCuda(ConAnclaje):
    """F3 (D7): el anclaje acepta --dispositivo cuda (NO VERIFICADO) y lo registra en la tabla."""

    def test_cuda_queda_en_la_tabla(self):
        health_cuda = {**HEALTH, "verbalizer_device": "cuda:0", "reconstructor_device": "cuda:0",
                       "source_device": "cuda:0", "verbalizer_quantization": None,
                       "verbalizer_kv_cache_dtype": None, "reconstructor_fp8": False, "reconstructor_int4": False,
                       "source_fp8": False}
        with mock.patch.object(sys.modules[__name__], "HEALTH", health_cuda):
            codigo, consola = self.correr(self.ruta("t.json"), "--dispositivo", "cuda")
        self.assertEqual(codigo, 0, consola)
        self.assertIn("AVISO: --dispositivo cuda NO VERIFICADO", consola)
        self.assertTrue(consola.rstrip().endswith("anclaje v3 OK"))
        self.assertEqual(consola.splitlines().count("anclaje v3 OK"), 1)
        self.assertEqual(self.tabla(self.ruta("t.json"))[0]["servicio"]["dispositivo"], "cuda")

    def test_cuda_con_health_de_cpu_aborta_sin_tabla(self):
        codigo, _ = self.correr(self.ruta("t.json"), "--dispositivo", "cuda")
        self.assertIn("se requiere cuda", str(codigo))
        self.assertFalse(os.path.exists(self.ruta("t.json")))


if __name__ == "__main__":
    unittest.main()
