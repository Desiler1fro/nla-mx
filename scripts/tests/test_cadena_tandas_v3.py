"""
Pruebas del orquestador del modo cadena (cadena_tandas_v3.py; PR 2, diseno v2, seccion 6). Sin red,
sin Mac y sin modelo: reloj falso, vigilancia escrita por la prueba con el formato de 50.4, comandos
del sistema falsos (df, pmset, tmutil, lsof) y un hijo falso real (un script de Python en TMPDIR) que
hace de anclaje, de M (prompt sin salto de linea y palabra por stdin) y de piloto (resultados.json y
progreso.jsonl sinteticos de fixtures_analisis_v3, con marcadores).

Lo esperado se fija en la prueba: llamadas /explain 7 pares x 2 brazos x 8 + 2 de 8.2 = 114 (bloque G
de S1), umbral 1.5 x 200 = 300, libre_gb 336 de 329043848 kB (previa del Mac, P23), la frontera de 30 s.
"""

import calendar
import contextlib
import hashlib
import io
import json
import os
import select
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import analisis_conjunto_v3 as ac  # noqa: E402
import cadena_tandas_v3 as ct  # noqa: E402
import fixtures_analisis_v3 as fx  # noqa: E402

T0 = calendar.timegm((2026, 11, 26, 2, 0, 0, 0, 0, 0))
FECHA = "2026-11-26"
PID = 4242
SERIE, SESION = "exp-c1", "s9"
NOMBRE = "exp-c1-s9"
MOTIVO = "criterio 3.8: el perfil es solo para la corrida de controles"
IDS = {1: tuple(fx.CONJUNTO[0:6]) + ("C101",), 2: tuple(fx.CONJUNTO[6:12]) + ("C104",)}
ESPERADAS = 7 * 2 * 8 + 2
ESTIMACION_S, UMBRAL_S = 200.0, 300
PROHIBIDAS = ("score", "tokenize", "supera", "c_cue", "c_neutro", "agrupado", "umbral_tw", "pares_parada_3_6",
              "MARCADOR") + fx.MARCADORES
DF_OK = ("Filesystem 1024-blocks Used Available Capacity iused ifree %iused Mounted on\n"
         "/dev/disk3s5 971350180 600000000 329043848 65% 1 2 1% /System/Volumes/Data\n")
PMSET_AC = "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; charged; 0:00 remaining present: true\n"

FALSO = r'''
import hashlib, json, os, sys, time
esc_ruta, rol, args = sys.argv[1], sys.argv[2], sys.argv[3:]
with open(esc_ruta) as f:
    esc = json.load(f)
def arg(n):
    return args[args.index(n) + 1]
if rol == "anclaje":
    e = esc["anclaje"]
    if e.get("dormir"):
        time.sleep(3600)
    with open(arg("--salida"), "x") as f:
        f.write('{"falso": true}\n')
    print("db sha256=falsa aptos=36")
    if e.get("comparacion", True):
        print("comparacion con la tabla: OK, sin diferencias")
    if e.get("ok", True):
        print("anclaje v3 OK")
    sys.exit(e.get("salida", 0))
if rol == "medicion":
    e = esc["medicion"]
    if e.get("dormir"):
        time.sleep(3600)
    decision = dict(e["decision"])
    with open(esc["registro_m"], "a") as reg:
        for i, tam in enumerate((9, 36)):
            sys.stdout.write("llamada %d/2: n=%d 9_identicas=True\n" % (i + 1, tam))
            sys.stdout.write("pausa %d tras %d (limpio, REVISAR, ABORTAR o sin_vigilancia): " % (i + 1, tam))
            sys.stdout.flush()
            palabra = sys.stdin.readline().strip()
            reg.write(palabra + "\n")
            print("  registrado: pausa %d %s" % (i + 1, palabra))
            if palabra == "REVISAR" and i == 1:
                decision.update({"n_max": 9, "m": 0})
                break
            if palabra != "limpio":
                print("PARADA: %s tras %d" % (palabra, tam))
                sys.exit(1)
    if e.get("salida", 0):
        print("PARADA: falsa")
        sys.exit(e["salida"])
    carpeta = arg("--carpeta")
    os.makedirs(carpeta)
    datos = (json.dumps(decision, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    ruta = os.path.join(carpeta, "decision-m.json")
    with open(ruta, "xb") as f:
        f.write(datos)
    print("decision %s sha256=%s" % (ruta, hashlib.sha256(datos).hexdigest()))
    print("medicion %s OK" % arg("--nombre"))
    sys.exit(0)
if rol == "piloto":
    e = esc["piloto"][arg("--corrida")]
    print("MARCADOR_DESCRIPCION   estricto: tw c_cue=8 c_neutro=0 supera_c3=True")
    sys.stdout.flush()
    while not os.path.exists(e["liberar"]):
        time.sleep(0.005)
    if e.get("dormir"):
        time.sleep(3600)
    carpeta = os.path.join(esc["base"], arg("--corrida"))
    os.makedirs(carpeta)
    with open(os.path.join(carpeta, "resultados.json"), "w") as f:
        f.write(json.dumps(e["resultados"]))
    with open(os.path.join(carpeta, "progreso.jsonl"), "w") as f:
        f.write('{"evento": "inicio", "texto": "MARCADOR_PROMPT_CUE"}\n' + '{"evento": "fin"}\n' * e.get("fin", 1))
    for linea in e.get("consola", ["Duracion 1.0s; guardado en resultados.json"]):
        print(linea)
    sys.exit(e.get("salida", 0))
'''


