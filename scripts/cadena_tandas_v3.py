"""
Orquestador del modo cadena de exp-c1 (PR 2 de la Parte B: plan v2 de la Parte B, 4.2 a 4.7, B2-P5 y
B2-P7 a B2-P9; plan del PR 1b, seccion 7; lectura fijada 0.0.21, 3.7, 4, 8.3, 8.4 y 15). Corre en el
equipo de computo una sesion de una o dos tandas encadenadas, sin nadie al teclado (opcion A).

Secuencia: comprobaciones previas de la sesion; anclaje del 7B contra la tabla de la sesion (3.7: si
difiere, la sesion no corre); M corta (9 y 36, una vez) con las pausas contestadas por el orquestador
a partir del archivo de la vigilancia; decision de M exacta, con la m de S1 (B2-P5); y por tanda:
comprobaciones previas, piloto, vigilancia automatica mientras corre, validez, marca, comprobacion y
estado-tanda (estado-tanda-v1, modo cadena, con escribir_estado_tanda de estado_tanda_v3).

Estados de la tanda (B2-P8, 8.3): completa; revisar_servicio (REVISAR de servicio durante la tanda: la
tanda termina y la siguiente no se lanza); colgada (mas de 1.5 veces la estimacion de M de la tanda: no
se corta y la cadena no sigue); sin_vigilancia (30 s o mas sin linea nueva: la tanda termina y la
siguiente no se lanza). Con ABORTAR de la vigilancia o el servicio caido, el piloto se termina
(SIGTERM, 30 s, SIGKILL) y no hay estado-tanda; con la salida del piloto distinta de 0, tampoco.

No llama al servicio ni lee su log: /health, /tokenize, /explain y demas los hacen los scripts
fijados, que se llaman tal como estan. Nunca imprime ni escribe textos de la DB, descripciones ni
conteos de /score, /tokenize u otro conteo del que se pueda deducir una deteccion de los
experimentales: para ellos solo OK o FALLA y estados (regla 63.10.1). De resultados.json lee solo las
claves de validez; de progreso.jsonl y de la consola del piloto solo cuenta lineas con patrones fijos.

Bitacora: estado-cadena.txt en la carpeta de la sesion, una linea por evento con la hora UTC; la
salida estandar lleva las mismas lineas y nada mas. Codigo 0 si todas las tandas pedidas terminaron
completas y validas; 1 si la sesion o la cadena se detuvo; 2 si los argumentos no cuadran (sin crear
la carpeta de la sesion).

Uso (lo lanzan los bloques con nohup caffeinate -i y el Python del .venv del servicio):
    python -B scripts/cadena_tandas_v3.py --serie exp-c1 --sesion s2 --fecha AAAA-MM-DD \\
        --tanda 2 <ids> --tanda 3 <ids> --tabla-sesion <tabla> <sha256> --decision-s1 <decision> <sha256> \\
        --frase <frase> <sha256> --termino <palabra> --entrada <entrega> --huellas <linea 4> \\
        --entrega-sha256 <sha256> --carpeta-700 <carpeta> --excluida-tm <ruta> [--excluida-tm <ruta>] \\
        --vigilancia <archivo> --pid-servicio <pid> --base-url http://127.0.0.1:<puerto> \\
        --modelo 7b --dispositivo mps --tolerancia-prefijo 1e-05 --disco-min-gb 20
    Ensayo en el 1.5B: --ensayo --modelo 1.5b --dispositivo cpu, sin --excluida-tm.

--dispositivo cuda (F3, D7; NO VERIFICADO): --modelo 7b sin --ensayo, en Linux con GPU. Sin --excluida-tm;
P3 (corriente, pmset) y P4 (Time Machine, tmutil) quedan no_aplica_cuda. Lo demas igual: el servicio, la
vigilancia con el formato de 50.4 (con pids=, pid=, nivel= y swap_mb=), lsof y el lanzamiento sin caffeinate
corren fuera de este script. Los umbrales de REVISAR de la vigilancia son los del Mac.
"""

import argparse
import calendar
import json
import math
import os
import re
import select
import signal
import stat
import subprocess
import sys
import time
import urllib.parse

import estado_tanda_v3 as et
import huellas as hu
import medicion_m_v3 as mm
import piloto_m1_v3 as v3

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(SCRIPTS)

FORMATO = "estado-cadena-v1"
K = 8                                    # 0.0.21, 2 (K = 8, tambien en los centinelas)
TAMANOS_M = ("9", "36")                  # 0.0.21, 2: M corta, 9 y 36, una vez
REPETICIONES_M = "1"
N_MAX_M = 36                             # mayor tamano de M corta
OPCION_USUARIO = "sin_perfil"            # 0.0.21, 2
MOTIVO_USUARIO = "criterio 3.8: el perfil es solo para la corrida de controles"   # 0.0.21, 2
OPCIONES_DERIVADAS = ("C", "B")          # bloque G de S1
AGRUPAR_POR = "rol"                      # bloque T1 de S1
SIN_VIGILANCIA_S = 30                    # B2-P8 y plan 4.6; N5: 30 da sin_vigilancia, 29 no
FACTOR_COLGADA = 1.5                     # B2-P8
LIMITE_ANCLAJE_S = 600                   # A1 (usuario, 25 nov)
LIMITE_M_S = 1800                        # A1 (usuario, 25 nov)
GRACIA_S = 30                            # P3: SIGTERM, 30 s, SIGKILL
CICLO_S = 5                              # la vigilancia escribe una linea cada 5 s
LINEA_MANIFEST_ENTREGA = 4               # 0.0.21, 14: linea 4 de data/MANIFEST.sha256
TOLERANCIAS = ("1e-05", "1e-04", "1e-03")    # 1e-02 exige aceptacion: no se admite aqui
PYTHON_MINIMO = (3, 10)
MODELO_POR_MODO = {False: ("7b", "mps"), True: ("1.5b", "cpu")}
MODELO_CUDA = ("7b", "cuda")             # F3 (D7): NO VERIFICADO; sin --ensayo, sin pmset ni tmutil
PRIORIDAD_ESTADOS = ("sin_vigilancia", "revisar_servicio", "colgada")   # P4
LIBRE_MINIMO, NIVEL_MAXIMO, MEM_GB_MAXIMA = 20, 2, 52                   # bloque 6 de S1

PATRON_ABORTAR = re.compile(r"estado=ABORTAR|ABORTO kill|ABORTAR sin kill")
PATRON_HORA = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)(?:\s|$)")
PATRON_NUMERO = re.compile(r"^[0-9.]+$")
PATRON_PROMPT = re.compile(r"pausa ([0-9]+) tras ([0-9]+) \(limpio, REVISAR, ABORTAR o sin_vigilancia\): \Z")
PATRON_DECISION = re.compile(r"^decision (.+) sha256=([0-9a-f]{64})$")
PATRON_PMSET = re.compile(r"^Now drawing from '(AC Power|Battery Power)'$")
PATRON_SERIE = re.compile(r"^[a-z0-9-]{1,30}$")
PATRON_SESION = re.compile(r"^s[0-9]{1,3}$")
PATRON_FECHA = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
PATRON_TANDA = re.compile(r"^[1-9][0-9]*$")
PATRON_SUFIJO = re.compile(r"^r[2-9]$")


