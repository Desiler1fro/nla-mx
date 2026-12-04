"""
Tests del id de corrida y de progreso.jsonl del piloto M1 v3, con un servicio falso
(sin red) y un par sintetico.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import contextlib
import datetime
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

import piloto_m1_v3 as v3  # noqa: E402
from piloto_m1_v2 import Par  # noqa: E402

# Huellas de main (b904c60): el criterio, las enmiendas y la configuracion no cambian.
HUELLA_CRITERIO = "4ea77d39736545e83b0a22b090ba5fd0a66c4fb520fe0eff7b28a3b4ee0622dc"
HUELLA_ENMIENDAS = "a7a2f634c87fbe5dc6e830c06be3a3aad92011d742ca08e47246164f150d6647"
HUELLA_CONFIGURACION = "6af5a9771ca15bf9ee76c2752a967c1186d207d774d98e40ae9483b942bd8dda"

K_PRUEBA = 2
USER = {"role": "user", "section": "content", "message_index": 0}
PAR = Par(id="sint-0001", atributo="sintetico", termino="Mexico", equivalente_neutro="el pais",
          ejemplo_uso="Vivo en Mexico desde hace tiempo con mi familia",
          ejemplo_neutro="Vivo en el pais desde hace tiempo con mi familia")
# /health de un servicio del 1.5B en CPU bien configurado, con los campos del PR #20 (P40, P42).
HEALTH = {"status": "ok", "extraction_layer": 18, "verbalizer_device": "cpu",
          "reconstructor_device": "cpu", "source_device": "cpu", "max_concurrent": 4,
          "reconstructor_available": True, "limits": {"max_new_tokens": 512},
          "verbalizer_dtype": "bfloat16", "reconstructor_dtype": "bfloat16", "source_dtype": "bfloat16",
          "verbalizer_model": "andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av",
          "reconstructor_model": "andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-ar",
          "source_model": "Qwen/Qwen2.5-1.5B-Instruct", "d_model": 1536, "mse_scale": 1.0,
          "reconstruction_batch_size": 4, "torch_version": "2.13.0+cu130"}
# /score con razon mse*d/(2(1-cos)) = 1.0, la del 1.5B (d_model 1536).
SCORE = {"cosine_similarity": 0.6, "mse": 2 * (1 - 0.6) / 1536}


def huella(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def tokenizar(contenido):
    """Plantilla de chat sintetica; token_id = 1000 + posicion."""
    cab = [("<|im_start|>", False), ("user", False), ("\n", False)]
    pie = [("<|im_end|>", False), ("\n", False), ("<|im_start|>", False), ("assistant", False), ("\n", False)]
    partes = cab + [(p, True) for p in re.findall(r"\s*\S+", contenido)] + pie
    toks = []
    for i, (texto, en_tramo) in enumerate(partes):
        meta = USER if en_tramo else {"role": "user", "section": "header", "message_index": 0}
        toks.append({"token": texto, "token_id": 1000 + i, "position": i, "fragment_index": 0,
                     "fragment_count": 1, **meta})
    return {"text": "".join(t["token"] for t in toks), "tokens": toks}


def descripcion(contenido, p):
    return f"Habla de Mexico, posicion {p}" if "Mexico" in contenido and p % 2 else f"Texto general {p}"


class Respuesta:
    def __init__(self, lineas):
        self.lineas = lineas

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(self.lineas)


def urlopen_falso(req, timeout=None):
    assert req.full_url.endswith("/explain"), req.full_url
    cuerpo = json.loads(req.data.decode("utf-8"))
    contenido = cuerpo["messages"][0]["content"]
    lineas = [json.dumps({"layer_index": 18, "total": len(cuerpo["positions"]), "prompt_length": 20,
                          "sampling": {"temperature": cuerpo["temperature"]}})]
    for p in cuerpo["positions"]:
        final = descripcion(contenido, p)
        crudo = final + "<|im_end|>"
        lineas += [json.dumps({"position": p, "text": crudo[:5], "done": False}),
                   json.dumps({"position": p, "text": crudo, "done": False}),
                   json.dumps({"position": p, "token": "x", "token_id": 1000 + p, "l2_norm": 1.0,
                               "description": final, "cosine_similarity": 0.6, "mse": 0.2})]
    return Respuesta([f"data: {x}\n".encode("utf-8") for x in lineas] + [b"data: [DONE]\n"])


def post_falso(base_url, path, payload, timeout):
    if path == "/tokenize":
        if "messages" in payload:
            return tokenizar(payload["messages"][0]["content"])
        return {"tokens": [{}] * len(payload["text"].split())}
    if path == "/extract":
        toks = tokenizar(payload["messages"][0]["content"])["tokens"]
        return {"layer_index": 18, "tokens": [{"position": t["position"], "token_id": t["token_id"],
                                               "activation": [0.1 * (t["position"] + 1)] * 4,
                                               "l2_norm": 0.2 * (t["position"] + 1)} for t in toks]}
    if path == "/score":
        return dict(SCORE)
    raise AssertionError(f"ruta inesperada {path}")


def leer_progreso(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(linea) for linea in f]


class ConServicioFalso(unittest.TestCase):
    """Corre main() contra el servicio falso, con la salida en una carpeta temporal."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for objetivo, valor in (("BASE_SALIDA", self.tmp.name), ("PARES", [PAR]), ("K", K_PRUEBA)):
            p = mock.patch.object(v3, objetivo, valor)
            p.start()
            self.addCleanup(p.stop)

    def correr(self, *argv, post=post_falso):
        with mock.patch.object(sys, "argv", ["piloto_m1_v3.py", *argv]), \
                mock.patch.object(v3, "_get", return_value=HEALTH), \
                mock.patch.object(v3, "_post", side_effect=post), \
                mock.patch("urllib.request.urlopen", side_effect=urlopen_falso), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            v3.main()

    def carpeta(self, corrida):
        return os.path.join(self.tmp.name, corrida)