def utc(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def linea_vig(t, estado="estado=OK", libre=71, nivel=1, mem=37.0, swap=824.12, pid=PID, pids=1):
    return (f"{utc(t)} nivel={nivel} libre={libre} swap_mb={swap:.2f} pids={pids} pid={pid} mem_gb={mem:.2f} "
            f"{estado} medidor=[footprint]")


def brazo():
    return {"nueve": [3, 10, 11, 12, 13, 14, 15, 16, 17],
            "nulas": [{"clase": "nula_lb", "posicion": 10}, {"clase": "nula_g3", "posicion": 3}],
            "perfil": {"posiciones": list(range(11, 31))}}


def tabla(ids):
    return {"pares_orden": list(ids),
            "pares": {i: {"control_positivo": i in ("C101", "C102"), "candidatas": [4, 5, 6, 7, 8, 9],
                          "brazos": {"cue": brazo(), "neutro": brazo()}} for i in ids}}


def decision(numeros, **cambios):
    d = {"formato": "decision-m-v3-2026-11-04", "nombre": NOMBRE, "opcion": "sin_perfil", "n_max": 36, "m": 4,
         "opcion_derivada": "C", "decision_usuario": {"opcion": "sin_perfil", "motivo": MOTIVO},
         "tandas": [[f"C{n}", list(IDS[n])] for n in numeros], "par_d2": IDS[numeros[0]][0], "perfil_b": [],
         "tiempos": {"medias_s": {"9": 100.0, "36": 370.0}},
         "estimacion": {"K": 8, "tandas": {f"C{n}": {"total_s": ESTIMACION_S} for n in numeros}}}
    d.update(cambios)
    return d


def resultados(n, **cambios):
    r = fx.serie()[n - 1]
    r.update({"llamadas_explain_esperadas": ESPERADAS, "llamadas_explain_realizadas": ESPERADAS,
              "perfil": {"invalido": None}, "duracion_s": 100.0})
    for clave, valor in cambios.items():
        if clave in ("3_6_cumple", "llamadas_identicas"):
            r["validez_v3"][clave] = valor
        elif clave == "extra":
            r["validez_v3"]["llamada_extra_8_2"] = {"estado": valor}
        elif clave == "sha256_final":
            r["fuente"]["sha256_final"] = valor
        else:
            r[clave] = valor
    return r


class EntornoPrueba(ct.Entorno):
    espera_select = 1.0

    def __init__(self, caso):
        self.caso = caso
        self.t = T0
        self.home = caso.tmp
        self.raiz = caso.clon
        self.base_salida = caso.base
        self.scripts = os.path.join(caso.tmp, "scripts-que-no-existen")
        self.vivo = True
        self.lanzados = []
        self.procesos = {}
        self.piloto = None
        self.inicio_piloto = None
        self.rol_actual = None
        self.comandos = {"df": lambda a: (0, DF_OK), "pmset": lambda a: (0, PMSET_AC),
                         "tmutil": lambda a: (0, f"[Excluded]\t{a[-1]}\n"), "lsof": lambda a: (0, f"{PID}\n")}

    def ahora(self):
        return self.t

    def avanzar(self, s):
        destino = self.t + s
        while self.t < destino:
            self.t += 1
            self.caso.al_avanzar(self.t)

    def dormir(self, s):
        self.avanzar(s)
        p = self.piloto
        if p is not None and p.poll() is None and self.caso.duracion_piloto is not None \
                and self.t - self.inicio_piloto >= self.caso.duracion_piloto:
            open(self.caso.liberar_ruta(), "a").close()
            if not self.caso.escenario_actual_duerme():
                p.wait(timeout=30)
        time.sleep(0.001)

    def esperar_lectura(self, fd, s):
        if select.select([fd], [], [], 0.02)[0]:
            return True
        self.avanzar(s)
        return False

    def ejecutar(self, args, entrada=None):
        self.caso.al_ejecutar(args)
        f = self.comandos.get(args[0])
        return f(args) if f is not None else super().ejecutar(args, entrada)

    def pid_vivo(self, pid):
        return self.vivo and pid == PID

    def lanzar(self, args, stdout, stdin=None):
        rol = {"anclaje_v3.py": "anclaje", "medicion_m_v3.py": "medicion",
               "piloto_m1_v3.py": "piloto"}[os.path.basename(args[3])]
        self.caso.args_hijos.append((rol, list(args[4:])))
        nuevos = [sys.executable, "-I", "-B", self.caso.falso, self.caso.escenario, rol, *args[4:]]
        p = subprocess.Popen(nuevos, stdout=stdout, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL if stdin is None else stdin)
        self.lanzados.append(rol)
        self.rol_actual = rol
        if rol == "medicion" and self.caso.eventos.get("falla_m") is not None:
            self.caso.eventos["falla_m"](self.caso)
        self.procesos.setdefault(rol, []).append(p)
        if rol == "piloto":
            self.piloto, self.inicio_piloto = p, self.t
            self.caso.corrida_actual = args[args.index("--corrida") + 1]
        return p


class Base(unittest.TestCase):
    """Un caso: carpeta 700 con el clon, la entrega sintetica, la tabla, la decision de S1, la
    vigilancia y el escenario de los hijos falsos."""

    def setUp(self):
        self.tmpd = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpd.cleanup)
        self.tmp = self.tmpd.name
        self.c700 = os.path.join(self.tmp, "c700")
        os.mkdir(self.c700, 0o700)
        os.chmod(self.c700, 0o700)
        self.clon = os.path.join(self.c700, "clon")
        entregas = os.path.join(self.clon, "data", "entregas", "2026-10-09")
        os.makedirs(entregas)
        self.entrada = os.path.join(entregas, "entrega.json")
        with open(self.entrada, "wb") as f:
            f.write(b"entrega sintetica de prueba")
        self.linea4 = f"{fx.ENTREGA}  data/entregas/2026-10-09/entrega.json"
        with open(os.path.join(self.clon, "data", "MANIFEST.sha256"), "w") as f:
            f.write("\n".join(["0" * 64 + "  data/a.json", "1" * 64 + "  data/b.json", "2" * 64 + "  data/c.json",
                               self.linea4, "3" * 64 + "  data/d.json"]) + "\n")
        self.huellas = os.path.join(self.c700, "linea4.sha256")
        with open(self.huellas, "w") as f:
            f.write(self.linea4 + "\n")
        self.base = os.path.join(self.clon, "experimentos", "m1", "v3")
        os.makedirs(self.base)
        self.logs = os.path.join(self.tmp, "logs")
        os.mkdir(self.logs)
        self.vig = os.path.join(self.logs, "vigilancia.txt")
        with open(self.vig, "w") as f:
            f.write("inicio medidor=footprint prueba_aborto=0\n")
            for t in range(T0 - 120, T0 + 1, 5):
                f.write(linea_vig(t) + "\n")
        self.falso = os.path.join(self.tmp, "falso_hijo.py")
        with open(self.falso, "w") as f:
            f.write(FALSO)
        self.escenario = os.path.join(self.tmp, "escenario.json")
        self.registro_m = os.path.join(self.tmp, "registro-m.txt")
        self.decision_s1 = self.escribir("decision-s1.json", {"opcion": "sin_perfil", "n_max": 36, "m": 4})
        self.frase = self.escribir("frase.txt", "frase inventada")
        self.args_hijos = []
        self.corrida_actual = None
        self.duracion_piloto = 100
        self.eventos = {}
        self.vig_activa = True
        self.tandas = (1,)

    def escribir(self, nombre, obj):
        datos = obj.encode() if isinstance(obj, str) else json.dumps(obj).encode()
        ruta = os.path.join(self.tmp, nombre)
        with open(ruta, "wb") as f:
            f.write(datos)
        return ruta, hashlib.sha256(datos).hexdigest()

    # -- linea de tiempo -------------------------------------------------------
    def agregar_vig(self, texto):
        with open(self.vig, "a") as f:
            f.write(texto + "\n")

    def al_avanzar(self, t):
        e = self.entorno
        rel = t - e.inicio_piloto if e.rol_actual == "piloto" and e.piloto.poll() is None else None
        if self.eventos.get("revisar_en_anclaje") and e.rol_actual == "anclaje" and not self.eventos.get("hecho_a"):
            self.eventos["hecho_a"] = True
            self.agregar_vig(linea_vig(t, estado="estado=REVISAR( libre=15 )", libre=15))
            return
        if rel is not None and self.eventos.get("parar_vig_en") is not None and rel >= self.eventos["parar_vig_en"]:
            self.vig_activa = False
        if not self.vig_activa or t % 5:
            return
        if rel is not None and self.eventos.get("revisar_en") is not None and rel >= self.eventos["revisar_en"]:
            self.agregar_vig(linea_vig(t, **self.eventos["revisar"]))
        elif rel is not None and self.eventos.get("abortar_en") is not None and rel >= self.eventos["abortar_en"]:
            self.agregar_vig(linea_vig(t, estado="estado=ABORTAR( libre=97<101 )"))
        else:
            self.agregar_vig(linea_vig(t))
        if rel is not None and self.eventos.get("caido_en") is not None and rel >= self.eventos["caido_en"]:
            e.vivo = False
        if rel is not None and self.eventos.get("bloquear_et") and rel >= 50:
            ruta = os.path.join(self.sesion(), "tanda-1", "estado-tanda-1.json")
            if not os.path.exists(ruta):
                open(ruta, "w").close()

    def al_ejecutar(self, args):
        """Fallas de las previas activas solo en las de las tandas (despues de lanzar M)."""
        fase = "medicion" in self.entorno.lanzados
        falla = self.eventos.get("falla_previa")
        if not fase or falla is None or self.eventos.get("falla_hecha") or args[0] != "sha256sum":
            return
        self.eventos["falla_hecha"] = True
        falla(self)

    def liberar_ruta(self):
        return os.path.join(self.tmp, f"liberar-{self.corrida_actual}")

    def escenario_actual_duerme(self):
        return self.piloto_esc.get(self.corrida_actual, {}).get("dormir", False)

    # -- correr ----------------------------------------------------------------
    def preparar(self, tandas=(1,), m_decision=None, piloto=None, anclaje=None, medicion=None, orden=None):
        """orden: pares_orden de la tabla sintetica; por omision, la concatenacion de las tandas."""
        self.tandas = tandas
        orden = [i for n in tandas for i in IDS[n]] if orden is None else list(orden)
        self.tabla = self.escribir("tabla-sesion.json", tabla(orden))
        self.piloto_esc = {}
        for n in tandas:
            corrida = f"{SERIE}-t{n}-{FECHA}"
            e = {"resultados": resultados(n), "liberar": os.path.join(self.tmp, f"liberar-{corrida}")}
            e.update((piloto or {}).get(n, {}))
            self.piloto_esc[corrida] = e
        m = {"decision": m_decision or decision(tandas)}
        m.update(medicion or {})
        with open(self.escenario, "w") as f:
            json.dump({"anclaje": anclaje or {}, "medicion": m, "piloto": self.piloto_esc, "base": self.base,
                       "registro_m": self.registro_m}, f)

    def argv(self, extra=(), quitar=(), tandas=None):
        tandas = tandas or self.tandas
        a = ["--serie", SERIE, "--sesion", SESION, "--fecha", FECHA]
        for n in tandas:
            a += ["--tanda", str(n), *IDS[n]]
        a += ["--tabla-sesion", *self.tabla, "--decision-s1", *self.decision_s1, "--frase", *self.frase,
              "--termino", "panadero", "--entrada", self.entrada, "--huellas", self.huellas,
              "--entrega-sha256", fx.ENTREGA, "--carpeta-700", self.c700, "--excluida-tm", self.c700,
              "--excluida-tm", self.logs, "--vigilancia", self.vig, "--pid-servicio", str(PID),
              "--base-url", "http://127.0.0.1:5009", "--modelo", "7b", "--dispositivo", "mps",
              "--tolerancia-prefijo", "1e-05", "--disco-min-gb", "20"]
        for q in quitar:
            i = a.index(q)
            del a[i:i + 2]
        return a + list(extra)

    def correr(self, argv=None, entorno=None):
        self.entorno = entorno or EntornoPrueba(self)
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(salida):
            try:
                codigo = ct.orquestar(self.argv() if argv is None else argv, self.entorno)
            except SystemExit as e:
                codigo = e.code
        self.salida = salida.getvalue()
        return codigo

    def sesion(self):
        return os.path.join(self.c700, f"sesion-{SESION}-{FECHA}")

    def bitacora(self):
        with open(os.path.join(self.sesion(), "estado-cadena.txt"), encoding="utf-8") as f:
            return f.read()

    def leer(self, *partes):
        with open(os.path.join(self.sesion(), *partes), encoding="utf-8") as f:
            return f.read()

    def estado_tanda(self, n):
        ruta = os.path.join(self.sesion(), f"tanda-{n}", f"estado-tanda-{n}.json")
        if not os.path.exists(ruta):
            return None
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)

    def comprobar_ciego(self):
        """63.10.1 y E2: la salida es la bitacora y nada de lo que escribe el orquestador trae marcadores,
        conteos de /score o /tokenize ni claves de deteccion."""
        textos = [(self.salida, True)]
        if os.path.isdir(self.sesion()):
            self.assertEqual(self.salida, self.bitacora())
            for raiz, _, archivos in os.walk(self.sesion()):
                for a in archivos:
                    if a.startswith(("comprobacion-", "marca-", "vigilancia-", "consola-medicion-", "estado-cadena")):
                        with open(os.path.join(raiz, a), encoding="utf-8") as f:
                            # la consola de M es la de M: imprime la ruta de su decision (medicion_m_v3)
                            textos.append((f.read(), not a.startswith("consola-medicion-")))
        for texto, sin_rutas in textos:
            for p in PROHIBIDAS:
                self.assertNotIn(p, texto)
            if sin_rutas:
                self.assertNotIn(self.tmp, texto)

    def analizar(self, tandas, acepta=()):
        argv = []
        for n in tandas:
            r = os.path.join(self.base, f"{SERIE}-t{n}-{FECHA}", "resultados.json")
            e = os.path.join(self.sesion(), f"tanda-{n}", f"estado-tanda-{n}.json")
            argv += ["--resultados", r, ct.sha256_archivo(r), "--estado-tanda", e, ct.sha256_archivo(e)]
        salida = os.path.join(self.tmp, f"analisis-{len(os.listdir(self.tmp))}.json")
        argv += ["--conjunto", *fx.CONJUNTO, "--centinelas", *fx.CENTINELAS, "--k", "8", "--tandas-declaradas", "5",
                 "--entrega-sha256", fx.ENTREGA, "--salida", salida]
        for n in acepta:
            argv += ["--acepta-tanda", str(n), "decision documentada de prueba"]
        consola = io.StringIO()
        with contextlib.redirect_stdout(consola), contextlib.redirect_stderr(consola):
            try:
                ac.main(argv)
                codigo = 0
            except SystemExit as e:
                codigo = e.code
        return codigo, consola.getvalue()