class Terminado(Exception):
    """El orquestador recibio SIGTERM."""


def utc(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(t)))


def epoch_utc(texto):
    return calendar.timegm(time.strptime(texto, "%Y-%m-%dT%H:%M:%SZ"))


def sha256_archivo(ruta):
    return et.huella_y_bytes(ruta)[0]


def dentro(ruta, carpeta):
    ruta, carpeta = os.path.realpath(ruta), os.path.realpath(carpeta)
    return ruta == carpeta or ruta.startswith(carpeta + os.sep)


def lineas_binarias(ruta):
    """Lineas de un archivo cortando en \\n, sin decodificar (puede traer textos de la DB)."""
    try:
        with open(ruta, "rb") as f:
            return f.read().split(b"\n")
    except OSError:
        return []


# ---------------------------------------------------------------------------
# Vigilancia (formato de 50.4: hora UTC, campos clave=valor y estado=)
# ---------------------------------------------------------------------------
def parsear_linea(texto):
    m = PATRON_HORA.match(texto)
    t = None
    if m:
        try:
            t = epoch_utc(m.group(1))
        except ValueError:
            t = None
    campos = {}
    for tok in texto.split():
        clave, sep, valor = tok.partition("=")
        if sep and clave not in campos:
            campos[clave] = valor
    return {"t": t, "texto": texto, "campos": campos, "abortar": bool(PATRON_ABORTAR.search(texto)),
            "revisar": "estado=REVISAR" in texto}


def _numero(valor):
    if not PATRON_NUMERO.match(valor):
        return None
    try:
        return float(valor)
    except ValueError:
        return None


def criterios_revisar(linea, swap_ref):
    """REVISAR de servicio del bloque 6 de S1: libre<20, nivel>=2, mem_gb>52 o swap_mb por encima de
    la referencia. Solo en lineas con nivel= (como el awk del bloque). Devuelve los criterios."""
    if " nivel=" not in linea["texto"]:
        return []
    motivos = []
    for tok in linea["texto"].split():
        clave, sep, valor = tok.partition("=")
        x = _numero(valor) if sep else None
        if x is None:
            continue
        if clave == "libre" and x < LIBRE_MINIMO:
            motivos.append("libre")
        elif clave == "nivel" and x >= NIVEL_MAXIMO:
            motivos.append("nivel")
        elif clave == "mem_gb" and x > MEM_GB_MAXIMA:
            motivos.append("memoria")
        elif clave == "swap_mb" and swap_ref is not None and x > swap_ref:
            motivos.append("swap")
    return sorted(set(motivos))


def swap_referencia(lineas, hasta):
    """Ultima muestra de swap_mb con hora <= hasta (fin de M), como SWREF del bloque 6. None si no hay."""
    s = None
    for linea in lineas:
        if linea["t"] is not None and linea["t"] <= hasta:
            for tok in linea["texto"].split():
                clave, sep, valor = tok.partition("=")
                if sep and clave == "swap_mb":
                    s = valor
    return None if s is None else _numero(s)


def hueco_maximo(lineas, desde, ahora):
    """Mayor hueco en segundos entre lineas con hora de (desde, ahora], contando desde la ultima
    linea con hora <= desde (o desde, si no hay) y hasta ahora."""
    tiempos = [x["t"] for x in lineas if x["t"] is not None and x["t"] <= ahora]
    previas = [t for t in tiempos if t <= desde]
    puntos = [max(previas) if previas else desde] + sorted(t for t in tiempos if t > desde) + [ahora]
    return max(b - a for a, b in zip(puntos, puntos[1:]))


def palabra_pausa(lineas, desde, ahora):
    """Palabra de una pausa de M (bloques de S1, Pausas de M; gana el peor): ABORTAR en cualquier
    linea; sin_vigilancia con un hueco de 30 s o mas; REVISAR con estado=REVISAR en la ventana; si no,
    limpio."""
    if any(x["abortar"] for x in lineas):
        return "ABORTAR"
    if hueco_maximo(lineas, desde, ahora) >= SIN_VIGILANCIA_S:
        return "sin_vigilancia"
    if any(x["revisar"] for x in lineas if x["t"] is not None and desde < x["t"] <= ahora):
        return "REVISAR"
    return "limpio"


class Vigilancia:
    """Lee el archivo de la vigilancia por partes; solo lineas completas."""

    def __init__(self, ruta):
        self.ruta = ruta
        self.offset = 0
        self.resto = b""
        self.lineas = []
        self.error = False

    def leer(self):
        try:
            with open(self.ruta, "rb") as f:
                f.seek(self.offset)
                datos = f.read()
        except OSError:
            self.error = True
            return []
        self.error = False
        self.offset += len(datos)
        partes = (self.resto + datos).split(b"\n")
        self.resto = partes.pop()
        nuevas = [parsear_linea(p.decode("utf-8", "replace").rstrip("\r")) for p in partes if p.strip()]
        self.lineas.extend(nuevas)
        return nuevas

    def ultima_con_hora(self):
        for linea in reversed(self.lineas):
            if linea["t"] is not None:
                return linea
        return None


# ---------------------------------------------------------------------------
# Reglas puras
# ---------------------------------------------------------------------------
def umbral_colgada(total_s):
    """1.5 veces la estimacion, redondeado hacia arriba (bloque D de S1)."""
    return math.ceil(FACTOR_COLGADA * total_s)


def es_colgada(transcurrido_s, umbral_s):
    """Colgada si el tiempo pasa estrictamente el umbral (bloque ET de S1)."""
    return transcurrido_s > umbral_s


def estado_tanda(condiciones):
    """Un solo estado con la prioridad de P4; completa sin condiciones."""
    for e in PRIORIDAD_ESTADOS:
        if e in condiciones:
            return e
    return "completa"


def libre_gb(salida_df):
    """Formula del bloque 1 de S1: linea 2 de df -k, campo 4, kB x 1024 / 10^9, truncado."""
    lineas = salida_df.splitlines()
    if len(lineas) < 2:
        return None
    campos = lineas[1].split()
    if len(campos) < 4 or not campos[3].isdigit():
        return None
    return int(campos[3]) * 1024 // 10 ** 9


def corriente(codigo, salida):
    """('OK' | 'bateria' | 'formato_desconocido') de pmset -g batt (fail-closed, P7)."""
    if codigo != 0:
        return "formato_desconocido"
    primera = (salida.splitlines() or [""])[0].rstrip()
    m = PATRON_PMSET.match(primera)
    if not m:
        return "formato_desconocido"
    return "OK" if m.group(1) == "AC Power" else "bateria"