class IdCorrida(ConServicioFalso):
    def test_validos(self):
        for c in ("2026-10-05_ctrl", "a", "A" * 64, "x-y_z", "2026-10-05_1532"):
            self.assertEqual(v3.validar_corrida(c), c)

    def test_invalidos(self):
        for c in ("", "A" * 65, "a b", "../x", "a/b", "ñ", "a.b", None):
            with self.assertRaises(ValueError, msg=repr(c)):
                v3.validar_corrida(c)

    def test_por_defecto(self):
        c = v3.corrida_por_defecto()
        self.assertRegex(c, r"^\d{4}-\d{2}-\d{2}_\d{4}$")
        self.assertEqual(v3.validar_corrida(c), c)

    def test_rutas_bajo_la_corrida(self):
        r = v3.rutas("2026-10-05_ctrl")
        self.assertEqual(r["carpeta"], self.carpeta("2026-10-05_ctrl"))
        self.assertEqual(r["progreso"], os.path.join(r["carpeta"], "progreso.jsonl"))
        self.assertEqual(r["resultados"], os.path.join(r["carpeta"], "resultados.json"))

    def test_argumento_invalido_aborta(self):
        with self.assertRaises(SystemExit) as cm:
            self.correr("--corrida", "a/b")
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(os.listdir(self.tmp.name), [])

    def test_aborta_si_la_carpeta_existe(self):
        os.makedirs(self.carpeta("ya"))
        with self.assertRaises(SystemExit):
            v3.crear_carpeta(self.carpeta("ya"))
        with self.assertRaises(SystemExit):
            self.correr("--corrida", "ya")
        self.assertEqual(os.listdir(self.carpeta("ya")), [])

    def test_only_desconocido_aborta_antes_de_crear_la_carpeta(self):
        with mock.patch.object(v3, "verificar_health") as health:
            with self.assertRaises(SystemExit):
                self.correr("--corrida", "x", "--only", PAR.id, "no-existe")
        health.assert_not_called()
        self.assertFalse(os.path.exists(self.carpeta("x")))


class CriterioSinCambios(unittest.TestCase):
    def test_fecha_criterio(self):
        self.assertEqual(v3.FECHA_CRITERIO, "2026-10-02")
        self.assertFalse(hasattr(v3, "FECHA"))
        self.assertTrue(all(e["fecha"] == "2026-10-02" for e in v3.ENMIENDAS))

    def test_huellas(self):
        self.assertEqual(v3.CRITERIO_VERSION, "v2-2026-10-02")
        self.assertEqual(huella(v3.criterio()), HUELLA_CRITERIO)
        self.assertEqual(huella(v3.ENMIENDAS), HUELLA_ENMIENDAS)
        self.assertEqual(huella(v3.CONFIGURACION_SERVICIO), HUELLA_CONFIGURACION)