# ---------------------------------------------------------------------------
# Reglas puras
# ---------------------------------------------------------------------------
class Reglas(unittest.TestCase):
    def lineas(self, tiempos, **kw):
        return [ct.parsear_linea(linea_vig(t, **kw)) for t in tiempos]

    def test_parsear_linea(self):
        x = ct.parsear_linea(linea_vig(T0))
        self.assertEqual(x["t"], T0)
        self.assertEqual(x["campos"]["pid"], str(PID))
        self.assertFalse(x["abortar"] or x["revisar"])
        self.assertIsNone(ct.parsear_linea("inicio medidor=footprint")["t"])
        for texto in ("ABORTO kill 4242", "ABORTAR sin kill", linea_vig(T0, estado="estado=ABORTAR( libre=97<101 )")):
            self.assertTrue(ct.parsear_linea(texto)["abortar"])

    def test_hueco_frontera_30(self):
        lineas = self.lineas([T0, T0 + 5])
        self.assertEqual(ct.hueco_maximo(lineas, T0, T0 + 5 + 29), 29)
        self.assertEqual(ct.hueco_maximo(lineas, T0, T0 + 5 + 30), 30)
        self.assertEqual(ct.hueco_maximo(self.lineas([T0, T0 + 30, T0 + 35]), T0, T0 + 36), 30)
        self.assertEqual(ct.hueco_maximo(self.lineas([T0 - 3]), T0, T0 + 26), 29)

    def test_palabra_pausa(self):
        normal = self.lineas(range(T0, T0 + 101, 5))
        self.assertEqual(ct.palabra_pausa(normal, T0, T0 + 100), "limpio")
        self.assertEqual(ct.palabra_pausa(normal, T0, T0 + 129), "limpio")
        self.assertEqual(ct.palabra_pausa(normal, T0, T0 + 130), "sin_vigilancia")
        rev = normal + [ct.parsear_linea(linea_vig(T0 + 102, estado="estado=REVISAR( libre=15 )"))]
        self.assertEqual(ct.palabra_pausa(rev, T0, T0 + 103), "REVISAR")
        self.assertEqual(ct.palabra_pausa(rev, T0 + 102, T0 + 103), "limpio")       # fuera de la ventana
        ab = rev + [ct.parsear_linea("ABORTO kill 4242")]
        self.assertEqual(ct.palabra_pausa(ab, T0, T0 + 200), "ABORTAR")              # gana el peor
        self.assertEqual(ct.palabra_pausa(rev, T0, T0 + 200), "sin_vigilancia")

    def test_criterios_revisar(self):
        casos = [({"libre": 19}, ["libre"]), ({"libre": 20}, []), ({"nivel": 2}, ["nivel"]), ({"nivel": 1}, []),
                 ({"mem": 52.01}, ["memoria"]), ({"mem": 52.0}, []), ({"swap": 824.13}, ["swap"]),
                 ({"swap": 824.12}, [])]
        for kw, esperado in casos:
            with self.subTest(kw=kw):
                self.assertEqual(ct.criterios_revisar(ct.parsear_linea(linea_vig(T0, **kw)), 824.12), esperado)

    def test_swap_referencia(self):
        lineas = self.lineas([T0], swap=10.0) + self.lineas([T0 + 5], swap=20.0) + self.lineas([T0 + 10], swap=99.0)
        self.assertEqual(ct.swap_referencia(lineas, T0 + 5), 20.0)
        self.assertIsNone(ct.swap_referencia(lineas, T0 - 1))

    def test_umbral_y_colgada(self):
        self.assertEqual(ct.umbral_colgada(200), 300)
        self.assertEqual(ct.umbral_colgada(200.4), 301)
        self.assertFalse(ct.es_colgada(300, 300))
        self.assertTrue(ct.es_colgada(301, 300))

    def test_libre_gb(self):
        self.assertEqual(ct.libre_gb(DF_OK), 336)
        self.assertEqual(ct.libre_gb(DF_OK.replace("329043848", "19531250")), 20)
        self.assertEqual(ct.libre_gb(DF_OK.replace("329043848", "19531249")), 19)
        self.assertIsNone(ct.libre_gb("otra cosa\n"))

    def test_corriente_y_time_machine_fail_closed(self):
        self.assertEqual(ct.corriente(0, PMSET_AC), "OK")
        self.assertEqual(ct.corriente(0, "Now drawing from 'Battery Power'\n"), "bateria")
        self.assertEqual(ct.corriente(0, "Ahora con 'AC Power'\n"), "formato_desconocido")
        self.assertEqual(ct.corriente(1, PMSET_AC), "formato_desconocido")
        self.assertEqual(ct.corriente(None, ""), "formato_desconocido")
        self.assertEqual(ct.excluida(0, "[Excluded]\t/x\n"), "OK")
        self.assertEqual(ct.excluida(0, "[Included]\t/x\n"), "incluida")
        self.assertEqual(ct.excluida(0, "Excluded /x\n"), "formato_desconocido")
        self.assertEqual(ct.excluida(1, "[Excluded]\t/x\n"), "formato_desconocido")

    def test_estado_por_prioridad(self):
        self.assertEqual(ct.estado_tanda({}), "completa")
        self.assertEqual(ct.estado_tanda({"colgada": 1, "revisar_servicio": 2}), "revisar_servicio")
        self.assertEqual(ct.estado_tanda({"colgada": 1, "revisar_servicio": 2, "sin_vigilancia": 3}), "sin_vigilancia")
        self.assertEqual(ct.estado_tanda({"colgada": 1}), "colgada")


