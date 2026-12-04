"""
Pruebas de estado_tanda_v3.py (plan del PR 1b de la Parte B, v2, 5.1: E1 a E12). Independientes del
script (59.10.4): las huellas esperadas salen de hashlib, los bytes de len y el JSON esperado se arma
aqui a mano; del script solo se llaman main y escribir_estado_tanda, que son lo que se prueba (una
prueba sustituye huella_y_bytes para simular una relectura distinta, sin usarla para lo esperado).

Fixtures sinteticos: resultados.json, progreso.jsonl y consolas con bytes fijos que llevan los
marcadores de fixtures_analisis_v3 (en lugar de textos de la DB); uno de ellos no es UTF-8 ni JSON.
"""

import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import estado_tanda_v3 as et  # noqa: E402
import fixtures_analisis_v3 as fx  # noqa: E402

CORRIDA = "exp-c1-t1-2026-11-20"
PATRON_UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
MARCAS = " ".join(fx.MARCADORES).encode("utf-8")
CONTENIDO = {
    "resultados.json": b'{"pares": [{"texto": "' + MARCAS + b'"}]}\n',
    "progreso.jsonl": b'{"evento": "inicio", "texto": "' + MARCAS + b'"}\n{"evento": "fin"}\n',
    "consola-piloto-t1.txt": b"par N101 " + MARCAS + b"\nsalida=0\n",
    "marca-fin-t1.txt": b"hora_fin_t1=2026-11-20T23:50:00Z\n",
    "comprobacion-t1.txt": b"corrida=exp-c1-t1-2026-11-20\nsalida=0\n",
    "vigilancia-sesion-1.txt": b"2026-11-20T23:00:00Z libre=40 nivel=1 " + MARCAS + b"\n",
}
CONSOLAS = ("consola-piloto-t1.txt", "marca-fin-t1.txt", "comprobacion-t1.txt", "vigilancia-sesion-1.txt")


def hora_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.corrida = os.path.join(self.tmp.name, CORRIDA)
        self.registros = os.path.join(self.tmp.name, "sesion-1")
        os.mkdir(self.corrida)
        os.mkdir(self.registros)
        for nombre, datos in CONTENIDO.items():
            carpeta = self.corrida if nombre in ("resultados.json", "progreso.jsonl") else self.registros
            with open(os.path.join(carpeta, nombre), "wb") as f:
                f.write(datos)
        self.consolas = [os.path.join(self.registros, c) for c in CONSOLAS]

    def salida(self, nombre="estado-tanda-1.json", carpeta=None):
        return os.path.join(carpeta or self.registros, nombre)

    def correr(self, argv):
        """(codigo, consola) de main, con la consola revisada contra los marcadores."""
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                et.main(argv)
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        texto = consola.getvalue()
        for m in fx.MARCADORES:
            self.assertNotIn(m, texto)
        return codigo, texto

    def argv(self, salida, modo="vigilada", tanda="1", estado="completa", corrida=None, consolas=None):
        argv = ["--modo", modo, "--tanda", tanda, "--estado", estado, "--corrida", corrida or self.corrida]
        for c in (self.consolas if consolas is None else consolas):
            argv += ["--consola", c]
        return argv + ["--salida", salida]

    def esperado(self, modo="vigilada", tanda=1, estado="completa", consolas=CONSOLAS):
        def archivo(nombre):
            datos = CONTENIDO[nombre]
            return {"nombre": nombre, "sha256": hashlib.sha256(datos).hexdigest(), "bytes": len(datos)}
        return {"esquema": "estado-tanda-v1", "modo": modo, "tanda": tanda, "estado": estado, "corrida": CORRIDA,
                "archivos": {"resultados": archivo("resultados.json"), "progreso": archivo("progreso.jsonl"),
                             "consolas": [archivo(c) for c in consolas]}}

    def leer(self, ruta):
        with open(ruta, "rb") as f:
            datos = f.read()
        texto = datos.decode("utf-8")
        for m in fx.MARCADORES:
            self.assertNotIn(m, texto)
        return datos, json.loads(texto)

    def comprobar(self, ruta, antes, despues, **kw):
        datos, obj = self.leer(ruta)
        esperado = self.esperado(**kw)
        self.assertEqual(sorted(obj), sorted(list(esperado) + ["escrito_utc"]))
        self.assertEqual(sorted(obj["archivos"]), ["consolas", "progreso", "resultados"])
        for x in [obj["archivos"]["resultados"], obj["archivos"]["progreso"]] + obj["archivos"]["consolas"]:
            self.assertEqual(sorted(x), ["bytes", "nombre", "sha256"])
        self.assertRegex(obj["escrito_utc"], PATRON_UTC)
        self.assertTrue(antes <= obj["escrito_utc"] <= despues, (antes, obj["escrito_utc"], despues))
        sin_hora = {k: v for k, v in obj.items() if k != "escrito_utc"}
        self.assertEqual(sin_hora, esperado)
        return datos, obj

    def sin_salida(self, codigo, ruta):
        self.assertEqual(codigo, 2)
        self.assertFalse(os.path.exists(ruta))