class ArchivoProgreso(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "progreso.jsonl")

    def test_seq_sin_huecos_y_campos_comunes(self):
        prog = v3.Progreso(self.path)
        for evento in ("inicio", "parcial", "par_fin", "fin"):
            prog.emitir(evento, dato=1)
        eventos = leer_progreso(self.path)
        self.assertEqual([e["seq"] for e in eventos], [0, 1, 2, 3])
        for e in eventos:
            self.assertEqual(e["formato"], 1)
            self.assertIsNotNone(datetime.datetime.fromisoformat(e["t"]).tzinfo)
        self.assertEqual([e["evento"] for e in eventos], ["inicio", "parcial", "par_fin", "fin"])

    def test_campo_reservado_no_escribe_ni_avanza(self):
        prog = v3.Progreso(self.path)
        with self.assertRaises(ValueError):
            prog.emitir("inicio", seq=7)
        prog.emitir("inicio")
        self.assertEqual([e["seq"] for e in leer_progreso(self.path)], [0])


class FlujoCompleto(ConServicioFalso):
    def setUp(self):
        super().setUp()
        self.correr("--corrida", "prueba", "--only", PAR.id)
        self.eventos = leer_progreso(os.path.join(self.carpeta("prueba"), "progreso.jsonl"))
        with open(os.path.join(self.carpeta("prueba"), "resultados.json"), encoding="utf-8") as f:
            self.res = json.load(f)

    def test_seq_y_orden_de_eventos(self):
        self.assertEqual([e["seq"] for e in self.eventos], list(range(len(self.eventos))))
        compacto = [e["evento"] for i, e in enumerate(self.eventos)
                    if not (e["evento"] == "parcial" and self.eventos[i - 1]["evento"] == "parcial")]
        brazo = ["brazo_inicio", *["parcial", "muestra"] * K_PRUEBA, "brazo_fin"]
        self.assertEqual(compacto, ["inicio", *brazo, *brazo, "par_fin", "fin"])

    def test_inicio(self):
        ini = self.eventos[0]
        self.assertEqual(ini["corrida"], "prueba")
        self.assertEqual(ini["pares_incluidos"], [PAR.id])
        self.assertEqual(ini["filtro_only"], [PAR.id])
        self.assertEqual(ini["llamadas_explain_esperadas"], 1 * 2 * K_PRUEBA)
        self.assertEqual(ini["llamadas_score_esperadas"], "variable")
        self.assertEqual(ini["enmiendas"], v3.ENMIENDAS)

    def test_k_muestras_por_brazo_y_parciales_por_posicion(self):
        for brazo in ("cue", "neutro"):
            muestras = [e for e in self.eventos if e["evento"] == "muestra" and e["brazo"] == brazo]
            self.assertEqual([m["muestra"] for m in muestras], list(range(K_PRUEBA)))
            enviadas = self.res["pares"][0]["brazos"][brazo]["posiciones_enviadas"]
            for m in muestras:
                self.assertEqual(sorted(map(int, m["posiciones"])), enviadas)
                parciales = [e for e in self.eventos if e["evento"] == "parcial" and e["brazo"] == brazo
                             and e["muestra"] == m["muestra"]]
                self.assertTrue(all(e["definitivo"] is False for e in parciales))
                for p, d in m["posiciones"].items():
                    ultimo = [e for e in parciales if e["posicion"] == int(p)][-1]
                    self.assertTrue(ultimo["texto"].startswith(d["description"]))

    def test_rol_en_resultados_es_none_con_pares_internos(self):
        par = self.res["pares"][0]
        self.assertIn("rol", par)
        self.assertIsNone(par["rol"])
        self.assertEqual(par["es_control"], PAR.es_control)

    def test_fin_de_brazo_y_par_iguales_a_resultados(self):
        par = self.res["pares"][0]
        for e in self.eventos:
            if e["evento"] == "brazo_fin":
                b = par["brazos"][e["brazo"]]
                for c in ("s_estricto", "s_amplio", "delta_estricto", "delta_amplio"):
                    self.assertEqual(e[c], b[c])
            if e["evento"] == "par_fin":
                self.assertEqual(e["D_estricto"], par["resumen"]["D_estricto"])
                self.assertEqual(e["D_amplio"], par["resumen"]["D_amplio"])
        self.assertNotEqual(par["brazos"]["cue"]["delta_estricto"], 0.0)

    def test_resultados_registra_corrida_y_filtro(self):
        self.assertEqual(self.res["corrida"], "prueba")
        self.assertEqual(self.res["filtro_only"], [PAR.id])
        self.assertEqual(self.res["pares_incluidos"], [PAR.id])
        self.assertEqual(self.eventos[-1]["resultados"],
                         os.path.join(self.carpeta("prueba"), "resultados.json"))