# ---------------------------------------------------------------------------
# Caminos felices
# ---------------------------------------------------------------------------
class Felices(Base):
    def test_una_tanda(self):
        self.preparar((1,))
        self.assertEqual(self.correr(), 0, self.salida)
        b = self.bitacora()
        self.assertIn(f"m tanda=1 esperadas={ESPERADAS} estimacion_s=200 umbral_colgada_s={UMBRAL_S}", b)
        self.assertIn("previas sesion P1=OK P2=OK(libre_gb=336,minimo_gb=20) P3=OK P4=OK P5=OK", b)
        self.assertIn("tanda=1 fin salida=0 base=OK", b)
        self.assertTrue(b.rstrip().endswith(f"cadena {NOMBRE} OK"))
        with open(self.registro_m) as f:
            self.assertEqual(f.read().split(), ["limpio", "limpio"])
        e = self.estado_tanda(1)
        self.assertEqual((e["modo"], e["tanda"], e["estado"], e["corrida"]), ("cadena", 1, "completa", f"{SERIE}-t1-{FECHA}"))
        self.assertEqual([c["nombre"] for c in e["archivos"]["consolas"]],
                         [f"consola-{SERIE}-t1-{FECHA}.txt", "marca-t1.txt", "comprobacion-t1.txt", "vigilancia-t1.txt"])
        r = os.path.join(self.base, f"{SERIE}-t1-{FECHA}", "resultados.json")
        self.assertEqual(e["archivos"]["resultados"]["sha256"], ct.sha256_archivo(r))
        self.assertIn(f"esperadas_orquestador={ESPERADAS}", self.leer("tanda-1", "comprobacion-t1.txt"))
        self.assertEqual(self.leer("tanda-1", "marca-t1.txt").splitlines()[-1], f"corrida t1 {NOMBRE} OK")
        consola_m = self.leer(f"consola-medicion-{SESION}.txt")
        self.assertIn("pausa 1 tras 9 (limpio, REVISAR, ABORTAR o sin_vigilancia):   registrado: pausa 1 limpio", consola_m)
        self.comprobar_ciego()
        codigo, consola = self.analizar([1])
        self.assertEqual(codigo, 0, consola)

    def test_dos_tandas(self):
        self.preparar((1, 2))
        self.assertEqual(self.correr(), 0, self.salida)
        b = self.bitacora()
        for n in (1, 2):
            self.assertIn(f"previas tanda={n} P1=OK", b)
            self.assertEqual(self.estado_tanda(n)["estado"], "completa")
        self.assertEqual(self.entorno.lanzados, ["anclaje", "medicion", "piloto", "piloto"])
        piloto2 = [a for r, a in self.args_hijos if r == "piloto"][1]
        self.assertEqual(piloto2[piloto2.index("--llamada-extra-9") + 1], IDS[2][0])
        m = [a for r, a in self.args_hijos if r == "medicion"][0]
        for esperado in (["--tamanos", "9", "36"], ["--repeticiones", "1"], ["--k", "8"], ["--m", "4"],
                         ["--tanda", "C1", *IDS[1]], ["--tanda", "C2", *IDS[2]], ["--par-d2", IDS[1][0]]):
            self.assertTrue(any(m[i:i + len(esperado)] == esperado for i in range(len(m))), esperado)
        self.comprobar_ciego()
        codigo, consola = self.analizar([1, 2])
        self.assertEqual(codigo, 0, consola)