def excluida(codigo, salida):
    """('OK' | 'incluida' | 'formato_desconocido') de tmutil isexcluded (fail-closed, P7)."""
    if codigo != 0:
        return "formato_desconocido"
    primera = (salida.splitlines() or [""])[0]
    if primera.startswith("[Excluded]"):
        return "OK"
    if primera.startswith("[Included]"):
        return "incluida"
    return "formato_desconocido"


def comprobar_decision(d, cfg, m_s1):
    """Campos de la decision de M corta distintos de los exactos (bloque G de S1 y B2-P5)."""
    u = d.get("decision_usuario") or {}
    est = d.get("estimacion") or {}
    exactas = [[f"C{n}", list(ids)] for n, ids in cfg.tandas]
    malos = []
    for campo, ok in (("nombre", d.get("nombre") == cfg.nombre), ("tandas", d.get("tandas") == exactas),
                      ("par_d2", d.get("par_d2") == cfg.tandas[0][1][0]),
                      ("opcion", d.get("opcion") == OPCION_USUARIO and u.get("opcion") == OPCION_USUARIO),
                      ("motivo", u.get("motivo") == MOTIVO_USUARIO),
                      ("opcion_derivada", d.get("opcion_derivada") in OPCIONES_DERIVADAS),
                      ("K", est.get("K") == K), ("m", d.get("m") == m_s1), ("n_max", d.get("n_max") == N_MAX_M)):
        if not ok:
            malos.append(campo)
    return malos


def plan_tandas(tabla, d):
    """{nombre de M: (llamadas /explain esperadas, total_s)}: estimar de M sobre la tabla de la sesion
    con K de la decision, mas 1 por brazo en el primer par (bloque G de S1; piloto, esperadas)."""
    k = d["estimacion"]["K"]
    medias = {int(n): v for n, v in d["tiempos"]["medias_s"].items()}
    ids = tuple((n, tuple(x)) for n, x in d["tandas"])
    e = mm.estimar(tabla, d["opcion"], d["n_max"], d["m"], medias, d.get("perfil_b") or [], k=k,
                   tandas_ids=ids, par_d2=d["par_d2"])
    plan = {}
    for nombre, x in e["tandas"].items():
        primero = x["pares"][0]
        esperadas = sum(k * len(p["tamanos"]) + (1 if p["par"] == primero else 0) for p in x["partes"])
        plan[nombre] = (esperadas, d["estimacion"]["tandas"][nombre]["total_s"])
    return plan