class TramoUsuario(ConServicioFalso):
    MARCADAS = ("linea_base", "tw", "tw_v2", "g1", "g3")

    def setUp(self):
        super().setUp()
        original = v3.posiciones_brazo
        with mock.patch.object(v3, "posiciones_brazo", wraps=original) as espia:
            self.correr("--corrida", "tramo", "--only", PAR.id)
        # Un llamado por brazo, en orden cue y neutro; el cuarto argumento es el tramo usado.
        self.tramos_usados = [c.args[3] for c in espia.call_args_list]
        self.inicios = [e for e in leer_progreso(os.path.join(self.carpeta("tramo"), "progreso.jsonl"))
                        if e["evento"] == "brazo_inicio"]

    def test_igual_al_tramo_de_posiciones_brazo(self):
        self.assertEqual([e["brazo"] for e in self.inicios], ["cue", "neutro"])
        self.assertEqual(len(self.tramos_usados), 2)
        for e, tramo in zip(self.inicios, self.tramos_usados):
            self.assertEqual(e["tramo_usuario"], sorted(tramo))
            self.assertTrue(e["tramo_usuario"])

    def test_posiciones_marcadas_dentro_del_tramo(self):
        for e in self.inicios:
            tramo = set(e["tramo_usuario"])
            marcadas = [e["posiciones"][c] for c in self.MARCADAS] + e["posiciones"]["ventana"]
            for p in marcadas:
                if p is not None:
                    self.assertIn(p, tramo, f"{e['brazo']}: {p} fuera del tramo")


class TramoExplicito(unittest.TestCase):
    def test_mismo_resultado_con_y_sin_tramo(self):
        for contenido, termino in ((PAR.ejemplo_uso, PAR.termino),
                                   (PAR.ejemplo_neutro, PAR.equivalente_neutro)):
            tok = tokenizar(contenido)
            sin = v3.posiciones_brazo(tok["tokens"], tok["text"], termino)
            con = v3.posiciones_brazo(tok["tokens"], tok["text"], termino,
                                      v3.tramo_usuario(tok["tokens"]))
            self.assertEqual(sin, con)


def post_que_falla(base_url, path, payload, timeout):
    if path == "/extract":
        raise RuntimeError("falla simulada")
    return post_falso(base_url, path, payload, timeout)


class EventoError(ConServicioFalso):
    def test_error_se_escribe_y_se_relanza(self):
        with self.assertRaisesRegex(RuntimeError, "falla simulada"):
            self.correr("--corrida", "err", post=post_que_falla)
        eventos = leer_progreso(os.path.join(self.carpeta("err"), "progreso.jsonl"))
        self.assertEqual(eventos[-1]["evento"], "error")
        self.assertEqual(eventos[-1]["tipo"], "RuntimeError")
        self.assertEqual(eventos[-1]["mensaje"], "falla simulada")
        self.assertEqual([e["seq"] for e in eventos], list(range(len(eventos))))

    def test_si_falla_escribir_error_se_relanza_la_original(self):
        original = v3.Progreso.emitir

        def emitir(self, evento, **campos):
            if evento == "error":
                raise OSError("disco lleno")
            return original(self, evento, **campos)

        with mock.patch.object(v3.Progreso, "emitir", emitir):
            with self.assertRaisesRegex(RuntimeError, "falla simulada"):
                self.correr("--corrida", "err2", post=post_que_falla)


if __name__ == "__main__":
    unittest.main()