# ---------------------------------------------------------------------------
# Durante la tanda (tabla 3.1 del diseno)
# ---------------------------------------------------------------------------
class DuranteLaTanda(Base):
    def sin_tanda_2(self):
        self.assertIsNone(self.estado_tanda(2))
        self.assertEqual(self.entorno.lanzados.count("piloto"), 1)
        self.assertIn("tanda=2 no_lanzada motivo=cadena_detenida", self.bitacora())

    def test_sin_vigilancia(self):
        self.preparar((1, 2))
        self.eventos = {"parar_vig_en": 10}
        self.assertEqual(self.correr(), 1)
        self.assertIn("tanda=1 aviso=sin_vigilancia", self.bitacora())
        self.assertEqual(self.estado_tanda(1)["estado"], "sin_vigilancia")
        self.sin_tanda_2()
        self.comprobar_ciego()
        codigo, consola = self.analizar([1])
        self.assertEqual(codigo, 2)
        self.assertIn("NEGATIVA N24", consola)
        self.assertEqual(self.analizar([1], acepta=[1])[0], 0)

    def test_colgada_no_se_corta(self):
        self.preparar((1, 2))
        self.duracion_piloto = 400
        self.assertEqual(self.correr(), 1)
        self.assertIn("tanda=1 aviso=colgada", self.bitacora())
        self.assertEqual(self.estado_tanda(1)["estado"], "colgada")
        self.assertEqual(self.entorno.procesos["piloto"][0].returncode, 0)       # termino solo
        self.sin_tanda_2()
        self.comprobar_ciego()
        self.assertEqual(self.analizar([1])[0], 2)
        self.assertEqual(self.analizar([1], acepta=[1])[0], 0)

    def test_revisar_de_servicio(self):
        for kw, criterio in (({"libre": 15}, "libre"), ({"nivel": 2}, "nivel"), ({"mem": 53.0}, "memoria"),
                             ({"swap": 900.0}, "swap")):
            with self.subTest(criterio=criterio):
                self.setUp()
                self.preparar((1, 2))
                self.eventos = {"revisar_en": 20, "revisar": kw}
                self.assertEqual(self.correr(), 1)
                b = self.bitacora()
                self.assertIn(f"tanda=1 aviso=revisar_servicio criterio={criterio}", b)
                self.assertIn("tanda=1 marcada_para_parte_c motivo=revisar_servicio", b)
                self.assertEqual(self.estado_tanda(1)["estado"], "revisar_servicio")
                self.sin_tanda_2()
                self.comprobar_ciego()

    def cortada(self, eventos, aviso):
        self.preparar((1, 2), piloto={1: {"dormir": True}})
        self.duracion_piloto = None
        self.eventos = eventos
        self.assertEqual(self.correr(), 1)
        self.assertIn(f"tanda=1 aviso={aviso}", self.bitacora())
        self.assertNotEqual(self.entorno.procesos["piloto"][0].returncode, 0)    # terminado por el orquestador
        self.assertIsNone(self.estado_tanda(1))
        self.assertIn(f"corrida t1 {NOMBRE}: PARADA: {aviso}", self.leer("tanda-1", "marca-t1.txt"))
        self.sin_tanda_2()
        self.comprobar_ciego()

    def test_abortar_termina_el_piloto(self):
        self.cortada({"abortar_en": 20}, "abortar")

    def test_servicio_caido_termina_el_piloto(self):
        self.cortada({"caido_en": 20}, "servicio_caido")

    def test_salida_del_piloto_distinta_de_0(self):
        self.preparar((1, 2), piloto={1: {"salida": 1}})
        self.assertEqual(self.correr(), 1)
        self.assertIsNone(self.estado_tanda(1))
        self.assertIn("tanda=1 fin salida=1 base=FALLA", self.bitacora())
        self.sin_tanda_2()

    def test_base_en_falla(self):
        casos = {"sin_fin": {"fin": 0}, "abortado": {"consola": ["Abortado: algo", "Duracion 1.0s"]},
                 "dos_duracion": {"consola": ["Duracion 1.0s", "Duracion 2.0s"]},
                 "esperadas": {"resultados": resultados(1, llamadas_explain_esperadas=ESPERADAS - 1)}}
        for nombre, esc in casos.items():
            with self.subTest(caso=nombre):
                self.setUp()
                self.preparar((1, 2), piloto={1: esc})
                self.assertEqual(self.correr(), 1)
                self.assertIsNone(self.estado_tanda(1))
                self.assertIn("base=FALLA", self.bitacora())
                self.sin_tanda_2()
                self.comprobar_ciego()

    def test_parada_3_6_la_cadena_sigue(self):
        self.preparar((1, 2), piloto={1: {"resultados": resultados(1, **{"3_6_cumple": False,
                                                                         "llamadas_explain_realizadas": 98})}})
        self.assertEqual(self.correr(), 1)
        self.assertIsNotNone(self.estado_tanda(1))
        self.assertEqual(self.estado_tanda(2)["estado"], "completa")
        self.assertIn("3_6=FALLA", self.leer("tanda-1", "marca-t1.txt"))
        self.assertTrue(self.bitacora().rstrip().endswith("PARADA: tanda=1 3_6=FALLA"))
        self.comprobar_ciego()

    def test_validez_que_detiene_la_cadena(self):
        casos = {"extra_8_2": {"extra": "falla"}, "llamadas_identicas": {"llamadas_identicas": False},
                 "llamadas_explain": {"llamadas_explain_realizadas": ESPERADAS - 2},
                 "huella_cambiada": {"huella_cambiada": True}, "fuente": {"sha256_final": "f" * 64}}
        for campo, cambio in casos.items():
            with self.subTest(campo=campo):
                self.setUp()
                self.preparar((1, 2), piloto={1: {"resultados": resultados(1, **cambio)}})
                self.assertEqual(self.correr(), 1)
                self.assertIsNotNone(self.estado_tanda(1))
                self.assertIn(f"{campo}=FALLA", self.leer("tanda-1", "marca-t1.txt"))
                self.sin_tanda_2()
                self.comprobar_ciego()

    def test_varias_condiciones(self):
        self.preparar((1, 2))
        self.duracion_piloto = 400
        self.eventos = {"parar_vig_en": 10}
        self.assertEqual(self.correr(), 1)
        self.assertEqual(self.estado_tanda(1)["estado"], "sin_vigilancia")
        self.assertIn("condiciones=colgada,sin_vigilancia", self.leer("tanda-1", "comprobacion-t1.txt"))

    def test_estado_tanda_que_no_se_puede_escribir(self):
        self.preparar((1, 2))
        self.eventos = {"bloquear_et": True}
        self.assertEqual(self.correr(), 1)
        self.assertIn("estado_tanda=FALLA", self.bitacora())
        self.sin_tanda_2()

    def test_senal_termina_el_piloto(self):
        caso = self

        class ConSenal(EntornoPrueba):
            def dormir(self, s):
                if self.piloto is not None and self.t - self.inicio_piloto >= 20 and not getattr(self, "hecha", 0):
                    self.hecha = 1
                    raise ct.Terminado()
                super().dormir(s)

        self.preparar((1,), piloto={1: {"dormir": True}})
        self.duracion_piloto = None
        self.assertEqual(self.correr(entorno=ConSenal(caso)), 1)
        b = self.bitacora()
        self.assertIn("terminado_por_senal", b)
        self.assertIn("subproceso_terminado", b)
        self.assertIsNotNone(self.entorno.procesos["piloto"][0].poll())


# ---------------------------------------------------------------------------
# Comprobaciones previas (P1 a P8): la tanda no se lanza y no queda nada salvo la linea
# ---------------------------------------------------------------------------
def _poner(**comandos):
    def f(caso):
        caso.entorno.comandos.update(comandos)
    return f


def _vig_vieja(caso):
    caso.entorno.t += 40


def _vig_pid(caso):
    caso.agregar_vig(linea_vig(caso.entorno.t, pid=999))


def _huellas_otras(caso):
    with open(caso.huellas, "w") as f:
        f.write("e" * 64 + "  data/entregas/2026-10-09/entrega.json\n")


def _sin_pid(caso):
    caso.entorno.vivo = False


def _abortar(caso):
    caso.agregar_vig("ABORTO kill 4242")


def _revisar(caso):
    caso.entorno.t += 5                                       # estrictamente despues del fin de M o de la tanda
    caso.agregar_vig(linea_vig(caso.entorno.t, libre=15))


def _una_incluida(caso):
    caso.entorno.comandos["tmutil"] = lambda a: (0, f"[{'Included' if a[-1] == caso.logs else 'Excluded'}]\t{a[-1]}\n")


class Previas(Base):
    # La falla se activa en las previas de la tanda 1 (primer comando tras M); la del archivo de
    # HUELLAS, al lanzar M, porque P1 lee el archivo antes de llamar a sha256sum.
    POR_ARCHIVO = (_huellas_otras,)
    CASOS = {
        "P1 huellas distintas de la linea 4": (_huellas_otras, "P1=FALLA(distinta_de_la_linea_4_del_manifest)"),
        "P1 sha256sum": (_poner(sha256sum=lambda a: (1, "x: FAILED\n")), "P1=FALLA(sha256sum)"),
        "P2 disco bajo el minimo": (_poner(df=lambda a: (0, DF_OK.replace("329043848", "19531249"))),
                                    "P2=FALLA(libre_gb=19,minimo_gb=20)"),
        "P2 df desconocido": (_poner(df=lambda a: (0, "nada\n")), "P2=FALLA(formato_desconocido)"),
        "P3 bateria": (_poner(pmset=lambda a: (0, "Now drawing from 'Battery Power'\n")), "P3=FALLA(bateria)"),
        "P3 formato desconocido": (_poner(pmset=lambda a: (0, "otra salida\n")), "P3=FALLA(formato_desconocido)"),
        "P3 salida distinta de 0": (_poner(pmset=lambda a: (1, PMSET_AC)), "P3=FALLA(formato_desconocido)"),
        "P4 incluida": (_poner(tmutil=lambda a: (0, f"[Included]\t{a[-1]}\n")),
                        "P4=FALLA(ruta1:incluida,ruta2:incluida)"),
        "P4 formato desconocido": (_poner(tmutil=lambda a: (0, "no se\n")),
                                   "P4=FALLA(ruta1:formato_desconocido,ruta2:formato_desconocido)"),
        "P4 salida distinta de 0": (_poner(tmutil=lambda a: (1, "")),
                                    "P4=FALLA(ruta1:formato_desconocido,ruta2:formato_desconocido)"),
        "P4 una de dos": (_una_incluida, "P4=FALLA(ruta2:incluida)"),
        "P5 pid muerto": (_sin_pid, "P5=FALLA(pid_no_existe)"),
        "P5 lsof con otro pid": (_poner(lsof=lambda a: (0, "999\n")), "P5=FALLA(lsof_distinto)"),
        "P6 vigilancia vieja": (_vig_vieja, "P6=FALLA(edad_s="),
        "P6 pid distinto": (_vig_pid, "P6=FALLA(pid_distinto"),
        "P7 abortar": (_abortar, "P7=FALLA(abortar)"),
        "P8 revisar de servicio": (_revisar, "P8=FALLA(revisar_de_servicio)"),
    }

    def test_cada_previa(self):
        for nombre, (falla, texto) in self.CASOS.items():
            with self.subTest(previa=nombre):
                self.setUp()
                self.preparar((1, 2))
                self.eventos = {"falla_m" if falla in self.POR_ARCHIVO else "falla_previa": falla}
                self.assertEqual(self.correr(), 1, self.salida)
                b = self.bitacora()
                self.assertIn(texto, b)
                self.assertIn("tanda=1 no_lanzada motivo=", b)
                self.assertIn("tanda=2 no_lanzada motivo=cadena_detenida", b)
                self.assertNotIn("piloto", self.entorno.lanzados)
                self.assertFalse(os.path.exists(os.path.join(self.sesion(), "tanda-1")))
                self.assertEqual(os.listdir(self.base), [])
                self.comprobar_ciego()

    def test_entre_tandas(self):
        self.preparar((1, 2))
        self.assertEqual(self.correr(), 0)                     # referencia: sin la falla, las dos corren
        self.setUp()
        self.preparar((1, 2))
        calls = {"n": 0}

        def al_ejecutar(args, _orig=self.al_ejecutar):
            if args[0] == "sha256sum":
                calls["n"] += 1
                if calls["n"] == 3:                            # previas de la tanda 2
                    _revisar(self)
        self.al_ejecutar = al_ejecutar
        self.assertEqual(self.correr(), 1)
        self.assertEqual(self.estado_tanda(1)["estado"], "completa")
        self.assertIn("previas tanda=2 ", self.bitacora())
        self.assertIn("P8=FALLA(revisar_de_servicio)", self.bitacora())
        self.assertIsNone(self.estado_tanda(2))

    def test_revisar_en_el_anclaje_impide_la_tanda_1(self):
        self.preparar((1,))
        self.eventos = {"revisar_en_anclaje": True}
        self.assertEqual(self.correr(), 1)
        self.assertIn("P8=FALLA(revisar_en_anclaje", self.bitacora())
        self.assertNotIn("piloto", self.entorno.lanzados)

    def test_previa_de_la_sesion(self):
        self.preparar((1,))
        self.entorno = EntornoPrueba(self)
        self.entorno.comandos["pmset"] = lambda a: (0, "Now drawing from 'Battery Power'\n")
        self.assertEqual(self.correr(entorno=self.entorno), 1)
        self.assertIn("previas sesion", self.bitacora())
        self.assertEqual(self.entorno.lanzados, [])


