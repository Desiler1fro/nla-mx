"""
Tests de P40 y P42 en el piloto M1 v3: --dispositivo, --modelo, verificacion de /health con los
campos del PR #20, razon mse en la corrida, --tolerancia-prefijo y --aceptacion-tolerancia, y el
registro en resultados.json. Servicio falso, sin red.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import contextlib
import io
import json
import math
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import piloto_m1_v3 as v3  # noqa: E402
from test_piloto_m1_v3_progreso import (HEALTH, HUELLA_CONFIGURACION, HUELLA_CRITERIO, PAR,  # noqa: E402
                                        SCORE, ConServicioFalso, huella, leer_progreso, post_falso,
                                        urlopen_falso)

HEALTH_MPS = {**HEALTH, "verbalizer_device": "mps", "reconstructor_device": "mps", "source_device": "mps"}
HEALTH_7B = {**HEALTH, "extraction_layer": 20, "d_model": 3584, "mse_scale": 59.86651818838306,
             "verbalizer_model": "kitft/nla-qwen2.5-7b-L20-av",
             "reconstructor_model": "kitft/nla-qwen2.5-7b-L20-ar",
             "source_model": "Qwen/Qwen2.5-7B-Instruct"}
CUANTIZACION_APAGADA = {"verbalizer_quantization": None, "verbalizer_kv_cache_dtype": None,
                        "reconstructor_fp8": False, "reconstructor_int4": False, "source_fp8": False}
HEALTH_CUDA = {**HEALTH, "verbalizer_device": "cuda:0", "reconstructor_device": "cuda:0",
               "source_device": "cuda:0", **CUANTIZACION_APAGADA}
CUANTIZACION_ENCENDIDA = {"verbalizer_quantization": "fp8", "verbalizer_kv_cache_dtype": "fp8_e5m2",
                          "reconstructor_fp8": True, "reconstructor_int4": True, "source_fp8": True}
CAMPOS_PR20 = ("reconstructor_model", "mse_scale", "reconstruction_batch_size", "torch_version")
CLAVES_NUEVAS = {"dispositivo", "dtypes", "modelo", "ids_modelos", "tolerancia_prefijo",
                 "aceptacion_tolerancia", "torch_version", "reconstruction_batch_size"}


def score(cos, mse):
    return {"cosine_similarity": cos, "mse": mse}


def mse_para(razon, cos, d_model):
    """mse que da la razon pedida: razon = mse * d / (2 (1 - cos))."""
    return razon * 2 * (1 - cos) / d_model


def verificar(health, **kw):
    with mock.patch.object(v3, "_get", return_value=health):
        return v3.verificar_health("http://falso", **kw)


class VerificarHealth(unittest.TestCase):
    def aborta(self, health, *fragmentos, **kw):
        with self.assertRaises(SystemExit) as cm:
            verificar(health, **kw)
        mensaje = str(cm.exception.code)
        self.assertTrue(mensaje.startswith("Abortado por /health: "), mensaje)
        for f in fragmentos:
            self.assertIn(f, mensaje)

    def test_servicio_bien_configurado_pasa_con_los_valores_por_omision(self):
        self.assertEqual(verificar(HEALTH), HEALTH)

    def test_servicio_sin_los_campos_del_pr20_no_pasa(self):
        viejo = {k: v for k, v in HEALTH.items() if k not in CAMPOS_PR20}
        self.aborta(viejo, *CAMPOS_PR20)

    def test_cada_campo_nuevo_ausente_aborta(self):
        for campo in CAMPOS_PR20 + ("verbalizer_dtype", "reconstructor_dtype", "source_dtype",
                                    "verbalizer_model", "source_model", "d_model"):
            with self.subTest(campo=campo):
                self.aborta({k: v for k, v in HEALTH.items() if k != campo}, campo)

    def test_dtypes_distintos_de_bfloat16_abortan(self):
        for campo in ("verbalizer_dtype", "reconstructor_dtype", "source_dtype"):
            for dtype in ("float16", "float32", None):
                with self.subTest(campo=campo, dtype=dtype):
                    self.aborta({**HEALTH, campo: dtype}, campo, "bfloat16")

    def test_modelos_y_d_model_del_otro_modelo_abortan(self):
        for campo in ("verbalizer_model", "reconstructor_model", "source_model", "d_model"):
            with self.subTest(campo=campo):
                self.aborta({**HEALTH, campo: HEALTH_7B[campo]}, campo, "--modelo 1.5b")

    def test_mse_scale_tolerancia_relativa_1e9(self):
        self.assertEqual(verificar({**HEALTH, "mse_scale": 1.0 + 5e-10}), {**HEALTH, "mse_scale": 1.0 + 5e-10})
        self.aborta({**HEALTH, "mse_scale": 1.0 + 2e-9}, "mse_scale")

    def test_mse_scale_que_no_es_numero_aborta(self):
        for valor in ("1.0", None, True, math.nan, math.inf, 59.86651818838306):
            with self.subTest(valor=valor):
                self.aborta({**HEALTH, "mse_scale": valor}, "mse_scale")

    def test_lote_distinto_de_4_aborta(self):
        for lote in (8, 1, "4", None):
            with self.subTest(lote=lote):
                self.aborta({**HEALTH, "reconstruction_batch_size": lote}, "reconstruction_batch_size")

    def test_torch_version_vacia_o_no_texto_aborta(self):
        for valor in ("", "   ", None, 2.13):
            with self.subTest(valor=valor):
                self.aborta({**HEALTH, "torch_version": valor}, "torch_version")

    def test_comprobaciones_de_antes_siguen(self):
        self.aborta({**HEALTH, "status": "unhealthy"}, "status")
        self.aborta({**HEALTH, "max_concurrent": 24}, "max_concurrent")
        self.aborta({**HEALTH, "reconstructor_available": False}, "reconstructor no disponible")
        self.aborta({**HEALTH, "limits": {"max_new_tokens": 100}}, "max_new_tokens")
        self.aborta({**HEALTH, "extraction_layer": 20}, "extraction_layer")
        self.aborta({**HEALTH, "source_device": "cuda:0"}, "source_device", "se requiere cpu")

    def test_dispositivo(self):
        self.assertEqual(verificar(HEALTH_MPS, dispositivo="mps"), HEALTH_MPS)
        self.aborta(HEALTH_MPS, "verbalizer_device", "se requiere cpu")
        self.aborta(HEALTH, "verbalizer_device", "se requiere mps", dispositivo="mps")

    def test_modelo_7b(self):
        self.assertEqual(verificar(HEALTH_7B, modelo="7b"), HEALTH_7B)
        self.aborta(HEALTH, "extraction_layer", "d_model", "mse_scale", "reconstructor_model", modelo="7b")
        self.aborta(HEALTH_7B, "extraction_layer", "d_model", "mse_scale")

    def test_la_tabla_de_modelos_coincide_con_los_checkpoints(self):
        self.assertEqual(v3.MODELOS["1.5b"]["capa"], v3.CAPA)
        self.assertEqual(v3.MODELOS["7b"]["capa"], 20)
        self.assertAlmostEqual(v3.MODELOS["7b"]["mse_scale"], math.sqrt(3584), places=12)
        self.assertAlmostEqual(v3.MODELOS["7b"]["mse_scale"] ** 2, v3.MODELOS["7b"]["d_model"], places=9)


class DispositivoCuda(unittest.TestCase):
    """F3 (D7): --dispositivo cuda, NO VERIFICADO. Con cpu y mps nada cambia (R9)."""

    def verificar_con_consola(self, health, **kw):
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola):
            r = verificar(health, **kw)
        return r, consola.getvalue()

    def aborta(self, health, *fragmentos, **kw):
        with self.assertRaises(SystemExit) as cm, contextlib.redirect_stdout(io.StringIO()):
            verificar(health, **kw)
        mensaje = str(cm.exception.code)
        self.assertTrue(mensaje.startswith("Abortado por /health: "), mensaje)
        for f in fragmentos:
            self.assertIn(f, mensaje)

    def test_cuda_aceptado_en_cualquier_indice(self):
        r, _ = self.verificar_con_consola(HEALTH_CUDA, dispositivo="cuda")
        self.assertEqual(r, HEALTH_CUDA)
        dos = {**HEALTH_CUDA, "reconstructor_device": "cuda:1", "source_device": "cuda:1"}
        self.assertEqual(self.verificar_con_consola(dos, dispositivo="cuda")[0], dos)
        self.assertEqual(self.verificar_con_consola(HEALTH_CUDA, dispositivo="cuda", modelo="1.5b")[0],
                         HEALTH_CUDA)

    def test_cuda_con_un_modelo_en_cpu_aborta(self):
        for campo in ("verbalizer_device", "reconstructor_device", "source_device"):
            with self.subTest(campo=campo):
                self.aborta({**HEALTH_CUDA, campo: "cpu"}, campo, "se requiere cuda", dispositivo="cuda")
        self.aborta(HEALTH_CUDA, "verbalizer_device", "se requiere cpu")

    def test_cuda_con_cuantizacion_encendida_o_ausente_aborta(self):
        for campo, valor in CUANTIZACION_ENCENDIDA.items():
            with self.subTest(campo=campo):
                self.aborta({**HEALTH_CUDA, campo: valor}, campo, "None o False", dispositivo="cuda")
                self.aborta({k: v for k, v in HEALTH_CUDA.items() if k != campo}, campo, dispositivo="cuda")

    def test_cpu_y_mps_no_miran_la_cuantizacion(self):
        # R9: fuera de cuda, ni presentes ni ausentes cambian nada.
        con = {**HEALTH, **CUANTIZACION_ENCENDIDA}
        self.assertEqual(self.verificar_con_consola(con), (con, ""))
        con_mps = {**HEALTH_MPS, **CUANTIZACION_ENCENDIDA}
        self.assertEqual(self.verificar_con_consola(con_mps, dispositivo="mps"), (con_mps, ""))

    def test_aviso_solo_con_cuda(self):
        self.assertEqual(self.verificar_con_consola(HEALTH)[1], "")
        self.assertEqual(self.verificar_con_consola(HEALTH_MPS, dispositivo="mps")[1], "")
        consola = self.verificar_con_consola(HEALTH_CUDA, dispositivo="cuda")[1]
        self.assertTrue(consola.startswith("AVISO: --dispositivo cuda NO VERIFICADO"), consola)
        self.assertEqual(consola.count("\n"), 1)
        # Los conteos del orquestador (cadena_tandas_v3) buscan lineas que empiezan asi.
        self.assertFalse(consola.startswith(("Abortado", "Duracion ", "anclaje v3 OK")))

    def test_aviso_tambien_si_health_aborta(self):
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), self.assertRaises(SystemExit):
            verificar(HEALTH, dispositivo="cuda")
        self.assertIn("NO VERIFICADO", consola.getvalue())


class ValoresPorOmisionR9(unittest.TestCase):
    def test_omisiones_sin_cambios(self):
        self.assertEqual(v3.DISPOSITIVO_POR_OMISION, "cpu")
        self.assertEqual(v3.MODELO_POR_OMISION, "1.5b")
        self.assertEqual(v3.DISPOSITIVOS[:2], ("cpu", "mps"))
        self.assertEqual(v3.DISPOSITIVO_NO_VERIFICADO, "cuda")
        self.assertIn("cuda", v3.DISPOSITIVOS)

    def test_configuracion_registrada_con_cpu_trae_las_claves_de_antes(self):
        conf = v3.configuracion_registrada(HEALTH, "1.5b", "cpu", 1e-5, None)
        self.assertEqual(set(conf) - set(v3.CONFIGURACION_SERVICIO), CLAVES_NUEVAS)
        self.assertEqual(set(v3.configuracion_registrada(HEALTH_CUDA, "7b", "cuda", 1e-5, None)), set(conf))

    def test_firma_de_verificar_health_sin_cambios(self):
        import inspect
        p = inspect.signature(v3.verificar_health).parameters
        self.assertEqual(list(p), ["base_url", "modelo", "dispositivo"])
        self.assertEqual((p["modelo"].default, p["dispositivo"].default), ("1.5b", "cpu"))


class CriterioDelModelo(unittest.TestCase):
    def test_con_el_1_5b_la_huella_del_criterio_no_cambia(self):
        self.assertEqual(huella(v3.criterio(v3.MODELOS["1.5b"]["capa"])), HUELLA_CRITERIO)
        self.assertEqual(v3.criterio(v3.MODELOS["1.5b"]["capa"]), v3.criterio())

    def test_con_el_7b_solo_cambia_la_capa(self):
        a, b = v3.criterio(), v3.criterio(v3.MODELOS["7b"]["capa"])
        self.assertEqual({k for k in a if a[k] != b[k]}, {"capa"})


class RazonMse(unittest.TestCase):
    def test_se_comprueba_en_la_primera_con_1_menos_cos_suficiente(self):
        r = v3.ComprobacionRazonMse("1.5b")
        r.observar(score(0.995, 0.5))   # 1 - cos < 0.01: se salta aunque la razon no cuadre
        r.observar(score(0.6, mse_para(1.0, 0.6, 1536)))
        reg = r.registro(final=True)
        self.assertEqual(reg["estado"], "comprobada")
        self.assertEqual(reg["indice"], 1)
        self.assertAlmostEqual(reg["valor"], 1.0, places=12)
        self.assertEqual(reg["respuestas_examinadas"], 2)
        self.assertEqual(reg["razon_esperada"], 1.0)

    def test_comprobada_una_vez_no_se_vuelve_a_mirar(self):
        r = v3.ComprobacionRazonMse("1.5b")
        r.observar(score(0.6, mse_para(1.0, 0.6, 1536)))
        r.observar(score(0.6, 0.2))
        r.observar({})
        self.assertEqual(r.registro(final=True)["respuestas_examinadas"], 1)

    def test_fuera_de_tolerancia_aborta(self):
        r = v3.ComprobacionRazonMse("1.5b")
        with self.assertRaises(SystemExit) as cm:
            r.observar(score(0.6, 0.2))   # razon 384
        self.assertIn("razon mse", str(cm.exception.code))
        self.assertIn("mse_scale", str(cm.exception.code))

    def test_tolerancia_relativa_1e4(self):
        v3.ComprobacionRazonMse("1.5b").observar(score(0.6, mse_para(1.0 + 0.5e-4, 0.6, 1536)))
        with self.assertRaises(SystemExit):
            v3.ComprobacionRazonMse("1.5b").observar(score(0.6, mse_para(1.0 + 2e-4, 0.6, 1536)))

    def test_7b_espera_3584(self):
        r = v3.ComprobacionRazonMse("7b")
        r.observar(score(0.6, mse_para(3584.0, 0.6, 3584)))
        self.assertAlmostEqual(r.registro(final=True)["valor"], 3584.0, places=6)
        with self.assertRaises(SystemExit):   # razon 1.0 en el 7B: el mse_scale del 1.5B aplicado al 7B
            v3.ComprobacionRazonMse("7b").observar(score(0.6, mse_para(1.0, 0.6, 3584)))

    def test_mse_o_cos_nulos_ausentes_o_no_finitos_abortan(self):
        malos = [{"cosine_similarity": 0.6}, {"mse": 0.1}, score(None, 0.1), score(0.6, None),
                 score(math.nan, 0.1), score(0.6, math.inf), score(0.6, "0.1"), score(True, 0.1)]
        for resp in malos:
            with self.subTest(resp=resp):
                with self.assertRaises(SystemExit) as cm:
                    v3.ComprobacionRazonMse("1.5b").observar(resp)
                self.assertIn("/score sin", str(cm.exception.code))

    def test_nulos_abortan_aunque_la_respuesta_se_fuera_a_saltar(self):
        with self.assertRaises(SystemExit):
            v3.ComprobacionRazonMse("1.5b").observar(score(0.999, None))

    def test_cos_mayor_que_1_no_divide(self):
        r = v3.ComprobacionRazonMse("1.5b")
        r.observar(score(1.0, 0.0))
        r.observar(score(1.0000001, 0.0))
        self.assertEqual(r.registro(final=True)["estado"], "no_comprobada")

    def test_pendiente_y_no_comprobada(self):
        r = v3.ComprobacionRazonMse("1.5b")
        self.assertEqual(r.registro(final=False)["estado"], "pendiente")
        r.observar(score(0.995, 0.0))
        self.assertEqual(r.registro(final=False)["estado"], "pendiente")
        reg = r.registro(final=True)
        self.assertEqual(reg["estado"], "no_comprobada")
        self.assertNotIn("valor", reg)
        self.assertEqual(reg["respuestas_examinadas"], 1)


class EvaluarP2(unittest.TestCase):
    def brazo(self, l2):
        return {"posiciones": {"linea_base": 3, "g3": 4}, "token_ids": [1, 2, 3, 4, 5],
                "tokens_enviados": {"3": {"token_id": 4, "l2_norm": l2}, "4": {"token_id": 5, "l2_norm": l2}}}

    def test_igual_con_1e5_explicito(self):
        for l2 in (100.0, 100.0 * (1 + 2e-5)):
            cue, neu = self.brazo(100.0), self.brazo(l2)
            self.assertEqual(v3.evaluar_p2(cue, neu, "linea_base"),
                             v3.evaluar_p2(cue, neu, "linea_base", 1e-5))

    def test_la_tolerancia_decide(self):
        cue, neu = self.brazo(100.0), self.brazo(100.0 * (1 + 2e-5))
        self.assertEqual(v3.evaluar_p2(cue, neu, "g3")["estado"], "no_cumple")
        self.assertEqual(v3.evaluar_p2(cue, neu, "g3", 1e-4)["estado"], "cumple")


class Argumentos(ConServicioFalso):
    """Errores de argumentos: salen con 2 antes de llamar al servicio y sin crear carpeta."""

    def rechaza(self, *argv):
        with mock.patch.object(v3, "verificar_health") as health, \
                mock.patch.object(v3, "cargar_fuente") as fuente, \
                self.assertRaises(SystemExit) as cm:
            self.correr("--corrida", "arg", *argv)
        self.assertEqual(cm.exception.code, 2)
        health.assert_not_called()
        fuente.assert_not_called()
        self.assertFalse(os.path.exists(self.carpeta("arg")))

    def test_tolerancias_no_permitidas(self):
        for t in ("1e-6", "2e-5", "0.1", "abc", "nan", "inf"):
            with self.subTest(t=t):
                self.rechaza("--tolerancia-prefijo", t)

    def test_1e2_exige_aceptacion(self):
        self.rechaza("--tolerancia-prefijo", "1e-2")
        self.rechaza("--tolerancia-prefijo", "1e-2", "--aceptacion-tolerancia", "  ")

    def test_aceptacion_solo_con_1e2(self):
        for t in ("1e-5", "1e-4", "1e-3"):
            with self.subTest(t=t):
                self.rechaza("--tolerancia-prefijo", t, "--aceptacion-tolerancia", "bitacora 37")
        self.rechaza("--aceptacion-tolerancia", "bitacora 37")

    def test_dispositivo_y_modelo_desconocidos(self):
        self.rechaza("--dispositivo", "tpu")
        self.rechaza("--modelo", "3b")

    def test_valores_permitidos(self):
        for t in ("1e-5", "0.00001", "1e-4", "1e-3", "1E-3"):
            with self.subTest(t=t):
                self.assertIn(v3._tipo_tolerancia(t), v3.TOLERANCIAS_PREFIJO)


class Corrida(ConServicioFalso):
    """main() completo contra el servicio falso, con /health y /score a eleccion."""

    def correr_con(self, corrida, *argv, health=HEALTH, post=post_falso):
        consola = io.StringIO()
        with mock.patch.object(sys, "argv", ["piloto_m1_v3.py", "--corrida", corrida, "--only", PAR.id, *argv]), \
                mock.patch.object(v3, "_get", return_value=health), \
                mock.patch.object(v3, "_post", side_effect=post), \
                mock.patch("urllib.request.urlopen", side_effect=urlopen_falso), \
                contextlib.redirect_stdout(consola), contextlib.redirect_stderr(io.StringIO()):
            v3.main()
        return consola.getvalue()

    def resultados(self, corrida):
        with open(os.path.join(self.carpeta(corrida), "resultados.json"), encoding="utf-8") as f:
            return json.load(f)

    def eventos(self, corrida):
        return leer_progreso(os.path.join(self.carpeta(corrida), "progreso.jsonl"))


def post_con_score(respuesta):
    def post(base_url, path, payload, timeout):
        return dict(respuesta) if path == "/score" else post_falso(base_url, path, payload, timeout)
    return post


def post_7b(base_url, path, payload, timeout):
    if path == "/score":
        return score(SCORE["cosine_similarity"], mse_para(3584.0, SCORE["cosine_similarity"], 3584))
    respuesta = post_falso(base_url, path, payload, timeout)
    return {**respuesta, "layer_index": 20} if path == "/extract" else respuesta


class CorridaPorOmision(Corrida):
    """Regla de 34.4: con cpu, 1.5b y 1e-5, lo de siempre mas los campos nuevos."""

    def setUp(self):
        super().setUp()
        self.consola = self.correr_con("omision")
        self.res = self.resultados("omision")
        self.ev = self.eventos("omision")

    def test_criterio_y_constante_sin_cambios(self):
        # ConServicioFalso cambia K, que entra en el criterio: aqui se compara contra criterio()
        # del mismo entorno; la huella real se fija en CriterioDelModelo.
        self.assertEqual(self.res["criterio"], v3.criterio())
        self.assertEqual(huella(v3.CONFIGURACION_SERVICIO), HUELLA_CONFIGURACION)

    def test_configuracion_es_la_constante_mas_lo_nuevo(self):
        conf = self.res["configuracion_servicio"]
        self.assertEqual({k: conf[k] for k in v3.CONFIGURACION_SERVICIO}, v3.CONFIGURACION_SERVICIO)
        self.assertEqual(set(conf) - set(v3.CONFIGURACION_SERVICIO), CLAVES_NUEVAS)
        self.assertEqual(conf["dispositivo"], "cpu")
        self.assertEqual(conf["dtypes"], {"verbalizer": "bfloat16", "reconstructor": "bfloat16",
                                          "source": "bfloat16"})
        self.assertEqual(conf["modelo"], "1.5b")
        self.assertEqual(conf["ids_modelos"]["reconstructor_model"], HEALTH["reconstructor_model"])
        self.assertEqual(conf["tolerancia_prefijo"], 1e-5)
        self.assertIsNone(conf["aceptacion_tolerancia"])
        self.assertEqual(conf["torch_version"], HEALTH["torch_version"])
        self.assertEqual(conf["reconstruction_batch_size"], 4)

    def test_razon_mse_en_campo_propio_y_no_en_la_configuracion(self):
        reg = self.res["comprobacion_razon_mse"]
        self.assertEqual(reg["estado"], "comprobada")
        self.assertEqual(reg["indice"], 0)
        self.assertAlmostEqual(reg["valor"], 1.0, places=9)
        self.assertNotIn("razon_mse", self.res["configuracion_servicio"])
        self.assertNotIn("comprobacion_razon_mse", self.res["configuracion_servicio"])
        self.assertNotIn("AVISO", self.consola)

    def test_progreso_jsonl_no_cambia(self):
        inicio, fin = self.ev[0], self.ev[-1]
        self.assertEqual(inicio["configuracion_servicio"], v3.CONFIGURACION_SERVICIO)
        self.assertEqual(inicio["criterio"], v3.criterio())
        self.assertEqual(set(fin), {"formato", "seq", "t", "evento", "duracion_s", "resultados"})
        self.assertFalse(any("razon" in json.dumps(e) for e in self.ev))


class CorridaSinRazonComprobable(Corrida):
    def test_no_comprobada_sin_abortar_pendiente_en_los_intermedios(self):
        guardados = []
        original = v3._guardar

        def guardar(path, obj):
            guardados.append(dict(obj["comprobacion_razon_mse"]))
            return original(path, obj)

        with mock.patch.object(v3, "_guardar", side_effect=guardar):
            consola = self.correr_con("sin", post=post_con_score(score(0.995, 0.0)))
        self.assertEqual([g["estado"] for g in guardados], ["pendiente", "no_comprobada"])
        self.assertEqual(self.resultados("sin")["comprobacion_razon_mse"]["estado"], "no_comprobada")
        self.assertIn("AVISO: razon mse no comprobada", consola)
        self.assertEqual(self.eventos("sin")[-1]["evento"], "fin")
        self.assertFalse(any("razon" in json.dumps(e) for e in self.eventos("sin")))


class CorridaQueAborta(Corrida):
    def aborta(self, corrida, respuesta, fragmento):
        with self.assertRaises(SystemExit) as cm:
            self.correr_con(corrida, post=post_con_score(respuesta))
        self.assertIn(fragmento, str(cm.exception.code))
        ultimo = self.eventos(corrida)[-1]
        self.assertEqual((ultimo["evento"], ultimo["tipo"]), ("error", "SystemExit"))

    def test_razon_fuera_de_tolerancia(self):
        self.aborta("razon", score(0.6, 0.2), "razon mse")

    def test_mse_o_cos_ausentes_o_nulos(self):
        self.aborta("sin-mse", {"cosine_similarity": 0.6}, "/score sin mse")
        self.aborta("cos-nulo", score(None, 0.1), "/score sin cosine_similarity")

    def test_servicio_sin_campos_nuevos_aborta_antes_de_crear_la_carpeta(self):
        viejo = {k: v for k, v in HEALTH.items() if k not in CAMPOS_PR20}
        with self.assertRaises(SystemExit):
            self.correr_con("viejo", health=viejo)
        self.assertFalse(os.path.exists(self.carpeta("viejo")))


class CorridaConOpciones(Corrida):
    def test_7b(self):
        self.correr_con("7b", "--modelo", "7b", health=HEALTH_7B, post=post_7b)
        res = self.resultados("7b")
        self.assertEqual(res["criterio"]["capa"], 20)
        self.assertEqual({k: v for k, v in res["criterio"].items() if k != "capa"},
                         {k: v for k, v in v3.criterio().items() if k != "capa"})
        self.assertEqual(res["configuracion_servicio"]["modelo"], "7b")
        self.assertEqual(res["configuracion_servicio"]["ids_modelos"]["source_model"], "Qwen/Qwen2.5-7B-Instruct")
        self.assertAlmostEqual(res["comprobacion_razon_mse"]["valor"], 3584.0, places=6)

    def test_7b_con_extract_en_la_capa_18_aborta(self):
        with self.assertRaises(SystemExit) as cm:
            self.correr_con("7b-capa", "--modelo", "7b", health=HEALTH_7B)
        self.assertIn("layer_index=18", str(cm.exception.code))

    def test_mps(self):
        self.correr_con("mps", "--dispositivo", "mps", health=HEALTH_MPS)
        self.assertEqual(self.resultados("mps")["configuracion_servicio"]["dispositivo"], "mps")

    def test_cuda(self):
        consola = self.correr_con("cuda", "--dispositivo", "cuda", health=HEALTH_CUDA)
        self.assertEqual(self.resultados("cuda")["configuracion_servicio"]["dispositivo"], "cuda")
        self.assertIn("AVISO: --dispositivo cuda NO VERIFICADO", consola)

    def test_tolerancia_y_aceptacion_quedan_registradas_y_llegan_a_p2(self):
        original = v3.evaluar_p2
        with mock.patch.object(v3, "evaluar_p2", side_effect=original) as espia:
            self.correr_con("tol", "--tolerancia-prefijo", "1e-2", "--aceptacion-tolerancia", "bitacora 37.6")
        conf = self.resultados("tol")["configuracion_servicio"]
        self.assertEqual(conf["tolerancia_prefijo"], 1e-2)
        self.assertEqual(conf["aceptacion_tolerancia"], "bitacora 37.6")
        self.assertTrue(espia.call_args_list)
        self.assertTrue(all(c.args[3] == 1e-2 for c in espia.call_args_list))


if __name__ == "__main__":
    unittest.main()