def leer_validez(ruta):
    """Solo las claves de validez de resultados.json (piloto: correr_corrida_v3 y validez_v3). None si
    no se puede leer. El objeto completo trae textos de la DB: no sale de esta funcion."""
    try:
        with open(ruta, "rb") as f:
            r = json.loads(f.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    if not isinstance(r, dict):
        return None
    v = r.get("validez_v3") if isinstance(r.get("validez_v3"), dict) else {}
    e = v.get("llamada_extra_8_2") if isinstance(v.get("llamada_extra_8_2"), dict) else {}
    p = r.get("perfil") if isinstance(r.get("perfil"), dict) else {}
    fu = r.get("fuente") if isinstance(r.get("fuente"), dict) else {}
    z = r.get("comprobacion_razon_mse") if isinstance(r.get("comprobacion_razon_mse"), dict) else {}
    dur = r.get("duracion_s")
    return {"esperadas": r.get("llamadas_explain_esperadas"), "realizadas": r.get("llamadas_explain_realizadas"),
            "extra_8_2": e.get("estado") == "cumple", "llamadas_identicas": v.get("llamadas_identicas") is True,
            "3_6": v.get("3_6_cumple") is True, "perfil": p.get("invalido") is None,
            "huella_cambiada": r.get("huella_cambiada") is False, "fuente": (fu.get("sha256"), fu.get("sha256_final")),
            "razon_mse": z.get("estado") if z.get("estado") in ("comprobada", "no_comprobada") else "ausente",
            "duracion_piloto_s": dur if isinstance(dur, (int, float)) and not isinstance(dur, bool) else None}


# ---------------------------------------------------------------------------
# Sistema (inyectable en las pruebas)
# ---------------------------------------------------------------------------
class Entorno:
    scripts = SCRIPTS
    raiz = RAIZ
    base_salida = v3.BASE_SALIDA
    espera_select = 1.0

    def __init__(self):
        self.home = os.path.expanduser("~")

    def ahora(self):
        return time.time()

    def dormir(self, s):
        time.sleep(s)

    def esperar_lectura(self, fd, s):
        return bool(select.select([fd], [], [], s)[0])

    def ejecutar(self, args, entrada=None):
        """(codigo, stdout) de un comando corto, con LC_ALL=C; (None, '') si no se pudo ejecutar."""
        env = dict(os.environ, LC_ALL="C", LANG="C")
        try:
            r = subprocess.run(args, input=entrada, capture_output=True, encoding="utf-8", errors="replace",
                               timeout=120, env=env)
        except (OSError, subprocess.SubprocessError):
            return None, ""
        return r.returncode, r.stdout

    def pid_vivo(self, pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def lanzar(self, args, stdout, stdin=None):
        return subprocess.Popen(args, stdout=stdout, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL if stdin is None else stdin)


def terminar(entorno, proc):
    """SIGTERM, hasta 30 s, SIGKILL (P3). Devuelve el codigo de salida."""
    if proc.poll() is not None:
        return proc.returncode
    proc.terminate()
    limite = entorno.ahora() + GRACIA_S
    while proc.poll() is None and entorno.ahora() < limite:
        entorno.dormir(1)
    if proc.poll() is None:
        proc.kill()
    return proc.wait()


class Bitacora:
    """estado-cadena.txt (modo x, luego una linea por evento con flush y fsync) y la salida estandar."""

    def __init__(self, ruta, entorno):
        self.entorno = entorno
        self.f = open(ruta, "x", encoding="utf-8")

    def __call__(self, texto):
        linea = f"{utc(self.entorno.ahora())} {texto}"
        self.f.write(linea + "\n")
        self.f.flush()
        os.fsync(self.f.fileno())
        print(linea, flush=True)

    def cerrar(self):
        self.f.close()


def escribir_nuevo(ruta, lineas):
    with open(ruta, "x", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")


# ---------------------------------------------------------------------------
# Sesion
# ---------------------------------------------------------------------------
class Sesion:
    def __init__(self, cfg, entorno):
        self.cfg = cfg
        self.e = entorno
        self.log = Bitacora(os.path.join(cfg.carpeta_sesion, "estado-cadena.txt"), entorno)
        self.vig = Vigilancia(cfg.vigilancia)
        self.proc = None
        self.t_inicio = None
        self.hora_inicio_m = None
        self.hora_fin_m = None
        self.plan = {}
        self.decision = None

    # -- comprobaciones previas ------------------------------------------------
    def p1_entrega(self):
        c = self.cfg
        try:
            with open(c.huellas, "rb") as f:
                lineas = [x for x in f.read().decode("utf-8").split("\n") if x.strip()]
            with open(os.path.join(self.e.raiz, "data", "MANIFEST.sha256"), "rb") as f:
                manifest = f.read().decode("utf-8").split("\n")
        except (OSError, UnicodeDecodeError):
            return "FALLA(ilegible)"
        if len(lineas) != 1:
            return "FALLA(lineas_de_huellas)"
        m = hu.PATRON_LINEA.match(lineas[0])
        if not m:
            return "FALLA(formato_de_huellas)"
        huella, listada = m.groups()
        if len(manifest) < LINEA_MANIFEST_ENTREGA or manifest[LINEA_MANIFEST_ENTREGA - 1] != lineas[0]:
            return "FALLA(distinta_de_la_linea_4_del_manifest)"
        if huella != c.entrega_sha256:
            return "FALLA(huella_distinta_de_la_esperada)"
        if os.path.realpath(os.path.join(self.e.raiz, listada)) != os.path.realpath(c.entrada):
            return "FALLA(ruta_distinta_de_la_entrada)"
        codigo, salida = self.e.ejecutar(["sha256sum", "-c", "-"], f"{huella}  {os.path.realpath(c.entrada)}\n")
        oks = [x for x in salida.splitlines() if x.endswith(": OK")]
        if codigo != 0 or len(oks) != 1 or len(salida.splitlines()) != 1:
            return "FALLA(sha256sum)"
        return "OK"

    def p2_disco(self):
        codigo, salida = self.e.ejecutar(["df", "-k", self.e.home])
        gb = libre_gb(salida) if codigo == 0 else None
        if gb is None:
            return "FALLA(formato_desconocido)"
        estado = "OK" if gb >= self.cfg.disco_min_gb else "FALLA"
        return f"{estado}(libre_gb={gb},minimo_gb={self.cfg.disco_min_gb})"

    def p3_corriente(self):
        if self.cfg.ensayo:
            return "no_aplica_ensayo"
        if self.cfg.dispositivo == "cuda":
            return "no_aplica_cuda"
        r = corriente(*self.e.ejecutar(["pmset", "-g", "batt"]))
        return "OK" if r == "OK" else f"FALLA({r})"

    def p4_time_machine(self):
        if self.cfg.ensayo:
            return "no_aplica_ensayo"
        if self.cfg.dispositivo == "cuda":
            return "no_aplica_cuda"
        fallas = []
        for i, ruta in enumerate(self.cfg.excluidas_tm, 1):
            r = excluida(*self.e.ejecutar(["tmutil", "isexcluded", ruta]))
            if r != "OK":
                fallas.append(f"ruta{i}:{r}")
        return "OK" if not fallas else f"FALLA({','.join(fallas)})"

    def p5_servicio(self):
        pid = self.cfg.pid
        if not self.e.pid_vivo(pid):
            return "FALLA(pid_no_existe)"
        codigo, salida = self.e.ejecutar(["lsof", "-nP", f"-iTCP:{self.cfg.puerto}", "-sTCP:LISTEN", "-t"])
        pids = [x.strip() for x in salida.splitlines() if x.strip()]
        if codigo != 0 or pids != [str(pid)]:
            return "FALLA(lsof_distinto)"
        return "OK"

    def p6_vigilancia(self):
        self.vig.leer()
        if self.vig.error:
            return "FALLA(ilegible)"
        u = self.vig.ultima_con_hora()
        if u is None:
            return "FALLA(sin_lineas)"
        edad = int(self.e.ahora()) - u["t"]
        if edad >= SIN_VIGILANCIA_S:
            return f"FALLA(edad_s={edad})"
        if u["campos"].get("pids") != "1" or u["campos"].get("pid") != str(self.cfg.pid):
            return f"FALLA(pid_distinto,edad_s={edad})"
        return f"OK(edad_s={edad})"

    def p7_abortar(self):
        n = sum(1 for x in self.vig.lineas if x["abortar"])
        return "OK" if n == 0 else "FALLA(abortar)"

    def p8_revisar(self, primera):
        motivos = []
        if primera:
            if any(x["revisar"] for x in self.vig.lineas
                   if x["t"] is not None and self.t_inicio < x["t"] <= self.hora_inicio_m):
                motivos.append("revisar_en_anclaje")
        ref = swap_referencia(self.vig.lineas, self.hora_fin_m)
        if ref is None:
            motivos.append("sin_swap_de_referencia")
        else:
            for x in self.vig.lineas:
                if x["t"] is not None and x["t"] > self.hora_fin_m and criterios_revisar(x, ref):
                    motivos.append("revisar_de_servicio")
                    break
        return "OK" if not motivos else f"FALLA({','.join(motivos)})"

    def previas(self, tanda=None, primera=False):
        r = [("P1", self.p1_entrega()), ("P2", self.p2_disco()), ("P3", self.p3_corriente()),
             ("P4", self.p4_time_machine()), ("P5", self.p5_servicio()), ("P6", self.p6_vigilancia()),
             ("P7", self.p7_abortar())]
        if tanda is not None:
            r.append(("P8", self.p8_revisar(primera)))
        donde = "sesion" if tanda is None else f"tanda={tanda}"
        fallas = [k for k, v in r if v.startswith("FALLA")]
        self.log(f"previas {donde} " + " ".join(f"{k}={v}" for k, v in r)
                 + f" veredicto={'OK' if not fallas else 'FALLA'}")
        return fallas

    # -- subprocesos -----------------------------------------------------------
    def args_python(self, script):
        return [sys.executable, "-B", "-u", os.path.join(self.e.scripts, script)]

    def subproceso(self, args, consola, limite_s):
        """Corre un subproceso con su salida en consola (modo x) y un limite de tiempo. (codigo, excedido)."""
        inicio = self.e.ahora()
        with open(consola, "xb") as f:
            self.proc = self.e.lanzar(args, stdout=f)
            excedido = False
            while self.proc.poll() is None:
                if self.e.ahora() - inicio > limite_s:
                    excedido = True
                    terminar(self.e, self.proc)
                    break
                self.e.dormir(1)
            codigo = self.proc.wait()
        self.proc = None
        return codigo, excedido

    # -- anclaje (3.7) ---------------------------------------------------------
    def anclaje(self):
        c = self.cfg
        d = os.path.join(c.carpeta_sesion, "anclaje")
        os.mkdir(d, 0o700)
        salida = os.path.join(d, f"anclaje-{c.sesion}.json")
        consola = os.path.join(d, f"consola-anclaje-{c.sesion}.txt")
        ids = [i for _, t in c.tandas for i in t]
        args = self.args_python("anclaje_v3.py") + [
            "--entrada", c.entrada, "--huellas", c.huellas, "--only", *ids, "--m", str(c.m_s1),
            "--modelo", c.modelo, "--dispositivo", c.dispositivo, "--base-url", c.base_url, "--salida", salida,
            "--comparar", c.tabla, "--comparar-sha256", c.tabla_sha256]
        codigo, excedido = self.subproceso(args, consola, LIMITE_ANCLAJE_S)
        lineas = lineas_binarias(consola)
        n_ok = sum(1 for x in lineas if x == b"anclaje v3 OK")
        n_comp = sum(1 for x in lineas if x.endswith(b": OK, sin diferencias"))
        h = sha256_archivo(salida) if os.path.isfile(salida) else "ninguna"
        ok = codigo == 0 and n_ok == 1 and n_comp == 1 and not excedido
        self.log(f"anclaje salida={codigo} anclaje_v3_ok={n_ok} comparacion_ok={n_comp} "
                 f"limite_excedido={'si' if excedido else 'no'} tabla_7b={h} veredicto={'OK' if ok else 'PARADA'}")
        return ok

    # -- M corta ---------------------------------------------------------------
    def medicion(self):
        c = self.cfg
        carpeta = os.path.join(c.carpeta_sesion, "m")
        consola = os.path.join(c.carpeta_sesion, f"consola-medicion-{c.sesion}.txt")
        args = self.args_python("medicion_m_v3.py") + [
            "--frase", c.frase, "--frase-sha256", c.frase_sha256, "--termino", c.termino,
            "--anclaje", c.tabla, "--anclaje-sha256", c.tabla_sha256, "--carpeta", carpeta,
            "--tamanos", *TAMANOS_M, "--repeticiones", REPETICIONES_M, "--m", str(c.m_s1), "--k", str(K)]
        for n, ids in c.tandas:
            args += ["--tanda", f"C{n}", *ids]
        args += ["--par-d2", c.tandas[0][1][0], "--nombre", c.nombre, "--opcion-usuario", OPCION_USUARIO,
                 "--motivo-usuario", MOTIVO_USUARIO, "--modelo", c.modelo, "--dispositivo", c.dispositivo,
                 "--base-url", c.base_url]
        self.hora_inicio_m = int(self.e.ahora())
        self.log(f"m inicio hora_inicio_m={utc(self.hora_inicio_m)}")
        desde, pausas, motivo = self.hora_inicio_m, 0, None
        with open(consola, "xb") as f:
            self.proc = self.e.lanzar(args, stdout=subprocess.PIPE, stdin=subprocess.PIPE)
            fd = self.proc.stdout.fileno()
            buf = b""
            while True:
                if self.e.ahora() - self.hora_inicio_m > LIMITE_M_S:
                    motivo = "limite_excedido"
                    terminar(self.e, self.proc)
                    break
                if not self.e.esperar_lectura(fd, self.e.espera_select):
                    continue
                datos = os.read(fd, 65536)
                if not datos:
                    break
                f.write(datos)
                f.flush()
                buf = (buf + datos)[-4096:]
                m = PATRON_PROMPT.search(buf.decode("utf-8", "replace"))
                if not m:
                    continue
                buf = b""
                pausas += 1
                if pausas > len(TAMANOS_M):
                    motivo = "pausas_de_mas"
                    terminar(self.e, self.proc)
                    break
                self.vig.leer()
                ahora = int(self.e.ahora())
                palabra = palabra_pausa(self.vig.lineas, desde, ahora)
                desde = ahora
                self.log(f"m pausa={m.group(1)} tras={m.group(2)} palabra={palabra}")
                try:
                    self.proc.stdin.write((palabra + "\n").encode("utf-8"))
                    self.proc.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
            codigo = self.proc.wait()
            for flujo in (self.proc.stdin, self.proc.stdout):
                try:
                    flujo.close()
                except (BrokenPipeError, OSError):
                    pass
        self.proc = None
        self.hora_fin_m = int(self.e.ahora())
        return self.cerrar_medicion(codigo, motivo, consola, carpeta)

    def cerrar_medicion(self, codigo, motivo, consola, carpeta):
        c = self.cfg
        lineas = [x.decode("utf-8", "replace") for x in lineas_binarias(consola)]
        n_ok = sum(1 for x in lineas if x == f"medicion {c.nombre} OK")
        ruta_dec = os.path.join(carpeta, "decision-m.json")
        h_linea = None
        for x in lineas:
            m = PATRON_DECISION.match(x)
            if m and os.path.realpath(m.group(1)) == os.path.realpath(ruta_dec):
                h_linea = m.group(2)
        base = f"m salida={codigo} medicion_ok={n_ok} hora_fin_m={utc(self.hora_fin_m)}"
        if motivo is not None or codigo != 0 or n_ok != 1 or h_linea is None:
            self.log(f"{base} veredicto=PARADA motivo={motivo or 'medicion_sin_OK'}")
            return False
        try:
            d = v3.leer_decision_m(ruta_dec, h_linea)["contenido"]
        except (OSError, ValueError):
            self.log(f"{base} veredicto=PARADA motivo=decision_ilegible")
            return False
        malos = comprobar_decision(d, c, c.m_s1)
        resumen = (f"decision={h_linea} opcion={d.get('opcion')} n_max={d.get('n_max')} m={d.get('m')} "
                   f"m_s1={c.m_s1} K={(d.get('estimacion') or {}).get('K')}")
        if malos:
            self.log(f"{base} {resumen} veredicto=PARADA motivo=decision_distinta:{','.join(malos)}")
            return False
        try:
            plan = plan_tandas(c.tabla_obj, d)
        except (KeyError, TypeError, ValueError):
            self.log(f"{base} {resumen} veredicto=PARADA motivo=estimacion")
            return False
        self.decision = (ruta_dec, h_linea)
        self.log(f"{base} {resumen} veredicto=OK")
        for n, _ in c.tandas:
            esperadas, total = plan[f"C{n}"]
            self.plan[n] = (esperadas, total, umbral_colgada(total))
            self.log(f"m tanda={n} esperadas={esperadas} estimacion_s={total:.0f} "
                     f"umbral_colgada_s={umbral_colgada(total)}")
        return True

    # -- tanda -----------------------------------------------------------------
    def tanda(self, n, ids):
        c = self.cfg
        corrida = f"{c.serie}-t{n}-{c.fecha}" + (f"-{c.sufijo}" if c.sufijo else "")
        carpeta_corrida = os.path.join(self.e.base_salida, corrida)
        if not v3.PATRON_CORRIDA.match(corrida) or os.path.lexists(carpeta_corrida):
            self.log(f"tanda={n} no_lanzada motivo=corrida_existente_o_invalida")
            return False, f"tanda={n} no_lanzada"
        esperadas, total, umbral = self.plan[n]
        td = os.path.join(c.carpeta_sesion, f"tanda-{n}")
        os.mkdir(td, 0o700)
        consola = os.path.join(td, f"consola-{corrida}.txt")
        marca = os.path.join(td, f"marca-t{n}.txt")
        comprobacion = os.path.join(td, f"comprobacion-t{n}.txt")
        vig_tanda = os.path.join(td, f"vigilancia-t{n}.txt")
        ruta_dec, h_dec = self.decision
        args = self.args_python("piloto_m1_v3.py") + [
            "--fuente", "db", "--entrada", c.entrada, "--huellas", c.huellas, "--only", *ids, "--corrida", corrida,
            "--modelo", c.modelo, "--dispositivo", c.dispositivo, "--tolerancia-prefijo", c.tolerancia,
            "--base-url", c.base_url, "--criterio", v3.CRITERIO_V3, "--k", str(K), "--decision-m", ruta_dec,
            "--decision-m-sha256", h_dec, "--llamada-extra-9", ids[0], "--agrupar-por", AGRUPAR_POR]
        self.vig.leer()
        indice = len(self.vig.lineas)
        t0 = int(self.e.ahora())
        self.log(f"tanda={n} inicio corrida={corrida} hora_inicio_t{n}={utc(t0)} umbral_colgada_s={umbral} "
                 f"hora_limite_colgada={utc(t0 + umbral)}")
        condiciones, cortada = {}, None
        with open(consola, "xb") as f:
            self.proc = self.e.lanzar(args, stdout=f)
            while True:
                vivo = self.proc.poll() is None
                cortada = self.vigilar(n, t0, umbral, indice, condiciones)
                if not vivo:
                    break
                if cortada:
                    terminar(self.e, self.proc)
                    break
                self.e.dormir(CICLO_S)
            codigo = self.proc.wait()
        self.proc = None
        t_fin = int(self.e.ahora())
        escribir_nuevo(vig_tanda, [x["texto"] for x in self.vig.lineas
                                   if x["t"] is not None and t0 <= x["t"] <= t_fin] or ["sin lineas"])
        return self.cerrar_tanda(n, corrida, carpeta_corrida, codigo, cortada, condiciones, t0, t_fin,
                                 esperadas, total, umbral, (consola, marca, comprobacion, vig_tanda))

    def vigilar(self, n, t0, umbral, indice, condiciones):
        """Un ciclo de la vigilancia automatica. Devuelve 'abortar' o 'servicio_caido' si hay que cortar."""
        self.vig.leer()
        ahora = int(self.e.ahora())
        nuevas = self.vig.lineas[indice:]
        ref = swap_referencia(self.vig.lineas, self.hora_fin_m)

        def aviso(cond, detalle=""):
            if cond not in condiciones:
                condiciones[cond] = ahora
                self.log(f"tanda={n} aviso={cond}{detalle}")

        if any(x["abortar"] for x in self.vig.lineas):
            aviso("abortar")
            return "abortar"
        caido = not self.e.pid_vivo(self.cfg.pid) or any(
            x["t"] is not None and x["t"] > t0 and "pids" in x["campos"]
            and (x["campos"].get("pids") != "1" or x["campos"].get("pid") != str(self.cfg.pid)) for x in nuevas)
        if caido:
            aviso("servicio_caido")
            return "servicio_caido"
        for x in nuevas:
            if x["t"] is not None and x["t"] > t0:
                motivos = criterios_revisar(x, ref)
                if motivos:
                    aviso("revisar_servicio", f" criterio={','.join(motivos)} hora_linea={utc(x['t'])}")
                    break
        if hueco_maximo(self.vig.lineas, t0, ahora) >= SIN_VIGILANCIA_S:
            aviso("sin_vigilancia")
        if es_colgada(ahora - t0, umbral):
            aviso("colgada", f" transcurrido_s={ahora - t0}")
        return None

    def cerrar_tanda(self, n, corrida, carpeta_corrida, codigo, cortada, condiciones, t0, t_fin,
                     esperadas, total, umbral, archivos):
        c = self.cfg
        consola, marca, comprobacion, vig_tanda = archivos
        lineas = lineas_binarias(consola)
        n_abortado = sum(1 for x in lineas if x.startswith(b"Abortado"))
        n_duracion = sum(1 for x in lineas if x.startswith(b"Duracion "))
        n_fin = sum(1 for x in lineas_binarias(os.path.join(carpeta_corrida, "progreso.jsonl"))
                    if b'"evento": "fin"' in x)
        val = leer_validez(os.path.join(carpeta_corrida, "resultados.json"))
        ep = val["esperadas"] if val else None
        rp = val["realizadas"] if val else None
        base_ok = (cortada is None and codigo == 0 and n_fin == 1 and n_abortado == 0 and n_duracion == 1
                   and val is not None and isinstance(ep, int) and not isinstance(ep, bool) and ep == esperadas)
        fallas = []
        if val is not None:
            if not val["3_6"]:
                fallas.append("3_6")
            if val["3_6"] and rp != ep:
                fallas.append("llamadas_explain")
            for campo in ("extra_8_2", "llamadas_identicas", "perfil", "huella_cambiada"):
                if not val[campo]:
                    fallas.append(campo)
            if val["fuente"] != (c.entrega_sha256, c.entrega_sha256):
                fallas.append("fuente")
        estado = estado_tanda(condiciones)
        nombre = f"corrida t{n} {c.nombre}"
        if cortada:
            final = f"{nombre}: PARADA: {cortada}"
        elif not base_ok:
            final = (f"{nombre}: PARADA: salida {codigo}, eventos_fin {n_fin}, abortado {n_abortado}, "
                     f"duracion {n_duracion}, esperadas {ep} de {esperadas}, realizadas {rp}")
        elif fallas:
            final = f"{nombre}: PARADA: " + "; ".join(f"{x}=FALLA" for x in fallas)
        else:
            final = f"{nombre} OK"
        duracion = t_fin - t0
        lineas_val = [f"{k}={'OK' if val[k] else 'FALLA'}" for k in
                      ("extra_8_2", "llamadas_identicas", "3_6", "perfil", "huella_cambiada")] if val else ["validez=ilegible"]
        if val:
            lineas_val.append(f"fuente={'OK' if 'fuente' not in fallas else 'FALLA'}")
            lineas_val.append(f"razon_mse={val['razon_mse']}")
            lineas_val.append(f"duracion_piloto_s={val['duracion_piloto_s']}")
        escribir_nuevo(marca, [f"hora_fin_t{n}={utc(t_fin)}", final])
        escribir_nuevo(comprobacion, [
            f"salida={codigo} eventos_fin={n_fin} abortado={n_abortado} duracion={n_duracion}",
            f"esperadas_orquestador={esperadas}", f"esperadas_piloto={ep}", f"realizadas_piloto={rp}", *lineas_val,
            f"hora_inicio_t{n}={utc(t0)}", f"hora_limite_colgada={utc(t0 + umbral)}", f"duracion_t{n}_s={duracion}",
            f"estimacion_t{n}_s={total:.0f}", f"razon_frente_a_la_estimacion={duracion / total:.3f}",
            "condiciones=" + (",".join(sorted(condiciones)) or "ninguna"), f"estado={estado}", final])
        huella_et = "ninguna"
        escrito = False
        if base_ok:
            salida_et = os.path.join(os.path.dirname(marca), et.nombre_salida(n))
            try:
                huella_et = et.escribir_estado_tanda("cadena", n, estado, carpeta_corrida, list(archivos), salida_et)
                escrito = True
            except ValueError:
                huella_et = "FALLA"
        h_res = sha256_archivo(os.path.join(carpeta_corrida, "resultados.json")) if val is not None else "ninguna"
        sigue_por_val = not [x for x in fallas if x != "3_6"]
        sigue = base_ok and escrito and estado == "completa" and sigue_por_val
        self.log(f"tanda={n} fin salida={codigo} base={'OK' if base_ok else 'FALLA'} esperadas={esperadas} "
                 f"esperadas_piloto={ep} realizadas={rp} " + " ".join(lineas_val[:7])
                 + f" duracion_s={duracion} condiciones={','.join(sorted(condiciones)) or 'ninguna'} "
                 f"estado={estado if base_ok else 'sin_estado_tanda'} estado_tanda={huella_et} resultados={h_res} "
                 f"veredicto={'OK' if final.endswith(' OK') and estado == 'completa' else 'PARADA'}")
        if estado == "revisar_servicio" and base_ok:
            self.log(f"tanda={n} marcada_para_parte_c motivo=revisar_servicio")
        if cortada:
            motivo = f"tanda={n} {cortada}"
        elif not base_ok:
            motivo = f"tanda={n} base=FALLA"
        elif not escrito:
            motivo = f"tanda={n} estado_tanda=FALLA"
        else:
            partes = ([estado] if estado != "completa" else []) + [f"{x}=FALLA" for x in fallas]
            motivo = f"tanda={n} " + " ".join(partes) if partes else None
        return sigue, motivo

    # -- secuencia -------------------------------------------------------------
    def correr(self):
        try:
            return self._correr()
        except Terminado:
            self.log("terminado_por_senal")
            return self._parar(["terminado_por_senal"])
        except Exception as e:  # noqa: BLE001: se registra solo el tipo, sin mensajes
            self.log(f"error_interno tipo={type(e).__name__}")
            return self._parar(["error_interno"])
        finally:
            self.log.cerrar()

    def _parar(self, motivos):
        if self.proc is not None and self.proc.poll() is None:
            terminar(self.e, self.proc)
            self.log("subproceso_terminado")
        return self.final(motivos)

    def final(self, motivos):
        if motivos:
            self.log(f"cadena {self.cfg.nombre}: PARADA: {'; '.join(motivos)}")
            return 1
        self.log(f"cadena {self.cfg.nombre} OK")
        return 0

    def _correr(self):
        c = self.cfg
        self.t_inicio = int(self.e.ahora())
        tandas = ";".join(f"{n}:{','.join(ids)}" for n, ids in c.tandas)
        self.log(f"inicio formato={FORMATO} serie={c.serie} sesion={c.sesion} fecha={c.fecha} modelo={c.modelo} "
                 f"dispositivo={c.dispositivo} ensayo={'si' if c.ensayo else 'no'} tandas={tandas} "
                 f"python={'.'.join(map(str, sys.version_info[:3]))} tabla_sesion={c.tabla_sha256} "
                 f"decision_s1={c.decision_s1_sha256} m_s1={c.m_s1}")
        if self.previas():
            return self.final(["previas de la sesion"])
        if not self.anclaje():
            return self.final(["anclaje: la sesion no corre (3.7)"])
        if not self.medicion():
            return self.final(["M corta: la sesion no sigue"])
        motivos = []
        for i, (n, ids) in enumerate(c.tandas):
            fallas = self.previas(n, primera=i == 0)
            if fallas:
                self.log(f"tanda={n} no_lanzada motivo={','.join(fallas)}")
                motivos.append(f"tanda={n} no_lanzada")
                for m, _ in c.tandas[i + 1:]:
                    self.log(f"tanda={m} no_lanzada motivo=cadena_detenida")
                break
            sigue, motivo = self.tanda(n, ids)
            if motivo:
                motivos.append(motivo)
            if not sigue:
                for m, _ in c.tandas[i + 1:]:
                    self.log(f"tanda={m} no_lanzada motivo=cadena_detenida")
                break
        return self.final(motivos)


# ---------------------------------------------------------------------------
# Argumentos
# ---------------------------------------------------------------------------
def construir_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serie", required=True, help="serie (exp-c1)")
    ap.add_argument("--sesion", required=True, help="sesion (s2, s3, ...)")
    ap.add_argument("--fecha", required=True, help="fecha UTC de la sesion, AAAA-MM-DD (la de hoy)")
    ap.add_argument("--tanda", nargs="+", action="append", required=True, metavar="N_O_ID",
                    help="N ID [ID ...]: una o dos tandas consecutivas; juntas, los ids de pares_orden de la "
                         "tabla de la sesion, y cada una en su orden relativo")
    ap.add_argument("--tabla-sesion", nargs=2, required=True, metavar=("RUTA", "SHA256"))
    ap.add_argument("--decision-s1", nargs=2, required=True, metavar=("RUTA", "SHA256"),
                    help="decision-m.json de S1 (la m de B2-P5)")
    ap.add_argument("--frase", nargs=2, required=True, metavar=("RUTA", "SHA256"), help="frase de M")
    ap.add_argument("--termino", required=True, help="termino de la frase de M")
    ap.add_argument("--entrada", required=True, help="entrega en <clon>/data/entregas/")
    ap.add_argument("--huellas", required=True, help="archivo con la linea 4 de HUELLAS")
    ap.add_argument("--entrega-sha256", required=True)
    ap.add_argument("--carpeta-700", required=True, help="carpeta 700 de la entrega")
    ap.add_argument("--excluida-tm", action="append", default=None, metavar="RUTA",
                    help="ruta que debe estar excluida de Time Machine; repetible")
    ap.add_argument("--vigilancia", required=True, help="archivo que escribe la vigilancia")
    ap.add_argument("--pid-servicio", type=int, required=True)
    ap.add_argument("--base-url", required=True, help="http://127.0.0.1:<puerto>")
    ap.add_argument("--modelo", choices=tuple(v3.MODELOS), required=True)
    ap.add_argument("--dispositivo", choices=v3.DISPOSITIVOS, required=True,
                    help="mps con 7b; cpu con --ensayo; cuda con 7b (NO VERIFICADO, sin pmset ni tmutil)")
    ap.add_argument("--tolerancia-prefijo", choices=TOLERANCIAS, required=True)
    ap.add_argument("--disco-min-gb", type=int, required=True)
    ap.add_argument("--sufijo", default=None, help="r2 para una tanda repetida (sola)")
    ap.add_argument("--ensayo", action="store_true", help="ensayo en el 1.5B en CPU (WSL)")
    return ap


class Config:
    pass


def validar(ap, args, entorno):
    """Config validada; ap.error (codigo 2) si algo no cuadra. Los mensajes no llevan rutas."""
    c = Config()
    if sys.version_info[:2] < PYTHON_MINIMO:
        ap.error("se requiere Python 3.10 o posterior")
    if not PATRON_SERIE.match(args.serie) or not PATRON_SESION.match(args.sesion):
        ap.error("--serie o --sesion fuera de patron")
    c.serie, c.sesion = args.serie, args.sesion
    c.nombre = f"{args.serie}-{args.sesion}"
    if not mm.PATRON_NOMBRE.match(c.nombre):
        ap.error("el nombre de M (<serie>-<sesion>) no cumple el patron de medicion_m_v3")
    if not PATRON_FECHA.match(args.fecha) or args.fecha != time.strftime("%Y-%m-%d", time.gmtime(entorno.ahora())):
        ap.error("--fecha debe ser la fecha UTC de hoy")
    c.fecha = args.fecha
    tandas, vistos = [], set()
    for t in args.tanda:
        if len(t) < 2 or not PATRON_TANDA.match(t[0]):
            ap.error("--tanda exige N y al menos un ID")
        ids = tuple(t[1:])
        if any(not mm.PATRON_ID_PAR.match(i) for i in ids) or len(set(ids)) != len(ids) or vistos & set(ids):
            ap.error("--tanda: ids invalidos o repetidos")
        vistos |= set(ids)
        tandas.append((int(t[0]), ids))
    if len(tandas) not in (1, 2) or any(b[0] != a[0] + 1 for a, b in zip(tandas, tandas[1:])):
        ap.error("--tanda: una o dos tandas consecutivas")
    c.tandas = tandas
    if args.sufijo is not None and (not PATRON_SUFIJO.match(args.sufijo) or len(tandas) != 1):
        ap.error("--sufijo: r2 a r9, solo con una tanda")
    c.sufijo = args.sufijo
    c.ensayo = args.ensayo
    if args.dispositivo == "cuda":
        if args.ensayo or args.modelo != MODELO_CUDA[0]:
            ap.error("--dispositivo cuda (NO VERIFICADO) exige --modelo 7b, sin --ensayo")
    elif (args.modelo, args.dispositivo) != MODELO_POR_MODO[args.ensayo]:
        ap.error("--ensayo exige --modelo 1.5b --dispositivo cpu; sin --ensayo, 7b y mps")
    c.modelo, c.dispositivo, c.tolerancia = args.modelo, args.dispositivo, args.tolerancia_prefijo
    for nombre, (ruta, h) in (("--tabla-sesion", args.tabla_sesion), ("--decision-s1", args.decision_s1),
                              ("--frase", args.frase)):
        if not v3.PATRON_SHA256.match(h):
            ap.error(f"{nombre}: huella no valida")
    try:
        datos, _ = mm.leer_con_huella(args.tabla_sesion[0], args.tabla_sesion[1])
        c.tabla_obj = json.loads(datos.decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        ap.error("--tabla-sesion: ilegible o con otra huella")
    # Tandas frente a la tabla por conjunto, no por orden (PR 3): los ids de todas las tandas son
    # exactamente los de pares_orden y cada tanda sigue el orden relativo de pares_orden (el de la
    # entrega, en que corre el piloto, piloto_m1_v3.comprobar_orden_v3). Es la comprobacion de M con
    # --tanda, con la misma funcion (medicion_m_v3.comprobar_tabla, exacta). Las tablas de sesion llevan
    # los pares en el orden de la entrega con los centinelas al final: con dos tandas quedan intercalados.
    if not isinstance(c.tabla_obj, dict) or not isinstance(c.tabla_obj.get("pares"), dict):
        ap.error("--tabla-sesion: sin pares")
    try:
        mm.comprobar_tabla(c.tabla_obj, [(f"C{n}", ids) for n, ids in tandas], True)
    except (ValueError, TypeError):
        ap.error("--tanda: los ids no son los de pares_orden de la tabla de la sesion, o una tanda no sigue "
                 "su orden")
    c.tabla, c.tabla_sha256 = os.path.abspath(args.tabla_sesion[0]), args.tabla_sesion[1]
    try:
        c.m_s1 = v3.leer_decision_m(args.decision_s1[0], args.decision_s1[1])["m"]
    except (OSError, ValueError):
        ap.error("--decision-s1: ilegible o con otra huella")
    c.decision_s1_sha256 = args.decision_s1[1]
    c.frase, c.frase_sha256, c.termino = os.path.abspath(args.frase[0]), args.frase[1], args.termino
    if not v3.PATRON_SHA256.match(args.entrega_sha256):
        ap.error("--entrega-sha256: huella no valida")
    c.entrega_sha256 = args.entrega_sha256
    c.entrada, c.huellas = os.path.abspath(args.entrada), os.path.abspath(args.huellas)
    if not os.path.isfile(c.entrada) or not os.path.isfile(c.huellas):
        ap.error("--entrada o --huellas no existe")
    if not dentro(c.entrada, entorno.raiz):
        ap.error("--entrada debe estar dentro del clon (P27)")
    c.carpeta_700 = os.path.abspath(args.carpeta_700)
    try:
        modo = stat.S_IMODE(os.stat(c.carpeta_700).st_mode)
    except OSError:
        ap.error("--carpeta-700 no existe")
    if not os.path.isdir(c.carpeta_700) or modo != 0o700:
        ap.error("--carpeta-700 debe ser una carpeta con permisos 700")
    if not c.ensayo and not all(dentro(x, c.carpeta_700) for x in (c.entrada, c.huellas, entorno.raiz)):
        ap.error("la entrega, la linea de HUELLAS y el clon deben estar dentro de --carpeta-700 (A-2)")
    tm = args.excluida_tm or []
    if c.ensayo and tm:
        ap.error("--excluida-tm no se admite con --ensayo")
    if c.dispositivo == "cuda" and tm:
        ap.error("--excluida-tm no se admite con --dispositivo cuda (Time Machine es de macOS)")
    if not c.ensayo and c.dispositivo != "cuda" and not tm:
        ap.error("se requiere al menos un --excluida-tm (D5)")
    if any(not os.path.exists(x) for x in tm) or len({os.path.realpath(x) for x in tm}) != len(tm):
        ap.error("--excluida-tm: rutas inexistentes o repetidas")
    c.excluidas_tm = [os.path.abspath(x) for x in tm]
    c.vigilancia = os.path.abspath(args.vigilancia)
    if args.pid_servicio <= 0 or args.disco_min_gb < 1:
        ap.error("--pid-servicio y --disco-min-gb deben ser positivos")
    c.pid, c.disco_min_gb = args.pid_servicio, args.disco_min_gb
    u = urllib.parse.urlsplit(args.base_url)
    try:
        puerto = u.port
    except ValueError:
        puerto = None
    if u.scheme != "http" or not u.hostname or puerto is None:
        ap.error("--base-url: http://<host>:<puerto>")
    c.base_url, c.puerto = args.base_url.rstrip("/"), puerto
    c.carpeta_sesion = os.path.join(c.carpeta_700, f"sesion-{c.sesion}-{c.fecha}")
    return c


def orquestar(argv=None, entorno=None):
    entorno = entorno or Entorno()
    ap = construir_parser()
    args = ap.parse_args(argv)
    cfg = validar(ap, args, entorno)
    try:
        os.mkdir(cfg.carpeta_sesion, 0o700)
    except FileExistsError:
        ap.error("la carpeta de la sesion ya existe; no se sobrescribe")
    return Sesion(cfg, entorno).correr()


def _senal(signum, frame):
    raise Terminado()


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    signal.signal(signal.SIGTERM, _senal)
    sys.exit(orquestar(argv))


if __name__ == "__main__":
    main()