# ---------------------------------------------------------------------------
# Anclaje y M corta
# ---------------------------------------------------------------------------
class AnclajeYM(Base):
    def test_anclaje_distinto(self):
        for esc in ({"salida": 1, "ok": False}, {"comparacion": False}):
            with self.subTest(esc=esc):
                self.setUp()
                self.preparar((1,), anclaje=esc)
                self.assertEqual(self.correr(), 1)
                self.assertIn("anclaje: la sesion no corre", self.bitacora())
                self.assertEqual(self.entorno.lanzados, ["anclaje"])

    def test_limite_del_anclaje(self):
        self.preparar((1,), anclaje={"dormir": True})
        self.assertEqual(self.correr(), 1)
        self.assertIn("limite_excedido=si", self.bitacora())
        self.assertIsNotNone(self.entorno.procesos["anclaje"][0].poll())
        self.assertEqual(self.entorno.lanzados, ["anclaje"])
        self.assertGreater(self.entorno.t - T0, 600)

    def test_limite_de_m(self):
        self.preparar((1,), medicion={"dormir": True})
        entorno = EntornoPrueba(self)
        entorno.espera_select = 100.0
        self.assertEqual(self.correr(entorno=entorno), 1)
        self.assertIn("motivo=limite_excedido", self.bitacora())
        self.assertIsNotNone(self.entorno.procesos["medicion"][0].poll())
        self.assertNotIn("piloto", self.entorno.lanzados)

    def test_m_con_parada(self):
        self.preparar((1,), medicion={"salida": 1})
        self.assertEqual(self.correr(), 1)
        self.assertIn("M corta: la sesion no sigue", self.bitacora())
        self.assertNotIn("piloto", self.entorno.lanzados)

    def test_m_distinta_de_s1(self):
        for d, campos in ((decision((1,), m=3), "m"), (decision((1,), m=0, n_max=9), "m,n_max")):
            with self.subTest(campos=campos):
                self.setUp()
                self.preparar((1,), m_decision=d)
                self.assertEqual(self.correr(), 1)
                self.assertIn(f"motivo=decision_distinta:{campos}", self.bitacora())
                self.assertNotIn("piloto", self.entorno.lanzados)

    def tras_la_pausa_1(self, linea):
        """Entorno que agrega una linea a la vigilancia en cuanto la bitacora registra la pausa 1."""
        caso = self

        class TrasPausa1(EntornoPrueba):
            def esperar_lectura(self, fd, s):
                if not getattr(self, "hecho", False) and os.path.isdir(caso.sesion()) \
                        and "m pausa=1 " in caso.bitacora():
                    self.hecho = True
                    self.t += 1
                    caso.agregar_vig(linea(int(self.t)))
                return super().esperar_lectura(fd, s)
        return TrasPausa1(self)

    def test_revisar_tras_36_da_m_0_y_para(self):
        self.preparar((1,))
        e = self.tras_la_pausa_1(lambda t: linea_vig(t, estado="estado=REVISAR( libre=15 )", libre=15))
        self.assertEqual(self.correr(entorno=e), 1)
        b = self.bitacora()
        self.assertIn("m pausa=1 tras=9 palabra=limpio", b)
        self.assertIn("m pausa=2 tras=36 palabra=REVISAR", b)
        self.assertIn("motivo=decision_distinta:m,n_max", b)               # B2-P5: m 0 frente a la 4 de S1
        self.assertNotIn("piloto", self.entorno.lanzados)

    def test_abortar_en_una_pausa(self):
        self.preparar((1,))
        self.assertEqual(self.correr(entorno=self.tras_la_pausa_1(lambda t: "ABORTO kill 4242")), 1)
        b = self.bitacora()
        self.assertIn("m pausa=2 tras=36 palabra=ABORTAR", b)
        self.assertIn("M corta: la sesion no sigue", b)
        self.assertNotIn("piloto", self.entorno.lanzados)

    def test_sin_vigilancia_en_una_pausa(self):
        self.preparar((1,))
        caso = self

        class Parada(EntornoPrueba):
            def esperar_lectura(self, fd, s):
                if not getattr(self, "hecho", False) and os.path.isdir(caso.sesion()) \
                        and "m pausa=1 " in caso.bitacora():
                    self.hecho = True
                    caso.vig_activa = False
                    self.t += 40                                 # 40 s sin lineas antes de la pausa 2
                return super().esperar_lectura(fd, s)

        self.assertEqual(self.correr(entorno=Parada(self)), 1)
        self.assertIn("m pausa=2 tras=36 palabra=sin_vigilancia", self.bitacora())

    def test_abortar_previo_a_la_sesion(self):
        self.preparar((1,))
        with open(self.vig, "a") as f:
            f.write("ABORTAR sin kill\n")
        self.assertEqual(self.correr(), 1)                     # P7 en las previas de la sesion
        self.assertIn("P7=FALLA(abortar)", self.bitacora())
        self.assertEqual(self.entorno.lanzados, [])

    def test_decision_distinta(self):
        casos = {"nombre": {"nombre": "otra"}, "tandas": {"tandas": [["C1", ["N101"]]]}, "par_d2": {"par_d2": "N102"},
                 "opcion": {"decision_usuario": {"opcion": "C", "motivo": MOTIVO}},
                 "motivo": {"decision_usuario": {"opcion": "sin_perfil", "motivo": "otro"}},
                 "opcion_derivada": {"opcion_derivada": "A"},
                 "K": {"estimacion": {"K": 5, "tandas": {"C1": {"total_s": 200.0}}}}}
        for campo, cambio in casos.items():
            with self.subTest(campo=campo):
                self.setUp()
                self.preparar((1,), m_decision=decision((1,), **cambio))
                self.assertEqual(self.correr(), 1)
                self.assertIn(f"decision_distinta:{campo}", self.bitacora())