class Cli(Base):
    def test_e1_vigilada_completa_cuatro_consolas(self):
        ruta = self.salida()
        antes = hora_utc()
        codigo, consola = self.correr(self.argv(ruta))
        despues = hora_utc()
        self.assertEqual(codigo, 0, consola)
        datos, _ = self.comprobar(ruta, antes, despues)
        self.assertTrue(consola.rstrip().endswith(
            f"estado-tanda 1 completa sha256={hashlib.sha256(datos).hexdigest()}"), consola)
        for nombre in ("resultados.json", "progreso.jsonl") + CONSOLAS:
            self.assertIn(f"{nombre} sha256={hashlib.sha256(CONTENIDO[nombre]).hexdigest()} "
                          f"bytes={len(CONTENIDO[nombre])}", consola)

    def test_e2_bytes_exactos(self):
        ruta = self.salida()
        codigo, consola = self.correr(self.argv(ruta, estado="revisar_servicio"))
        self.assertEqual(codigo, 0, consola)
        datos, obj = self.leer(ruta)
        esperado = self.esperado(estado="revisar_servicio")
        esperado["escrito_utc"] = obj["escrito_utc"]
        self.assertEqual(datos, (json.dumps(esperado, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
                         .encode("utf-8"))

    def test_e4_vigilada_con_sin_vigilancia(self):
        ruta = self.salida()
        self.sin_salida(self.correr(self.argv(ruta, estado="sin_vigilancia"))[0], ruta)

    def test_e5_argumentos_invalidos(self):
        casos = [{"modo": "cadena"}, {"modo": "otro"}, {"estado": "otro"}, {"tanda": "0"}, {"tanda": "x"},
                 {"tanda": "01"}, {"tanda": "-1"}]
        for kw in casos:
            with self.subTest(**kw):
                ruta = self.salida()
                self.sin_salida(self.correr(self.argv(ruta, **kw))[0], ruta)

    def test_e6_salida_existente(self):
        ruta = self.salida()
        with open(ruta, "wb") as f:
            f.write(b"previo\n")
        antes = hashlib.sha256(b"previo\n").hexdigest()
        codigo, _ = self.correr(self.argv(ruta))
        self.assertEqual(codigo, 2)
        with open(ruta, "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), antes)

    def test_e7_nombre_de_salida(self):
        for nombre, tanda in (("estado-tanda-2.json", "1"), ("estado-1.json", "1"), ("estado-tanda-01.json", "1"),
                              ("estado-tanda-1.txt", "1"), ("estado-tanda-1.json", "2")):
            with self.subTest(nombre=nombre, tanda=tanda):
                ruta = self.salida(nombre)
                self.sin_salida(self.correr(self.argv(ruta, tanda=tanda))[0], ruta)

    def test_e8_carpeta_de_la_corrida(self):
        ruta = self.salida()
        os.remove(os.path.join(self.corrida, "progreso.jsonl"))
        self.sin_salida(self.correr(self.argv(ruta))[0], ruta)
        os.mkdir(os.path.join(self.corrida, "progreso.jsonl"))               # carpeta en lugar de archivo
        self.sin_salida(self.correr(self.argv(ruta))[0], ruta)
        os.remove(os.path.join(self.corrida, "resultados.json"))
        self.sin_salida(self.correr(self.argv(ruta))[0], ruta)
        self.sin_salida(self.correr(self.argv(ruta, corrida=self.consolas[0]))[0], ruta)   # no es carpeta
        mala = os.path.join(self.tmp.name, "corrida con espacio")
        os.mkdir(mala)
        for nombre in ("resultados.json", "progreso.jsonl"):
            with open(os.path.join(mala, nombre), "wb") as f:
                f.write(CONTENIDO[nombre])
        self.sin_salida(self.correr(self.argv(ruta, corrida=mala))[0], ruta)

    def test_e9_consolas(self):
        ruta = self.salida()
        otra = os.path.join(self.tmp.name, "otra")
        os.mkdir(otra)
        with open(os.path.join(otra, CONSOLAS[0]), "wb") as f:
            f.write(b"otra consola\n")
        reservada = os.path.join(otra, "resultados.json")
        with open(reservada, "wb") as f:
            f.write(b"x\n")
        casos = {"sin_consola": [], "inexistente": [os.path.join(self.registros, "no-existe.txt")],
                 "ruta_repetida": [self.consolas[0], self.consolas[0]],
                 "nombre_repetido": [self.consolas[0], os.path.join(otra, CONSOLAS[0])],
                 "nombre_reservado": [reservada], "carpeta": [otra]}
        for caso, consolas in casos.items():
            with self.subTest(caso=caso):
                self.sin_salida(self.correr(self.argv(ruta, consolas=consolas))[0], ruta)

    def test_e10_salida_dentro_de_la_corrida(self):
        sub = os.path.join(self.corrida, "sub")
        os.mkdir(sub)
        for carpeta in (self.corrida, sub):
            with self.subTest(carpeta=os.path.basename(carpeta)):
                ruta = self.salida(carpeta=carpeta)
                self.sin_salida(self.correr(self.argv(ruta))[0], ruta)

    def test_e12_resultados_que_no_son_json(self):
        datos = b"\xff\xfe\x00 no es UTF-8 ni JSON " + MARCAS + b"\n"
        with open(os.path.join(self.corrida, "resultados.json"), "wb") as f:
            f.write(datos)
        ruta = self.salida()
        codigo, consola = self.correr(self.argv(ruta))
        self.assertEqual(codigo, 0, consola)
        _, obj = self.leer(ruta)
        self.assertEqual(obj["archivos"]["resultados"],
                         {"nombre": "resultados.json", "sha256": hashlib.sha256(datos).hexdigest(), "bytes": len(datos)})

    def test_huella_impresa_es_la_del_archivo(self):
        """Punto 4 de la PARADA B: la huella impresa es la de los bytes escritos; se compara con hashlib
        del archivo leido aqui."""
        ruta = self.salida()
        codigo, consola = self.correr(self.argv(ruta, estado="colgada"))
        self.assertEqual(codigo, 0, consola)
        m = re.fullmatch(r"estado-tanda 1 colgada sha256=([0-9a-f]{64})", consola.rstrip().splitlines()[-1])
        self.assertIsNotNone(m, consola)
        with open(ruta, "rb") as f:
            self.assertEqual(m.group(1), hashlib.sha256(f.read()).hexdigest())

    def test_relectura_distinta_da_codigo_2(self):
        """Punto 4 de la PARADA B: si la relectura de la salida no coincide con la huella de los bytes
        escritos, codigo 2 y sin linea final de huella. Se simula alterando la huella de la relectura."""
        ruta = self.salida()
        original = et.huella_y_bytes

        def alterada(r):
            h, n = original(r)
            return ("0" * 64, n) if os.path.realpath(r) == os.path.realpath(ruta) else (h, n)

        with mock.patch.object(et, "huella_y_bytes", alterada):
            codigo, consola = self.correr(self.argv(ruta))
        self.assertEqual(codigo, 2)
        self.assertIn("estado-tanda: RECHAZADO: salida: la relectura de estado-tanda-1.json no coincide", consola)
        self.assertNotIn("sha256=", consola)


class Funcion(Base):
    def test_e3_funcion_con_los_dos_modos(self):
        casos = [("vigilada", e) for e in ("completa", "revisar_servicio", "colgada")] + \
                [("cadena", e) for e in ("completa", "revisar_servicio", "colgada", "sin_vigilancia")]
        for i, (modo, estado) in enumerate(casos, start=1):
            with self.subTest(modo=modo, estado=estado):
                carpeta = os.path.join(self.tmp.name, f"f{i}")
                os.mkdir(carpeta)
                ruta = self.salida(f"estado-tanda-{i}.json", carpeta)
                antes = hora_utc()
                huella = et.escribir_estado_tanda(modo, i, estado, self.corrida, self.consolas[:2], ruta)
                despues = hora_utc()
                datos, _ = self.comprobar(ruta, antes, despues, modo=modo, tanda=i, estado=estado,
                                          consolas=CONSOLAS[:2])
                self.assertEqual(huella, hashlib.sha256(datos).hexdigest())

    def test_e4_funcion_vigilada_con_sin_vigilancia(self):
        ruta = self.salida()
        with self.assertRaises(ValueError):
            et.escribir_estado_tanda("vigilada", 1, "sin_vigilancia", self.corrida, self.consolas, ruta)
        self.assertFalse(os.path.exists(ruta))

    def test_funcion_rechaza_modo_y_tanda(self):
        ruta = self.salida()
        for modo, tanda in (("otro", 1), ("cadena", 0), ("cadena", True), ("cadena", "1")):
            with self.subTest(modo=modo, tanda=tanda):
                with self.assertRaises(ValueError):
                    et.escribir_estado_tanda(modo, tanda, "completa", self.corrida, self.consolas, ruta)
                self.assertFalse(os.path.exists(ruta))

    def test_e11_motivos_sin_marcadores(self):
        ruta = self.salida()
        for args in (("vigilada", 1, "sin_vigilancia", self.corrida, self.consolas, ruta),
                     ("vigilada", 1, "completa", self.corrida, [], ruta),
                     ("vigilada", 2, "completa", self.corrida, self.consolas, ruta)):
            with self.subTest(args=args[:3]):
                with self.assertRaises(ValueError) as cm:
                    et.escribir_estado_tanda(*args)
                for m in fx.MARCADORES:
                    self.assertNotIn(m, str(cm.exception))


if __name__ == "__main__":
    unittest.main()
