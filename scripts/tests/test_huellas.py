"""
Tests de la verificacion contra HUELLAS.sha256 (P27): lectura del archivo de huellas,
resolucion de su ruta y comparacion antes de interpretar la DB. Solo archivos temporales,
salvo data/MANIFEST.sha256, que esta versionado; ningun test lee la DB ni el HUELLAS.sha256 real.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import huellas  # noqa: E402
import piloto_m1_v3 as v3  # noqa: E402
from db_verificada import leer_db_verificada  # noqa: E402
from fixtures_db import escribir_tmp  # noqa: E402
from fixtures_v2 import db_v2, palabra_v2  # noqa: E402
from test_piloto_m1_v3_fuente import ConFuente  # noqa: E402

H_A = "a" * 64
H_B = "b" * 64


def escribir(ruta, contenido, modo="w"):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, modo, **({} if "b" in modo else {"encoding": "utf-8"})) as f:
        f.write(contenido)
    return ruta


def sha(ruta):
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = os.path.realpath(self.tmp.name)

    def huellas(self, texto, nombre="HUELLAS.sha256"):
        return escribir(os.path.join(self.dir, nombre), texto)


class LeerHuellas(ConCarpeta):
    def test_formato_sha256sum_texto_y_binario(self):
        ruta = self.huellas(f"{H_A}  sub/uno.json\n{H_B} *dos.json\n\n")
        self.assertEqual(huellas.leer_huellas(ruta, raiz=self.dir), {
            os.path.join(self.dir, "sub", "uno.json"): H_A,
            os.path.join(self.dir, "dos.json"): H_B,
        })

    def test_ruta_relativa_contra_la_raiz_y_absoluta_tal_cual(self):
        absoluta = os.path.join(self.dir, "otra", "x.json")
        ruta = self.huellas(f"{H_A}  data/y.json\n{H_B}  {absoluta}\n")
        leidas = huellas.leer_huellas(ruta, raiz=os.path.join(self.dir, "repo"))
        self.assertEqual(leidas[os.path.join(self.dir, "repo", "data", "y.json")], H_A)
        self.assertEqual(leidas[absoluta], H_B)

    def test_linea_mal_formada_aborta(self):
        for linea in (f"{H_A} uno.json", f"{H_A[:-1]}  uno.json", f"{H_A.upper()}  uno.json",
                      f"\\{H_A}  uno\\nraro.json", "texto libre"):
            with self.subTest(linea=linea), self.assertRaises(huellas.ErrorHuellas):
                huellas.leer_huellas(self.huellas(linea + "\n"), raiz=self.dir)

    def test_ruta_repetida_aborta(self):
        ruta = self.huellas(f"{H_A}  uno.json\n{H_A}  ./uno.json\n")
        with self.assertRaisesRegex(huellas.ErrorHuellas, "repetida"):
            huellas.leer_huellas(ruta, raiz=self.dir)

    def test_archivo_ausente_aborta(self):
        with self.assertRaises(huellas.ErrorHuellas):
            huellas.leer_huellas(os.path.join(self.dir, "no_existe.sha256"), raiz=self.dir)

    def test_vacio_no_lista_nada(self):
        ruta = self.huellas("")
        with self.assertRaisesRegex(huellas.ErrorHuellas, "no esta listada"):
            huellas.huella_esperada(os.path.join(self.dir, "db.json"), ruta, raiz=self.dir)


class HuellaEsperada(ConCarpeta):
    def test_no_listada_aborta_sin_abrir_la_entrada(self):
        # La entrada no existe: si se abriera, saldria FileNotFoundError y no ErrorHuellas.
        ruta = self.huellas(f"{H_A}  otra.json\n")
        with self.assertRaisesRegex(huellas.ErrorHuellas, "no esta listada"):
            huellas.huella_esperada(os.path.join(self.dir, "no_existe.json"), ruta, raiz=self.dir)

    def test_listada_por_enlace_simbolico(self):
        db = escribir(os.path.join(self.dir, "real.json"), "{}")
        os.symlink(db, os.path.join(self.dir, "enlace.json"))
        ruta = self.huellas(f"{sha(db)}  real.json\n")
        self.assertEqual(huellas.huella_esperada(os.path.join(self.dir, "enlace.json"), ruta, raiz=self.dir),
                         sha(db))


class ResolverRuta(unittest.TestCase):
    def test_por_omision_data_manifest_de_la_raiz_del_repo(self):
        # F3: la omision es data/MANIFEST.sha256 del repo (antes, ../nla-mx-notas/integridad-db/HUELLAS.sha256).
        esperada = os.path.join(huellas.RAIZ_REPO, "data", "MANIFEST.sha256")
        self.assertEqual(huellas.resolver_ruta_huellas(None, entorno={}), esperada)
        self.assertTrue(os.path.isabs(esperada))
        self.assertEqual(huellas.RAIZ_REPO,
                         os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

    def test_por_omision_no_depende_del_directorio_actual(self):
        scripts = os.path.dirname(huellas.__file__)
        codigo = ("import sys; sys.path.insert(0, sys.argv[1]); import huellas; "
                  "print(huellas.resolver_ruta_huellas(None, entorno={}))")
        entorno = {k: v for k, v in os.environ.items() if k != huellas.VARIABLE_HUELLAS}
        with tempfile.TemporaryDirectory() as tmp:
            otra = os.path.join(tmp, "otra")
            os.mkdir(otra)
            for cwd in (tmp, otra, scripts):
                with self.subTest(cwd=cwd):
                    r = subprocess.run([sys.executable, "-I", "-B", "-c", codigo, scripts], cwd=cwd, env=entorno,
                                       capture_output=True, text=True, timeout=60)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertEqual(r.stdout.strip(), huellas.RUTA_HUELLAS_POR_OMISION)

    def test_variable_de_entorno_antes_que_la_omision(self):
        self.assertEqual(huellas.resolver_ruta_huellas(None, entorno={"NLA_MX_HUELLAS": "/x/H.sha256"}),
                         "/x/H.sha256")

    def test_argumento_antes_que_la_variable(self):
        self.assertEqual(huellas.resolver_ruta_huellas("/y/H.sha256", entorno={"NLA_MX_HUELLAS": "/x/H"}),
                         "/y/H.sha256")

    def test_relativa_explicita_contra_el_directorio_actual(self):
        self.assertEqual(huellas.resolver_ruta_huellas("H.sha256", entorno={}), os.path.abspath("H.sha256"))


class ManifiestoVersionado(unittest.TestCase):
    def test_data_manifest_se_lee_como_huellas(self):
        # Copia de HUELLAS para clones sin ../nla-mx-notas (--huellas data/MANIFEST.sha256). Un
        # comentario u otra linea fuera de formato haria salir al piloto con 2. No abre la DB.
        leidas = huellas.leer_huellas(os.path.join(huellas.RAIZ_REPO, "data", "MANIFEST.sha256"))
        self.assertTrue(leidas)
        data = os.path.realpath(os.path.join(huellas.RAIZ_REPO, "data")) + os.sep
        for ruta in leidas:
            self.assertTrue(ruta.startswith(data), ruta)

    def test_la_omision_lista_la_entrega_del_9_oct(self):
        # Sin abrir la DB: la omision es el MANIFEST versionado y lista la entrega de P9 y ctrl-v3-7b.
        leidas = huellas.leer_huellas(huellas.resolver_ruta_huellas(None, entorno={}))
        entrega = os.path.join(huellas.RAIZ_REPO, "data", "entregas", "2026-10-09",
                               "pendientes_neutro_v2_limpio_v2.json")
        self.assertIn(os.path.realpath(entrega), leidas)


class LecturaConEsperada(ConCarpeta):
    def test_distinta_aborta_antes_de_decodificar(self):
        # JSON invalido: si se interpretara, saldria JSONDecodeError y no ErrorHuellas.
        db = escribir(os.path.join(self.dir, "roto.json"), b"{no es json", "wb")
        with self.assertRaisesRegex(huellas.ErrorHuellas, "distinta de la listada"):
            leer_db_verificada(db, esperada=H_A)

    def test_igual_sigue_y_decodifica_los_mismos_bytes(self):
        db = escribir(os.path.join(self.dir, "roto.json"), b"{no es json", "wb")
        with self.assertRaises(json.JSONDecodeError):
            leer_db_verificada(db, esperada=sha(db))
        ok = escribir(os.path.join(self.dir, "ok.json"), '{"a": 1}')
        self.assertEqual(leer_db_verificada(ok, esperada=sha(ok)), ({"a": 1}, {"ruta": ok, "sha256": sha(ok)}))


class PilotoConHuellas(ConFuente):
    """main() del piloto con --fuente db y la verificacion P27 real (ConFuente la desactiva
    para los tests que no son de P27; aqui se restaura)."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(v3, "resolver_ruta_huellas", huellas.resolver_ruta_huellas))
        self.enterContext(mock.patch.dict(os.environ))
        os.environ.pop(huellas.VARIABLE_HUELLAS, None)
        # Si alguna prueba cayera en la ruta por omision real, apunta a un archivo inexistente.
        self.enterContext(mock.patch.object(huellas, "RUTA_HUELLAS_POR_OMISION",
                                            os.path.join(self.tmp.name, "omision", "no_existe.sha256")))

    def huellas(self, *lineas, nombre="HUELLAS.sha256"):
        return escribir(os.path.join(self.tmp.name, "notas", nombre), "".join(f"{x}\n" for x in lineas))

    def listada(self, db=None):
        db = db or self.db
        return f"{sha(db)}  {db}"

    def aborta_p27(self, codigo, consola):
        self.assertEqual(codigo, 2)
        self.assertIn("HUELLAS.sha256 (P27)", consola)
        self.sin_servicio_ni_carpeta()

    def test_no_listada_sale_2(self):
        ruta = self.huellas(f"{H_A}  otra.json")
        self.aborta_p27(*self.correr("--fuente", "db", "--entrada", self.db, "--huellas", ruta, "--solo-carga"))

    def test_huella_distinta_sale_2(self):
        ruta = self.huellas(f"{H_A}  {self.db}")
        self.aborta_p27(*self.correr("--fuente", "db", "--entrada", self.db, "--huellas", ruta, "--solo-carga"))

    def test_huellas_ausente_sale_2(self):
        ruta = os.path.join(self.tmp.name, "no_existe.sha256")
        self.aborta_p27(*self.correr("--fuente", "db", "--entrada", self.db, "--huellas", ruta, "--corrida", "x"))

    def test_por_omision_ausente_sale_2(self):
        self.aborta_p27(*self.correr("--fuente", "db", "--entrada", self.db, "--solo-carga"))

    def test_listada_con_argumento(self):
        ruta = self.huellas(self.listada())
        codigo, consola = self.correr("--fuente", "db", "--entrada", self.db, "--huellas", ruta, "--solo-carga")
        self.assertEqual(codigo, 0)
        self.assertIn(f"huella listada y coincidente en: {ruta}", consola)
        self.assertIn("formato=v1", consola)
        self.assertIn("ambito_validacion_cruzada=todas", consola)

    def test_listada_con_variable_de_entorno(self):
        os.environ[huellas.VARIABLE_HUELLAS] = self.huellas(self.listada())
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--solo-carga")
        self.assertEqual(codigo, 0)

    def test_listada_por_omision(self):
        ruta = self.huellas(self.listada())
        with mock.patch.object(huellas, "RUTA_HUELLAS_POR_OMISION", ruta):
            codigo, consola = self.correr("--fuente", "db", "--entrada", self.db, "--solo-carga")
        self.assertEqual(codigo, 0)
        self.assertIn(ruta, consola)

    def test_corrida_registra_ruta_de_huellas(self):
        ruta = self.huellas(self.listada())
        codigo, _ = self.correr("--fuente", "db", "--entrada", self.db, "--huellas", ruta,
                                "--corrida", "h", "--only", "N001")
        self.assertEqual(codigo, 0)
        fuente = self.resultados("h")["fuente"]
        self.assertEqual((fuente["ruta_huellas"], fuente["formato_entrada"]), (ruta, "v1"))

    def test_huellas_con_interna_es_error(self):
        codigo, _ = self.correr("--huellas", self.huellas(), "--corrida", "x")
        self.assertEqual(codigo, 2)
        self.sin_servicio_ni_carpeta()

    def test_v2_only_con_id_excluido_por_estado(self):
        db = escribir_tmp(self.tmp.name, db_v2([palabra_v2(1), palabra_v2(2, estado="descartar")]), "v2.json")
        ruta = self.huellas(self.listada(db))
        codigo, consola = self.correr("--fuente", "db", "--entrada", db, "--huellas", ruta, "--solo-carga",
                                      "--only", "N002")
        self.assertIn("ids excluidos por estado en --only: N002 (descartar)", codigo)
        self.assertIn("formato=v2", consola)
        self.assertIn("excluidos_por_estado=1", consola)
        self.assertNotIn("MARCADORCUE", consola)
        self.sin_servicio_ni_carpeta()


if __name__ == "__main__":
    unittest.main()