# ---------------------------------------------------------------------------
# Argumentos (codigo 2, sin carpeta de la sesion)
# ---------------------------------------------------------------------------
class Argumentos(Base):
    def test_rechazos(self):
        self.preparar((1, 2))
        base = self.argv()
        una = self.argv(tandas=(1,))
        i = una.index("--tabla-sesion")
        casos = {
            "tres tandas": base + ["--tanda", "3", "N120"],
            "no consecutivas": una[:i] + ["--tanda", "3", *IDS[2]] + una[i:],
            "ids distintos de la tabla": self.argv(tandas=(1,)),
            "sufijo con dos tandas": base + ["--sufijo", "r2"],
            "fecha distinta": [x if x != FECHA else "2026-11-25" for x in base],
            "ensayo con 7b": base + ["--ensayo"],
            "sin excluida-tm": [x for i, x in enumerate(base) if x != "--excluida-tm" and
                                base[i - 1] != "--excluida-tm"],
            "tolerancia 1e-02": [x if x != "1e-05" else "1e-02" for x in base],
            "huella de la tabla": [x if x != self.tabla[1] else "a" * 64 for x in base],
        }
        for nombre, argv in casos.items():
            with self.subTest(caso=nombre):
                self.assertEqual(self.correr(argv), 2)
                self.assertFalse(os.path.exists(self.sesion()))

    def test_carpeta_700_y_sesion_existente(self):
        self.preparar((1,))
        os.chmod(self.c700, 0o755)
        self.assertEqual(self.correr(), 2)
        os.chmod(self.c700, 0o700)
        os.mkdir(self.sesion())
        self.assertEqual(self.correr(), 2)


# ---------------------------------------------------------------------------
# --tanda frente a pares_orden por conjunto, no por orden (PR 3)
# ---------------------------------------------------------------------------
# pares_orden de las tres tablas de sesion fijadas (0.0.21, 4.3), solo ids, copiados de
# tablas-sesion/anclaje-1.5b-<tabla>-main-391ddc0.json (huella completa de cada archivo):
PARES_ORDEN_REALES = {
    # anclaje-1.5b-ensayo-main-391ddc0.json, efdd9ed3fc7ddc62aaf50c2e8da7f2c46cd83571b651a7c0d125ccacac84db5d
    "ensayo": "N108 N113 C101 C104".split(),
    # anclaje-1.5b-sesion-T2+T3-main-391ddc0.json, fbc990add15ff23f8ab27121a2ca30796abdeb3e55d6e618f58d8abcb30c03c2
    "T2+T3": "N102 N103 R101 N104 N105 N107 N109 N111 N115 N118 N127 N128 C102 C104".split(),
    # anclaje-1.5b-sesion-T4+T5-main-391ddc0.json, 1ca410ee79be70270b592fc531986ea4f26d4f712d7d6671c4ff00b251e4747a
    "T4+T5": "N101 N106 N110 N112 N116 N120 N121 N122 N123 N125 N126 C101 C104".split(),
}
# Argumentos de --tanda de bloques-cadena-v4.md (e410cc96afa5e75b668e8b25d9fd8bd7993b2866d16a1805c6b5f82095276f3f):
# EL (linea 1030), L de s2 (lineas 1296-1297 y 1809) y L de s3 ("Lo que cambia para s3"). Son las tandas de la
# asignacion de la 0.0.21 (4.1), que no cambian.
TANDAS_REALES = {
    "ensayo": {1: "N108 C101".split(), 2: "N113 C104".split()},
    "T2+T3": {2: "N102 N103 R101 N105 N109 N111 C104".split(), 3: "N104 N107 N115 N118 N127 N128 C102".split()},
    "T4+T5": {4: "N106 N112 N120 N121 N122 N126 C104".split(), 5: "N101 N110 N116 N123 N125 C101".split()},
}


class TandasFrenteAParesOrden(Base):
    """Los ids de todas las tandas, juntos, son exactamente los de pares_orden (ninguno repetido, de mas
    ni de menos), y cada tanda sigue el orden relativo de pares_orden, como exige M con --tanda
    (medicion_m_v3.comprobar_tabla) y el piloto con --only (comprobar_orden_v3). No la concatenacion."""

    def validar(self, argv):
        ap = ct.construir_parser()
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(salida):
            try:
                return ct.validar(ap, ap.parse_args(argv), EntornoPrueba(self)), 0
            except SystemExit as e:
                return None, e.code

    def argv_ensayo(self, tandas):
        return self.argv(tandas=tandas, quitar=("--excluida-tm", "--excluida-tm", "--modelo", "--dispositivo"),
                         extra=("--modelo", "1.5b", "--dispositivo", "cpu", "--ensayo"))

    def test_forma_real_t2_t3_corre_la_cadena(self):
        """(a) Pares intercalados entre las dos tandas y centinelas al final, como T2+T3: S0 pasa y la
        cadena completa termina con 0; M y el piloto reciben cada tanda en el orden del usuario."""
        reales = TANDAS_REALES["T2+T3"]
        with mock.patch.dict(IDS, {n: tuple(x) for n, x in reales.items()}):
            self.preparar((2, 3), orden=PARES_ORDEN_REALES["T2+T3"])
            self.assertNotEqual([i for n in (2, 3) for i in IDS[n]], PARES_ORDEN_REALES["T2+T3"])
            self.assertEqual(self.correr(), 0, self.salida)
        b = self.bitacora()
        self.assertIn("tandas=2:" + ",".join(reales[2]) + ";3:" + ",".join(reales[3]), b)
        for n in (2, 3):
            self.assertIn(f"m tanda={n} esperadas={ESPERADAS}", b)
            self.assertEqual(self.estado_tanda(n)["estado"], "completa")
        m = [a for r, a in self.args_hijos if r == "medicion"][0]
        for esperado in (["--tanda", "C2", *reales[2]], ["--tanda", "C3", *reales[3]], ["--par-d2", reales[2][0]]):
            self.assertTrue(any(m[i:i + len(esperado)] == esperado for i in range(len(m))), esperado)
        pilotos = [a for r, a in self.args_hijos if r == "piloto"]
        for a, n in zip(pilotos, (2, 3)):
            i = a.index("--only")
            self.assertEqual(a[i + 1:i + 1 + len(reales[n])], reales[n])
            self.assertEqual(a[a.index("--llamada-extra-9") + 1], reales[n][0])
        anclaje = [a for r, a in self.args_hijos if r == "anclaje"][0]
        i = anclaje.index("--only")
        self.assertEqual(sorted(anclaje[i + 1:i + 15]), sorted(PARES_ORDEN_REALES["T2+T3"]))
        self.comprobar_ciego()

    def test_forma_real_del_ensayo_corre_la_cadena(self):
        """(a) Como el ensayo: un par experimental y un centinela por tanda, centinelas al final."""
        reales = TANDAS_REALES["ensayo"]
        esperadas = 2 * 2 * 8 + 2
        piloto = {n: {"resultados": resultados(n, llamadas_explain_esperadas=esperadas,
                                               llamadas_explain_realizadas=esperadas)} for n in (1, 2)}
        with mock.patch.dict(IDS, {n: tuple(x) for n, x in reales.items()}):
            self.preparar((1, 2), orden=PARES_ORDEN_REALES["ensayo"], piloto=piloto)
            self.assertEqual(self.correr(), 0, self.salida)
        b = self.bitacora()
        self.assertIn("tandas=1:N108,C101;2:N113,C104", b)
        for n in (1, 2):
            self.assertIn(f"m tanda={n} esperadas={esperadas}", b)
            self.assertEqual(self.estado_tanda(n)["estado"], "completa")

    def test_negativas(self):
        """(b) Codigo 2 y sin carpeta de la sesion, con la tabla de forma T2+T3."""
        a, b = TANDAS_REALES["T2+T3"][2], TANDAS_REALES["T2+T3"][3]
        casos = {
            "un id de la tabla que falta en las tandas": (a, b[:-2] + b[-1:]),
            "un id que sobra (no esta en la tabla)": (a, b + ["N119"]),
            "un id repetido dentro de una tanda": (a + [a[0]], b),
            "un id en las dos tandas": (a, b + [a[1]]),
            "una tanda fuera del orden relativo de pares_orden (M y piloto)": ([a[1], a[0]] + a[2:], b),
        }
        for nombre, (ta, tb) in casos.items():
            with self.subTest(caso=nombre), mock.patch.dict(IDS, {2: tuple(ta), 3: tuple(tb)}):
                self.preparar((2, 3), orden=PARES_ORDEN_REALES["T2+T3"])
                self.assertEqual(self.correr(), 2)
                self.assertFalse(os.path.exists(self.sesion()))
                self.assertEqual(self.entorno.lanzados, [])

    def test_tabla_con_pares_orden_que_no_cuadra_con_sus_pares(self):
        """pares_orden con un id repetido o sin sus pares: codigo 2 (medicion_m_v3.comprobar_tabla)."""
        reales = TANDAS_REALES["T2+T3"]
        for nombre, cambio in (("repetido", lambda t: t["pares_orden"].append("C104")),
                               ("sin pares_orden", lambda t: t.pop("pares_orden")),
                               ("sin pares", lambda t: t.pop("pares"))):
            with self.subTest(caso=nombre), mock.patch.dict(IDS, {n: tuple(x) for n, x in reales.items()}):
                self.preparar((2, 3))
                t = tabla(PARES_ORDEN_REALES["T2+T3"])
                cambio(t)
                self.tabla = self.escribir("tabla-sesion.json", t)
                self.assertEqual(self.correr(), 2)
                self.assertFalse(os.path.exists(self.sesion()))

    def test_tablas_y_tandas_reales(self):
        """(c) pares_orden de las tres tablas reales y --tanda de EL, de L s2 y de L s3 (v4): la
        validacion los acepta, y la concatenacion no es pares_orden (la regla del PR 2 los rechazaba)."""
        for nombre in ("ensayo", "T2+T3", "T4+T5"):
            reales, orden = TANDAS_REALES[nombre], PARES_ORDEN_REALES[nombre]
            numeros = tuple(sorted(reales))
            with self.subTest(tabla=nombre), mock.patch.dict(IDS, {n: tuple(x) for n, x in reales.items()}):
                self.assertNotEqual([i for n in numeros for i in reales[n]], orden)
                self.assertEqual(sorted(i for n in numeros for i in reales[n]), sorted(orden))
                self.preparar(numeros, orden=orden)
                argv = self.argv_ensayo(numeros) if nombre == "ensayo" else self.argv(tandas=numeros)
                cfg, codigo = self.validar(argv)
                self.assertEqual(codigo, 0)
                self.assertEqual(cfg.tandas, [(n, tuple(reales[n])) for n in numeros])
                self.assertFalse(os.path.exists(self.sesion()))


# ---------------------------------------------------------------------------
# --dispositivo cuda (F3, D7; NO VERIFICADO)
# ---------------------------------------------------------------------------
MENSAJE_CUDA = "--dispositivo cuda (NO VERIFICADO) exige --modelo 7b, sin --ensayo"
MENSAJE_DE_HOY = "--ensayo exige --modelo 1.5b --dispositivo cpu; sin --ensayo, 7b y mps"


class DispositivoCuda(Base):
    """Con cuda: 7b sin --ensayo, sin --excluida-tm, P3 y P4 no_aplica_cuda y sin pmset ni tmutil. Con mps
    (lo que corre en el Mac) todo queda como hoy."""

    def argv_cuda(self, extra=()):
        return self.argv(quitar=("--excluida-tm", "--excluida-tm", "--dispositivo"),
                         extra=("--dispositivo", "cuda", *extra))

    def validar(self, argv):
        ap = ct.construir_parser()
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(salida):
            try:
                return ct.validar(ap, ap.parse_args(argv), EntornoPrueba(self)), salida.getvalue()
            except SystemExit as e:
                return e.code, salida.getvalue()

    def entorno_con_registro(self):
        entorno = EntornoPrueba(self)
        self.macos = []
        pmset, tmutil = entorno.comandos["pmset"], entorno.comandos["tmutil"]
        entorno.comandos["pmset"] = lambda a: (self.macos.append(a[0]), pmset(a))[1]
        entorno.comandos["tmutil"] = lambda a: (self.macos.append(a[0]), tmutil(a))[1]
        return entorno

    def test_acepta_7b_con_cuda_sin_excluida_tm(self):
        self.preparar((1,))
        cfg, _ = self.validar(self.argv_cuda())
        self.assertEqual((cfg.modelo, cfg.dispositivo, cfg.ensayo, cfg.excluidas_tm), ("7b", "cuda", False, []))

    def test_rechazos_con_cuda(self):
        self.preparar((1,))
        sin_modelo = self.argv(quitar=("--excluida-tm", "--excluida-tm", "--dispositivo", "--modelo"))
        casos = {
            "con 1.5b": (sin_modelo + ["--modelo", "1.5b", "--dispositivo", "cuda"], MENSAJE_CUDA),
            "con --ensayo": (self.argv_cuda(extra=("--ensayo",)), MENSAJE_CUDA),
            "1.5b con --ensayo": (sin_modelo + ["--modelo", "1.5b", "--dispositivo", "cuda", "--ensayo"], MENSAJE_CUDA),
            "con --excluida-tm": (self.argv_cuda(extra=("--excluida-tm", self.c700)), "Time Machine es de macOS"),
        }
        for nombre, (argv, mensaje) in casos.items():
            with self.subTest(caso=nombre):
                codigo, salida = self.validar(argv)
                self.assertEqual(codigo, 2)
                self.assertIn(mensaje, salida)
                self.assertEqual(self.correr(argv), 2)
                self.assertFalse(os.path.exists(self.sesion()))

    def test_mensaje_de_hoy_sin_cuda(self):
        self.preparar((1,))
        for disp in ("cpu", "mps"):
            for modelo in ("1.5b", "7b"):
                if (modelo, disp) == ("7b", "mps"):
                    continue
                argv = self.argv(quitar=("--dispositivo", "--modelo"), extra=("--modelo", modelo, "--dispositivo", disp))
                with self.subTest(modelo=modelo, dispositivo=disp):
                    codigo, salida = self.validar(argv)
                    self.assertEqual(codigo, 2)
                    self.assertIn(MENSAJE_DE_HOY, salida)
                    self.assertNotIn("cuda", salida.splitlines()[-1])

    def test_linux_con_cuda_no_llama_a_pmset_ni_tmutil(self):
        self.preparar((1,))
        entorno = self.entorno_con_registro()
        with mock.patch.object(sys, "platform", "linux"):
            self.assertEqual(self.correr(self.argv_cuda(), entorno), 0, self.salida)
        b = self.bitacora()
        self.assertEqual(self.macos, [])
        self.assertIn("previas sesion P1=OK P2=OK(libre_gb=336,minimo_gb=20) P3=no_aplica_cuda P4=no_aplica_cuda P5=OK", b)
        self.assertIn("previas tanda=1 P1=OK P2=OK(libre_gb=336,minimo_gb=20) P3=no_aplica_cuda P4=no_aplica_cuda", b)
        self.assertIn("modelo=7b dispositivo=cuda ensayo=no", b)
        for rol, args in self.args_hijos:
            with self.subTest(rol=rol):
                self.assertEqual(args[args.index("--dispositivo") + 1], "cuda")
        self.assertEqual(self.estado_tanda(1)["estado"], "completa")
        self.assertTrue(b.rstrip().endswith(f"cadena {NOMBRE} OK"))
        self.comprobar_ciego()

    def test_darwin_con_mps_igual_que_hoy(self):
        self.preparar((1,))
        entorno = self.entorno_con_registro()
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertEqual(self.correr(None, entorno), 0, self.salida)
        b = self.bitacora()
        # sesion: pmset y tmutil por las dos --excluida-tm; tanda 1: otra vez.
        self.assertEqual(self.macos, ["pmset", "tmutil", "tmutil", "pmset", "tmutil", "tmutil"])
        self.assertIn("previas sesion P1=OK P2=OK(libre_gb=336,minimo_gb=20) P3=OK P4=OK P5=OK", b)
        self.assertNotIn("no_aplica_cuda", b)


if __name__ == "__main__":
    unittest.main()
