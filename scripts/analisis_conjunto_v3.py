"""
Analisis del conjunto con el criterio v3-2026-10-30 (plan v2 de la Parte B, seccion 2; D7 de la
bitacora 58.7): umbral calculado de 4.2 (F1 directa y F2 de modelo, se usa la mas alta, F3), nivel
familia de 5.3 (F4, binomial con Holm y 9.9) y nivel par de 5.4 (F5, Benjamini-Hochberg al 10 %),
sobre los resultados.json de todas las tandas del conjunto (9.3), con los centinelas fuera (7.5).

Nucleo estadistico: aritmetica exacta con Fraction y enteros. Donde el valor no es racional (limite
de Clopper-Pearson, cuantil de la t y raiz cuadrada) se acota por arriba con un diadico y el redondeo
queda declarado (B2-P15): t hacia arriba a 2^-40; raiz y p_CP hacia arriba a 2^-64. Ninguna decision
depende de una comparacion en coma flotante.

Entradas: --resultados RUTA SHA256 por tanda (en orden de tanda), --estado-tanda RUTA SHA256 por
tanda (uno por cada --resultados, en el mismo orden; esquema estado-tanda-v1 de estado_tanda_v3.py),
--conjunto (los 29 de D0), --centinelas (C101 C102 C104), --k, --tandas-declaradas, --entrega-sha256,
--acepta-tanda N REFERENCIA (B2-P4) y --ensayo 1.5b (B2-A1). Cada archivo se lee una vez en binario y
su huella se comprueba antes de interpretarlo. Los resultados.json traen textos de la DB: este script
nunca los imprime ni los copia a la salida; solo numeros, ids, claves y huellas.

Negativas (codigo 2, sin salida; plan v2, 2.3): N0 estructura (JSON invalido o sin las claves que se
leen), N1 huella, N2 par del conjunto repetido o archivo repetido, N3 par fuera del conjunto, N4
centinela en el conjunto o rol incoherente, N5 K, N6 nulas sin cuentas, N7 PARADA 3.6, N8 mas tandas
que las declaradas, N9 conjunto incompleto, N10 tanda sin centinela o con mas de uno, N11 modelo
(health del 7B; del 1.5B con --ensayo), N12 criterio, N13 entrega, N14 llamadas distintas, N15 8.2,
N16 perfil, N17 centinela en revisar sin --acepta-tanda, N18 m distinto entre tandas.
Estado-tanda (plan del PR 1b, 4.2; nota N3 del plan v2, 59.6): N19 falta, sobra o se repite un
estado-tanda (mismo archivo o misma huella), N20 su huella, N21 esquema no exacto (tambien una clave
repetida en cualquier objeto, solo en el estado-tanda; PARADA C del PR 1b), N22 tanda
distinta de su posicion, N23 archivos.resultados.sha256 distinto de la huella del --resultados de
esa tanda, N24 estado distinto de completa sin --acepta-tanda. Por tanda, el orden es N1, N0, N20,
N21, N22, N23 y luego N12 ... N10; N19 va antes de leer nada (tras N8 y N2) y N24 al final.

Un solo --acepta-tanda por tanda cubre sus dos motivos: centinela en revisar (N17, solo con todas
las tandas) y estado distinto de completa (N24, siempre). Ambos quedan por tanda en estados_tanda.

Plan v2, enmienda 1 (14 nov): N2 se aplica a los ids de --conjunto (ninguno en dos tandas ni dos
veces en una) y al mismo archivo o la misma huella pasados dos veces. Un id de --centinelas puede
repetirse entre tandas, como fija D2 (C101, C104, C102, C104 y C101); dentro de una tanda lo controla
N10 (exactamente uno).

Con menos tandas que las declaradas (B0-5) solo hay avance descriptivo: pasan N1 a N7, N10 a N16,
N18 (nota 1 de la aprobacion) y N19 a N24; N17 no. Con --ensayo la salida es siempre "tipo":
"ensayo", y N19 a N24 tambien se aplican.

Uso, desde la raiz del repo:
    python3 scripts/analisis_conjunto_v3.py \\
        --resultados <tanda 1>/resultados.json <sha256> --estado-tanda <...>/estado-tanda-1.json <sha256> ... \\
        --conjunto N101 ... N128 R101 --centinelas C101 C102 C104 --k 8 --tandas-declaradas 5 \\
        --entrega-sha256 <sha256> [--acepta-tanda N <referencia>] ... [--ensayo 1.5b] --salida <analisis.json>
"""

import argparse
import collections
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from fractions import Fraction as Fr

import estado_tanda_v3 as et
import piloto_m1_v3 as v3

ALFA = Fr(1, 20)            # 4.2 y 5.3: 5 %
ALFA_BH = Fr(1, 10)         # 5.4: 10 %
BITS_P = 64                 # p_CP y raiz: diadicos de 2^-64 (B2-P15)
BITS_T = 40                 # cuantil de la t: diadico de 2^-40 (B2-P15)


# ---------------------------------------------------------------------------
# Binomiales y R(c; p)
# ---------------------------------------------------------------------------
def pmf_binomial(k, p):
    """[P(X = i)] para X ~ Bin(k, p), exacto."""
    p = Fr(p)
    return [math.comb(k, i) * p ** i * (1 - p) ** (k - i) for i in range(k + 1)]


def riesgo(c, p, k=8):
    """R(c; p) = P(X - Y >= c), X e Y ~ Bin(k, p) independientes (B0, F2), exacto."""
    f = pmf_binomial(k, p)
    return sum((f[x] * f[y] for x in range(k + 1) for y in range(k + 1) if x - y >= c), Fr(0))


def binomial_cola_superior(n, q, s):
    """P(Bin(n, q) >= s), exacto (F4)."""
    if s <= 0:
        return Fr(1)
    if s > n:
        return Fr(0)
    q = Fr(q)
    return sum((math.comb(n, j) * q ** j * (1 - q) ** (n - j) for j in range(s, n + 1)), Fr(0))


def cdf_binomial_cumple(n, x, a, bits=BITS_P):
    """P(Bin(n, a / 2^bits) <= x) >= 1/20, con comparacion entera exacta:
    20 * sum_{j<=x} C(n, j) a^j (2^bits - a)^(n - j) >= 2^(bits n)."""
    d = 1 << bits
    b = d - a
    g, a_pot = 0, 1
    for j in range(x + 1):              # g_j = g_{j-1} b + C(n, j) a^j = sum_{i<=j} C(n,i) a^i b^(j-i)
        g = g * b + math.comb(n, j) * a_pot
        a_pot *= a
    return 20 * g * b ** (n - x) >= 1 << (bits * n)


def clopper_pearson_superior(x, n, bits=BITS_P):
    """Limite superior Clopper-Pearson al 95 %, una cola, de x/n (F2): el mayor p con
    P(Bin(n, p) <= x) >= 0.05. Devuelve (lo, hi) diadicos con hi - lo = 2^-bits, lo cumple y hi no;
    p_CP es hi (hacia arriba). Con x >= n, (1, 1)."""
    if n <= 0 or x < 0:
        raise ValueError("Clopper-Pearson exige n > 0 y x >= 0")
    if x >= n:
        return Fr(1), Fr(1)
    lo, hi = 0, 1 << bits               # P(<= x | 0) = 1 cumple; P(<= x | 1) = 0 no cumple
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cdf_binomial_cumple(n, x, mid, bits):
            lo = mid
        else:
            hi = mid
    return Fr(lo, 1 << bits), Fr(hi, 1 << bits)


# ---------------------------------------------------------------------------
# t de Student y raiz
# ---------------------------------------------------------------------------
def t_cdf(t, nu):
    """CDF de la t con nu entero >= 1, forma cerrada (Abramowitz y Stegun 26.7.3 y 26.7.4)."""
    if nu < 1:
        raise ValueError("nu >= 1")
    if t < 0:
        return 1.0 - t_cdf(-t, nu)
    theta = math.atan(t / math.sqrt(nu))
    s, c = math.sin(theta), math.cos(theta)
    if nu % 2 == 1:
        if nu == 1:
            a = 2.0 * theta / math.pi
        else:
            termino = suma = c
            for j in range(1, (nu - 3) // 2 + 1):
                termino *= c * c * (2 * j) / (2 * j + 1)
                suma += termino
            a = 2.0 / math.pi * (theta + s * suma)
    else:
        termino = suma = 1.0
        for j in range(1, (nu - 2) // 2 + 1):
            termino *= c * c * (2 * j - 1) / (2 * j)
            suma += termino
        a = s * suma
    return (1.0 + a) / 2.0


def t_cuantil_95(nu, bits=BITS_T):
    """t(0.95, nu) acotado por arriba: biseccion en coma flotante sobre la CDF y redondeo a
    ceil(t 2^bits) + 1 sobre 2^bits (un paso de margen para el error de coma flotante)."""
    lo, hi = 0.0, 1000.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if t_cdf(mid, nu) >= 0.95:
            hi = mid
        else:
            lo = mid
    return Fr(math.ceil(hi * (1 << bits)) + 1, 1 << bits)


def raiz_arriba(q, bits=BITS_P):
    """Diadico r = s / 2^bits con r >= sqrt(q) y (r - 2^-bits) < sqrt(q) (q racional >= 0)."""
    q = Fr(q)
    if q < 0:
        raise ValueError("raiz de un negativo")
    v = -(-(q.numerator << (2 * bits)) // q.denominator)     # ceil(q 4^bits)
    s = math.isqrt(v)
    if s * s < v:
        s += 1
    return Fr(s, 1 << bits)


# ---------------------------------------------------------------------------
# F1, F2, Holm y BH
# ---------------------------------------------------------------------------
def c_directo(deltas, k=8):
    """F1: para c = 1..k, #{dc >= c} y (# + 1) / (J + 1); c_dir el menor con <= 1/20 (k + 1 si
    ninguno). deltas: dc de las J posiciones nulas."""
    J = len(deltas)
    por_c = []
    for c in range(1, k + 1):
        n = sum(1 for d in deltas if d >= c)
        por_c.append({"c": c, "n_mayor_igual": n, "riesgo": Fr(n + 1, J + 1)})
    c_dir = next((x["c"] for x in por_c if x["riesgo"] <= ALFA), k + 1)
    return {"J": J, "por_c": por_c, "c_dir": c_dir}


def riesgo_empirico(deltas, c):
    """(#{dc >= c} + 1) / (J + 1) (F4 y F5)."""
    return Fr(sum(1 for d in deltas if d >= c) + 1, len(deltas) + 1)


def c_modelo(p_u, k=8):
    """F2: R(c; p_U) para c = 1..k y c_mod, el menor c con R <= 1/20 (k + 1 si ninguno)."""
    r = [{"c": c, "R": riesgo(c, p_u, k)} for c in range(1, k + 1)]
    c_mod = next((x["c"] for x in r if x["R"] <= ALFA), k + 1)
    return {"R": r, "c_mod": c_mod}


def holm(p):
    """Holm sobre {nombre: p}: p ajustada = max_{j<=i} min(1, (m - j + 1) p_(j)), orden (p, nombre)."""
    orden = sorted(p, key=lambda n: (p[n], n))
    m, previo, out = len(orden), Fr(0), {}
    for i, nombre in enumerate(orden):
        previo = max(previo, min(Fr(1), (m - i) * Fr(p[nombre])))
        out[nombre] = previo
    return out


def benjamini_hochberg(p, q=ALFA_BH, m=None):
    """BH (paso hacia arriba) sobre [(id, p)]: mayor k con p_(k) <= k q / m; orden (p, id).
    Devuelve el orden, los umbrales, k y los candidatos."""
    orden = sorted(p, key=lambda x: (x[1], x[0]))
    m = len(orden) if m is None else m
    umbrales = [Fr(i + 1) * Fr(q) / m for i in range(len(orden))]
    k = max((i + 1 for i, (_, pi) in enumerate(orden) if pi <= umbrales[i]), default=0)
    return {"m": m, "q": Fr(q), "orden": [i for i, _ in orden], "umbrales": umbrales, "k": k,
            "candidatos": [i for i, _ in orden[:k]]}


# ---------------------------------------------------------------------------
# Lectura de las tandas
# ---------------------------------------------------------------------------
NOMBRE = "exp-c1"
FORMATO = "analisis-conjunto-v3-2026-11-14"
FONDO_REGISTRADO = Fr(22, 480)
FUENTE_FONDO = "ctrl-v7-7b, bitacora 56.6 (8.11): 22 de 480 descripciones nulas, detector estricto"
C_INFORMATIVO = 3                   # B0-2 y 7.5: c = 3 informativo y de los centinelas
MIN_FAMILIA = 8                     # 9.8
MODELO_LECTURA = "7b"
MODELOS_ENSAYO = ("1.5b",)          # --ensayo (B2-A1)
OPCION_PERFIL = "sin_perfil"        # D3
ESTADO_8_2 = "cumple"               # D4
ROLES_CONTROL = ("control_positivo", "control_nulo")
CLASES_NULA = ("nula_lb", "nula_g3", "nula_extra")
DISTANCIAS = ("cercana", "lejana", "sin_tramo")
PATRON_ID = re.compile(r"^[A-Z][0-9]{3}$")     # F9
MAX_REFERENCIA = 200                # --acepta-tanda: reglas de --motivo-usuario de M
LIMITE_BITS_DECIMAL = 4096          # fracciones mas grandes van en hexadecimal (limite de str de int)
ENMIENDAS = ["plan v2, enmienda 1 (14 nov): N2 solo para los ids de --conjunto y el archivo o la huella "
             "repetidos; un centinela puede repetirse entre tandas (D2); dentro de una tanda, N10",
             "PR 1b (15 nov): la nota N3 del plan v2 lee un estado-tanda por tanda (estado-tanda-v1) en lugar de "
             "estado-cadena.txt; negativas N19 a N24 en lectura, avance y ensayo"]
REDONDEO = {"t": "hacia arriba a 2^-40", "raiz": "hacia arriba a 2^-64", "p_CP": "hacia arriba a 2^-64",
            "regla": "B2-P15"}


class Negativa(Exception):
    """El script se niega a leer: codigo (N0 a N24) y motivo (solo ids, claves y huellas)."""

    def __init__(self, codigo, motivo):
        super().__init__(f"{codigo}: {motivo}")
        self.codigo, self.motivo = codigo, motivo


def _entero(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _numero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fraccion_json(q):
    """Fraccion para la salida: exacta ("a/b", o en hexadecimal si es muy grande) y decimal de 6
    cifras (informativo)."""
    q = Fr(q)
    out = {"decimal": f"{float(q):.6g}"}
    if max(q.numerator.bit_length(), q.denominator.bit_length()) <= LIMITE_BITS_DECIMAL:
        out["exacto"] = f"{q.numerator}/{q.denominator}"
    else:
        out["exacto_hex"] = f"{q.numerator:#x}/{q.denominator:#x}"
    return out


def _json(o):
    if isinstance(o, Fr):
        return fraccion_json(o)
    raise TypeError(f"no serializable: {type(o).__name__}")


def leer_tanda(t, ruta, esperada):
    """N1 y N0: bytes leidos una vez, huella comprobada antes de interpretar."""
    try:
        with open(ruta, "rb") as f:
            datos = f.read()
    except OSError:
        raise Negativa("N1", f"tanda {t}: no se pudo leer {os.path.basename(ruta)}") from None
    real = hashlib.sha256(datos).hexdigest()
    if real != esperada:
        raise Negativa("N1", f"tanda {t}: huella de {os.path.basename(ruta)} = {real}; se esperaba {esperada}")
    try:
        obj = json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Negativa("N0", f"tanda {t}: {os.path.basename(ruta)} no es JSON valido") from None
    if not isinstance(obj, dict):
        raise Negativa("N0", f"tanda {t}: la raiz no es un objeto")
    return obj, real


class ClaveRepetida(ValueError):
    """Un objeto JSON del estado-tanda con una clave repetida (N21)."""


def _sin_claves_repetidas(pares):
    """object_pairs_hook del estado-tanda: rechaza claves repetidas en cualquier nivel (json.loads se
    quedaria con la ultima). Solo para el estado-tanda; resultados.json se lee como antes."""
    claves = [k for k, _ in pares]
    if len(set(claves)) != len(claves):
        raise ClaveRepetida("clave repetida")
    return dict(pares)


def leer_estado_tanda(t, ruta, esperada, sha_resultados):
    """N20, N21, N22 y N23 del estado-tanda de la tanda t: bytes leidos una vez, huella comprobada
    antes de interpretar, esquema exacto con el validador de estado_tanda_v3 (una sola fuente) y cruce
    con la tanda. El motivo solo lleva la tanda, el nombre del archivo, claves y huellas."""
    nombre = os.path.basename(ruta)
    try:
        with open(ruta, "rb") as f:
            datos = f.read()
    except OSError:
        raise Negativa("N20", f"tanda {t}: no se pudo leer {nombre}") from None
    real = hashlib.sha256(datos).hexdigest()
    if real != esperada:
        raise Negativa("N20", f"tanda {t}: huella de {nombre} = {real}; se esperaba {esperada}")
    try:
        obj = json.loads(datos.decode("utf-8"), object_pairs_hook=_sin_claves_repetidas)
    except ClaveRepetida:
        raise Negativa("N21", f"tanda {t}: {nombre} con una clave repetida en un objeto") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Negativa("N21", f"tanda {t}: {nombre} no es JSON UTF-8 valido") from None
    try:
        et.validar_estado_tanda(obj)
    except ValueError as e:
        raise Negativa("N21", f"tanda {t}: {nombre} fuera del esquema {et.ESQUEMA} ({e})") from None
    if obj["tanda"] != t:
        raise Negativa("N22", f"tanda {t}: {nombre} es de la tanda {obj['tanda']}")
    registrada = obj["archivos"]["resultados"]["sha256"]
    if registrada != sha_resultados:
        raise Negativa("N23", f"tanda {t}: {nombre} registra resultados {registrada}; el --resultados de la "
                       f"tanda es {sha_resultados}")
    return {"tanda": t, "archivo": nombre, "sha256": real, "modo": obj["modo"], "estado": obj["estado"],
            "corrida": obj["corrida"]}


def _dic(d, clave, codigo, donde):
    x = d.get(clave) if isinstance(d, dict) else None
    if not isinstance(x, dict):
        raise Negativa(codigo, f"{donde}falta {clave} o no es un objeto")
    return x


def comprobar_modelo(t, r, modelo):
    """N11 (plan v2, 2.4): health frente a MODELOS[modelo] del piloto, mas configuracion_servicio.modelo y
    criterio.capa."""
    m = v3.MODELOS[modelo]
    donde = f"tanda {t}: "
    h = _dic(r, "health", "N11", donde)
    for campo, esperado in (("verbalizer_model", m["verbalizer_model"]),
                            ("reconstructor_model", m["reconstructor_model"]),
                            ("source_model", m["source_model"]), ("d_model", m["d_model"]),
                            ("extraction_layer", m["capa"])):
        if h.get(campo) != esperado or isinstance(h.get(campo), bool):
            raise Negativa("N11", f"{donde}health.{campo} no es el del modelo {modelo}")
    ms = h.get("mse_scale")
    if not _numero(ms) or abs(ms - m["mse_scale"]) > v3.TOLERANCIA_MSE_SCALE * m["mse_scale"]:
        raise Negativa("N11", f"{donde}health.mse_scale no es el del modelo {modelo}")
    if (r.get("configuracion_servicio") or {}).get("modelo") != modelo:
        raise Negativa("N11", f"{donde}configuracion_servicio.modelo no es {modelo}")
    capa = (r.get("criterio") or {}).get("capa")
    if not _entero(capa) or capa != m["capa"]:
        raise Negativa("N11", f"{donde}criterio.capa no es {m['capa']}")


def _cuentas(x, k, codigo, donde):
    campos = ("c_cue", "c_neutro", "n_cue", "n_neutro")
    if not isinstance(x, dict) or not all(_entero(x.get(c)) for c in campos):
        raise Negativa(codigo, f"{donde}cuentas que no son enteras")
    if x["n_cue"] != k or x["n_neutro"] != k:
        raise Negativa(codigo, f"{donde}n_cue o n_neutro distinto de K")
    if not (0 <= x["c_cue"] <= k and 0 <= x["c_neutro"] <= k):
        raise Negativa(codigo, f"{donde}cuentas fuera de 0..K")
    return {c: x[c] for c in campos}


def datos_par(t, p, k):
    """Insumos de un par medido (N5, N6 y N0): Dc en tw, nulas con sus cuentas por brazo, tipo de
    token de tw y la huella del atributo (nunca su valor)."""
    pid = p["id"]
    donde = f"tanda {t}, {pid}: "
    rv3 = (p.get("resumen") or {}).get("v3") if isinstance(p.get("resumen"), dict) else None
    if not isinstance(rv3, dict):
        raise Negativa("N6", f"{donde}sin resumen.v3")
    if not _entero(rv3.get("K")) or rv3["K"] != k:
        raise Negativa("N5", f"{donde}resumen.v3.K distinto de --k")
    est = rv3.get("estricto")
    if not isinstance(est, dict):
        raise Negativa("N6", f"{donde}sin resumen.v3.estricto")
    tw = _cuentas(est.get("tw"), k, "N6", donde + "tw: ")
    nulas_in = est.get("nulas")
    if not isinstance(nulas_in, list) or not nulas_in:
        raise Negativa("N6", f"{donde}sin nulas")
    nulas = []
    for j, x in enumerate(nulas_in):
        c = _cuentas(x, k, "N6", f"{donde}nula {j}: ")
        if x.get("clase") not in CLASES_NULA or x.get("distancia") not in DISTANCIAS or \
                x.get("tipo_token") not in v3.TIPOS_TOKEN:
            raise Negativa("N6", f"{donde}nula {j} con clase, distancia o tipo_token fuera de las del piloto")
        nulas.append({"clase": x["clase"], "distancia": x["distancia"], "tipo_token": x["tipo_token"],
                      "dc": c["c_cue"] - c["c_neutro"], "c": c["c_cue"] + c["c_neutro"],
                      "n": c["n_cue"] + c["n_neutro"]})
    tipos_tw = {}
    for b in v3.BRAZOS:
        plan = ((((p.get("brazos") or {}).get(b) or {}).get("v3") or {}).get("plan") or {})
        tipo = plan.get("tipo_token_tw") if isinstance(plan, dict) else None
        if tipo not in v3.TIPOS_TOKEN:
            raise Negativa("N0", f"{donde}falta brazos.{b}.v3.plan.tipo_token_tw")
        tipos_tw[b] = tipo
    atributo = json.dumps(p.get("atributo"), ensure_ascii=False, sort_keys=True).encode("utf-8")
    return {"id": pid, "rol": p.get("rol"), "tanda": t, "familia": pid[0], "dc_tw": tw["c_cue"] - tw["c_neutro"],
            "nulas": nulas, "x": sum(x["c"] for x in nulas), "N": sum(x["n"] for x in nulas),
            "numerico": any(v != "palabra" for v in tipos_tw.values()), "tipos_tw": tipos_tw,
            "atributo_huella": hashlib.sha256(atributo).hexdigest()[:16]}


def validar_tanda(t, r, ctx):
    """N12, N11, N13, N5, N16, N14, N15, N7, N3, N4, N6 y N10 de una tanda, en ese orden."""
    k, donde = ctx["k"], f"tanda {t}: "
    if r.get("criterio_version") != v3.CRITERIO_V3:
        raise Negativa("N12", f"{donde}criterio_version distinto de {v3.CRITERIO_V3}")
    comprobar_modelo(t, r, ctx["modelo"])
    fuente = _dic(r, "fuente", "N13", donde)
    if r.get("huella_cambiada") is not False:
        raise Negativa("N13", f"{donde}huella_cambiada no es false")
    for campo in ("sha256", "sha256_final"):
        if fuente.get(campo) != ctx["entrega"]:
            raise Negativa("N13", f"{donde}fuente.{campo} distinta de --entrega-sha256")
    opciones = _dic(r, "opciones_v3", "N0", donde)
    if not _entero(r.get("K")) or r["K"] != k:
        raise Negativa("N5", f"{donde}K distinto de --k")
    if not _entero(opciones.get("K")) or opciones["K"] != k:
        raise Negativa("N5", f"{donde}opciones_v3.K distinto de --k")
    dm = opciones.get("decision_m")
    if not isinstance(dm, dict) or dm.get("opcion") != OPCION_PERFIL:
        raise Negativa("N16", f"{donde}sin decision_m con opcion {OPCION_PERFIL} (D3)")
    if not _entero(dm.get("m")):
        raise Negativa("N0", f"{donde}decision_m.m no es entero")
    validez = _dic(r, "validez_v3", "N0", donde)
    if validez.get("llamadas_identicas") is not True:
        raise Negativa("N14", f"{donde}validez_v3.llamadas_identicas no es true (D4)")
    if (validez.get("llamada_extra_8_2") or {}).get("estado") != ESTADO_8_2:
        raise Negativa("N15", f"{donde}llamada_extra_8_2.estado no es {ESTADO_8_2} (D4)")
    if validez.get("3_6_cumple") is not True:
        raise Negativa("N7", f"{donde}validez_v3.3_6_cumple no es true (9.1)")
    pares = r.get("pares")
    if not isinstance(pares, list):
        raise Negativa("N0", f"{donde}falta pares")
    del_conjunto, centinelas = [], []
    for p in pares:
        pid = p.get("id") if isinstance(p, dict) else None
        if not isinstance(pid, str) or not PATRON_ID.match(pid):
            raise Negativa("N3", f"{donde}un par con id de formato invalido")
        if pid not in ctx["conjunto"] and pid not in ctx["centinelas"]:
            raise Negativa("N3", f"{donde}{pid} no esta en --conjunto ni en --centinelas")
        rol = p.get("rol")
        if pid in ctx["conjunto"] and rol in ROLES_CONTROL:
            raise Negativa("N4", f"{donde}{pid} del conjunto con rol de control")
        if pid in ctx["centinelas"] and rol not in ROLES_CONTROL:
            raise Negativa("N4", f"{donde}centinela {pid} sin rol de control")
        if p.get("parada") == "3.6":
            raise Negativa("N7", f"{donde}{pid} con PARADA 3.6 (9.1: la tanda se repite completa)")
        if p.get("parada") is not None:
            raise Negativa("N0", f"{donde}{pid} con una parada desconocida")
        (del_conjunto if pid in ctx["conjunto"] else centinelas).append(datos_par(t, p, k))
    if len(centinelas) != 1:
        raise Negativa("N10", f"{donde}{len(centinelas)} centinelas; se requiere exactamente uno (7.5)")
    razon = (r.get("comprobacion_razon_mse") or {}).get("estado")
    return {"tanda": t, "pares": del_conjunto, "centinela": centinelas[0], "m": dm["m"],
            "razon_mse": razon if razon in ("comprobada", "no_comprobada") else "sin_dato"}


def estado_centinela(c, k):
    """9.2 con el respaldo de 7.5: un positivo supera c = 3 y un nulo queda por debajo."""
    umbral = v3.RESPALDO_V3[k]["c"]
    cumple = c["dc_tw"] >= umbral if c["rol"] == "control_positivo" else c["dc_tw"] < umbral
    return "cumple" if cumple else "revisar"


def nivel_familia(pares, c, q_u):
    """F4: por familia (prefijo del id, D1), n_F, S_F y n_F q_U; con >= 8 pares (9.8), p_F y Holm."""
    grupos = collections.defaultdict(list)
    for p in pares:
        grupos[p["familia"]].append(p)
    probadas, descriptivas = {}, {}
    for f in sorted(grupos):
        ps = grupos[f]
        sobre = [p["id"] for p in ps if p["dc_tw"] >= c]
        x = {"n_F": len(ps), "S_F": len(sobre), "ids_sobre_c": sobre, "esperados_por_azar": len(ps) * q_u}
        if len(ps) >= MIN_FAMILIA:
            x["p_F"] = binomial_cola_superior(len(ps), q_u, len(sobre))
            probadas[f] = x
        else:
            descriptivas[f] = x
    ajustadas = holm({f: x["p_F"] for f, x in probadas.items()})
    for f, x in probadas.items():
        x["p_F_holm"] = ajustadas[f]
        x["significativa"] = ajustadas[f] <= ALFA
    nota = ("una familia probada: Holm sin efecto (declarado, 5.3)" if len(probadas) == 1
            else f"{len(probadas)} familias probadas: Holm")
    return {"probadas": probadas, "descriptivas": descriptivas, "holm": nota}


def conclusiones(nivel):
    return {f: x["significativa"] for f, x in nivel["probadas"].items()}


def cambia(a, b):
    """True si alguna familia probada en a cambia de conclusion (o deja de probarse) en b."""
    ca, cb = conclusiones(a), conclusiones(b)
    return any(cb.get(f) != v for f, v in ca.items()) or any(f not in ca for f in cb)


def calcular(pares, k):
    """F1 a F5, c = 3 informativo y fondo (lectura completa)."""
    deltas = [x["dc"] for p in pares for x in p["nulas"]]
    n, sx, sn = len(pares), sum(p["x"] for p in pares), sum(p["N"] for p in pares)
    f1 = c_directo(deltas, k)
    p_lo, p_hi = clopper_pearson_superior(sx, sn)
    ps = [Fr(p["x"], p["N"]) for p in pares]
    p_bar = sum(ps, Fr(0)) / n
    if n >= 2:
        s2 = sum(((pi - p_bar) ** 2 for pi in ps), Fr(0)) / (n - 1)
        t = t_cuantil_95(n - 1)
        raiz = raiz_arriba(s2 / n)
        p_par = min(Fr(1), p_bar + t * raiz)
        p_u = max(p_hi, p_par)
    else:
        s2 = t = raiz = p_par = None
        p_u = p_hi
    f2 = c_modelo(p_u, k)
    faltan = []
    if sn < v3.MINIMO_DESCRIPCIONES_NULAS:
        faltan.append(f"{sn} descripciones nulas < {v3.MINIMO_DESCRIPCIONES_NULAS}")
    if n < v3.MINIMO_PARES_UMBRAL:
        faltan.append(f"{n} pares < {v3.MINIMO_PARES_UMBRAL}")
    if faltan:
        c, regla, motivo = v3.RESPALDO_V3[k]["c"], "4.4", "4.3: " + "; ".join(faltan)
    else:
        c, regla = max(f1["c_dir"], f2["c_mod"]), "4.2"
        motivo = f"4.2: c = max(c_dir {f1['c_dir']}, c_mod {f2['c_mod']}); sin piso (B0-2)"
    q_u = max(riesgo(c, p_u, k), riesgo_empirico(deltas, c))
    con = nivel_familia(pares, c, q_u)
    sin = nivel_familia([p for p in pares if not p["numerico"]], c, q_u)     # B2-P2: c y q_U del conjunto
    p_i = {}
    for p in pares:
        d = p["dc_tw"]
        p_i[p["id"]] = max(riesgo(d, p_u, k), riesgo_empirico(deltas, d)) if d >= 1 else Fr(1)
    bh = benjamini_hochberg(list(p_i.items()), ALFA_BH, m=n)
    q_u3 = max(riesgo(C_INFORMATIVO, p_u, k), riesgo_empirico(deltas, C_INFORMATIVO))
    con3 = nivel_familia(pares, C_INFORMATIVO, q_u3)
    fondo = {"observado": Fr(sx, sn), "registrado": FONDO_REGISTRADO, "fuente_registrado": FUENTE_FONDO,
             "cociente_observado_registrado": Fr(sx, sn) / FONDO_REGISTRADO, "por_distancia": {}}
    for dist in DISTANCIAS:
        sel = [x for p in pares for x in p["nulas"] if x["distancia"] == dist]
        c_d, n_d = sum(x["c"] for x in sel), sum(x["n"] for x in sel)
        fondo["por_distancia"][dist] = {"descripciones": n_d, "con_deteccion": c_d,
                                        "tasa": Fr(c_d, n_d) if n_d else None}
    histograma = collections.Counter(deltas)
    no_palabra = collections.Counter(x["clase"] for p in pares for x in p["nulas"] if x["tipo_token"] != "palabra")
    return {
        "insumos": {"n": n, "J": len(deltas), "suma_x": sx, "suma_N": sn,
                    "histograma_dc_nulas": {str(d): histograma[d] for d in sorted(histograma)},
                    "nulas_no_palabra": {"total": sum(no_palabra.values()),
                                         "por_clase": {c_: no_palabra[c_] for c_ in CLASES_NULA}},
                    "pares": [{"id": p["id"], "tanda": p["tanda"], "familia": p["familia"], "numerico": p["numerico"],
                               "dc_tw": p["dc_tw"], "x": p["x"], "N": p["N"], "nulas": len(p["nulas"])}
                              for p in pares]},
        "f1": f1,
        "f2": {"p_CP": p_hi, "p_CP_intervalo": [p_lo, p_hi], "p_media": p_bar, "s2": s2, "t_0_95": t,
               "s_sobre_raiz_n": raiz, "p_par": p_par, "p_U": p_u, "R": f2["R"], "c_mod": f2["c_mod"]},
        "f3": {"c": c, "regla": regla, "motivo": motivo, "minimo_descripciones": v3.MINIMO_DESCRIPCIONES_NULAS,
               "minimo_pares": v3.MINIMO_PARES_UMBRAL},
        "f4": {"q_U": q_u, "con_numericos": con, "sin_numericos": sin, "principal": "con_numericos (9.9)",
               "pares_numericos": [p["id"] for p in pares if p["numerico"]], "cambia_conclusion": cambia(con, sin)},
        "f5": {"p_i": p_i, "bh": bh, "esperados_por_azar": n * q_u},
        "c3_informativo": {"c": C_INFORMATIVO, "decide": False, "R": riesgo(C_INFORMATIVO, p_u, k), "q_U": q_u3,
                           "familias": con3, "cambia_conclusion": cambia(con, con3)},
        "fondo": fondo,
        "avisos": {"c_igual_1": c == 1, "nulas_no_palabra": sum(no_palabra.values())},
    }


def avance(pares):
    """B0-5: pares sobre c = 3, sin valores p ni F1 a F5."""
    sobre = [p["id"] for p in pares if p["dc_tw"] >= C_INFORMATIVO]
    return {"aviso": "avance descriptivo: no es la lectura (B0-5); sin valores p ni F1 a F5",
            "c": C_INFORMATIVO, "pares": [{"id": p["id"], "tanda": p["tanda"], "dc_tw": p["dc_tw"],
                                           "sobre_c3": p["dc_tw"] >= C_INFORMATIVO} for p in pares],
            "n_pares": len(pares), "n_sobre_c3": len(sobre), "ids_sobre_c3": sobre}


def analizar(args):
    """Lee y valida todas las tandas y arma la salida (sin escribirla). Negativa si algo no cuadra."""
    conjunto, centinelas = list(args.conjunto), list(args.centinelas)
    comun = sorted(set(conjunto) & set(centinelas))
    if comun:
        raise Negativa("N4", f"centinelas dentro del conjunto: {' '.join(comun)}")
    if len(args.resultados) > args.tandas_declaradas:
        raise Negativa("N8", f"{len(args.resultados)} tandas > {args.tandas_declaradas} declaradas")
    rutas = [os.path.realpath(r) for r, _ in args.resultados]
    huellas = [h for _, h in args.resultados]
    for nombre, lista in (("archivo", rutas), ("huella", huellas)):
        for i, x in enumerate(lista):
            if x in lista[:i]:
                raise Negativa("N2", f"el mismo {nombre} en las tandas {lista.index(x) + 1} y {i + 1}")
    if len(args.estado_tanda) != len(args.resultados):
        raise Negativa("N19", f"{len(args.estado_tanda)} --estado-tanda para {len(args.resultados)} --resultados; "
                       "se requiere uno por tanda")
    rutas_e = [os.path.realpath(r) for r, _ in args.estado_tanda]
    huellas_e = [h for _, h in args.estado_tanda]
    for frase, lista in (("el mismo archivo", rutas_e), ("la misma huella", huellas_e)):
        for i, x in enumerate(lista):
            if x in lista[:i]:
                raise Negativa("N19", f"{frase} de estado-tanda en las tandas {lista.index(x) + 1} y {i + 1}")
    k = args.k
    modelo = args.ensayo or MODELO_LECTURA
    ctx = {"k": k, "modelo": modelo, "entrega": args.entrega_sha256, "conjunto": set(conjunto),
           "centinelas": set(centinelas)}
    tandas, vistos, estados = [], {}, []
    for t, ((ruta, h), (ruta_e, h_e)) in enumerate(zip(args.resultados, args.estado_tanda), start=1):
        r, real = leer_tanda(t, ruta, h)
        estados.append(leer_estado_tanda(t, ruta_e, h_e, real))
        x = validar_tanda(t, r, ctx)
        for p in x["pares"]:
            if p["id"] in vistos:
                raise Negativa("N2", f"{p['id']} del conjunto en la tanda {vistos[p['id']]} y en la {t}")
            vistos[p["id"]] = t
        x.update({"archivo": os.path.basename(ruta), "sha256": real})
        tandas.append(x)
    if len({x["m"] for x in tandas}) > 1:
        raise Negativa("N18", "m distinto entre tandas: " + " ".join(f"{x['tanda']}:{x['m']}" for x in tandas))
    completa = len(tandas) == args.tandas_declaradas
    faltan = [i for i in conjunto if i not in vistos]
    if completa and faltan:
        raise Negativa("N9", f"con las {len(tandas)} tandas faltan {' '.join(faltan)}")
    aceptadas = {n: ref for n, ref in args.aceptaciones}
    centinelas_9_2 = []
    for x in tandas:
        c = x["centinela"]
        centinelas_9_2.append({"tanda": x["tanda"], "id": c["id"], "rol": c["rol"], "dc_tw": c["dc_tw"],
                               "c": v3.RESPALDO_V3[k]["c"], "estado": estado_centinela(c, k),
                               "aceptada": x["tanda"] in aceptadas})
    if completa:
        for n in sorted(aceptadas):
            if n > len(tandas):
                raise Negativa("N17", f"--acepta-tanda {n}: la tanda no existe")
        sin_aceptar = [c["tanda"] for c in centinelas_9_2 if c["estado"] == "revisar" and not c["aceptada"]]
        if sin_aceptar:
            raise Negativa("N17", "centinela en revisar (9.2) sin --acepta-tanda en la tanda "
                           + " ".join(map(str, sin_aceptar)))
    sin_aceptar = [e for e in estados if e["estado"] != "completa" and e["tanda"] not in aceptadas]
    if sin_aceptar:
        raise Negativa("N24", "estado-tanda distinto de completa sin --acepta-tanda en la tanda "
                       + " ".join(f"{e['tanda']} ({e['estado']}, {e['archivo']})" for e in sin_aceptar))
    en_revisar = {c["tanda"] for c in centinelas_9_2 if c["estado"] == "revisar"}
    estados_tanda = []
    for e in estados:
        motivos = (["centinela_en_revisar"] if completa and e["tanda"] in en_revisar else []) + \
            (["estado_no_completa"] if e["estado"] != "completa" else [])
        estados_tanda.append(dict(e, motivos=motivos, requiere_aceptacion=bool(motivos),
                                  aceptada=e["tanda"] in aceptadas))
    pares = sorted((p for x in tandas for p in x["pares"]), key=lambda p: conjunto.index(p["id"]))
    tipo = "ensayo" if args.ensayo else ("lectura" if completa else "avance_descriptivo")
    por_prefijo, por_huella = collections.defaultdict(set), collections.defaultdict(set)
    for p in pares:
        por_prefijo[p["familia"]].add(p["atributo_huella"])
        por_huella[p["atributo_huella"]].add(p["familia"])
    uno_a_uno = all(len(v) == 1 for v in por_prefijo.values()) and all(len(v) == 1 for v in por_huella.values())
    estado_razon = {x["tanda"]: x["razon_mse"] for x in tandas}
    salida = {
        "formato": FORMATO, "nombre": NOMBRE, "tipo": tipo, "es_lectura": tipo == "lectura",
        "contenido": "lectura" if completa else "avance_descriptivo",
        "criterio": {"version": v3.CRITERIO_V3, "sha256_documento": v3.CRITERIO_V3_SHA256},
        "enmiendas": ENMIENDAS, "K": k, "modelo": {"esperado": modelo, "campos": "health: verbalizer_model, "
                                                   "reconstructor_model, source_model, d_model, extraction_layer y "
                                                   "mse_scale; configuracion_servicio.modelo; criterio.capa",
                                                   "razon_mse_por_tanda": estado_razon},
        "entrega_sha256": args.entrega_sha256, "conjunto": conjunto, "centinelas": centinelas,
        "tandas": {"declaradas": args.tandas_declaradas, "recibidas": len(tandas),
                   "detalle": [{"tanda": x["tanda"], "archivo": x["archivo"], "sha256": x["sha256"], "m": x["m"],
                                "ids": [p["id"] for p in x["pares"]], "centinela": x["centinela"]["id"]}
                               for x in tandas]},
        "aceptaciones": [{"tanda": n, "referencia": ref,
                          "centinela_en_revisar": any(c["tanda"] == n and c["estado"] == "revisar"
                                                      for c in centinelas_9_2)} for n, ref in args.aceptaciones],
        "estados_tanda": estados_tanda,
        "centinelas_9_2": centinelas_9_2, "redondeo": REDONDEO,
        "atributo_frente_a_prefijo": {"uno_a_uno": uno_a_uno, "nota": "por huella; el valor no se lee ni se copia"},
    }
    if completa:
        salida.update(calcular(pares, k))
    else:
        salida["avance"] = avance(pares)
    return salida


# ---------------------------------------------------------------------------
# Argumentos y main
# ---------------------------------------------------------------------------
def _tipo_k(valor):
    if valor not in tuple(str(x) for x in v3.K_V3):
        raise argparse.ArgumentTypeError(f"--k {valor!r} no permitido; valores: 5 u 8")
    return int(valor)


def _tipo_positivo(valor):
    if not valor.isdigit() or int(valor) < 1:
        raise argparse.ArgumentTypeError(f"{valor!r}: se requiere un entero >= 1")
    return int(valor)


def _referencia_valida(texto):
    return bool(texto.strip()) and len(texto) <= MAX_REFERENCIA and "#" not in texto and \
        not any(unicodedata.category(c).startswith("C") for c in texto)


def validar_args(ap, args):
    for opcion, ids in (("--conjunto", args.conjunto), ("--centinelas", args.centinelas)):
        malos = [i for i in ids if not PATRON_ID.match(i)]
        if malos:
            ap.error(f"{opcion}: ids invalidos {malos}")
        if len(set(ids)) != len(ids):
            ap.error(f"{opcion}: ids repetidos")
    if not v3.PATRON_SHA256.match(args.entrega_sha256):
        ap.error("--entrega-sha256 debe ser un sha256 de 64 caracteres hexadecimales en minusculas")
    for _, h in args.resultados:
        if not v3.PATRON_SHA256.match(h):
            ap.error("--resultados: la huella debe ser un sha256 de 64 caracteres hexadecimales en minusculas")
    for _, h in args.estado_tanda:
        if not v3.PATRON_SHA256.match(h):
            ap.error("--estado-tanda: la huella debe ser un sha256 de 64 caracteres hexadecimales en minusculas")
    aceptaciones = []
    for n, ref in args.acepta_tanda or []:
        if not n.isdigit() or int(n) < 1:
            ap.error(f"--acepta-tanda {n!r}: N debe ser un entero >= 1")
        if not _referencia_valida(ref):
            ap.error(f"--acepta-tanda {n}: la referencia debe ser una linea de 1 a {MAX_REFERENCIA} caracteres, "
                     "sin '#' ni caracteres de control")
        if int(n) in [a for a, _ in aceptaciones]:
            ap.error(f"--acepta-tanda {n} repetida")
        aceptaciones.append((int(n), ref))
    args.aceptaciones = aceptaciones


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--resultados", nargs=2, action="append", required=True, metavar=("RUTA", "SHA256"),
                    help="resultados.json de una tanda y su huella; repetible, en orden de tanda")
    ap.add_argument("--estado-tanda", nargs=2, action="append", required=True, metavar=("RUTA", "SHA256"),
                    help="estado-tanda-<N>.json de una tanda y su huella (estado_tanda_v3.py); uno por cada "
                         "--resultados, en el mismo orden")
    ap.add_argument("--conjunto", nargs="+", required=True, metavar="ID", help="ids del conjunto (D0)")
    ap.add_argument("--centinelas", nargs="+", required=True, metavar="ID", help="ids de los centinelas (D2)")
    ap.add_argument("--k", type=_tipo_k, required=True, help="K de las corridas: 8 en experimentales (6.2)")
    ap.add_argument("--tandas-declaradas", type=_tipo_positivo, required=True,
                    help="tandas del conjunto; con menos, solo avance descriptivo (B0-5)")
    ap.add_argument("--entrega-sha256", required=True, help="huella de la entrega (P27)")
    ap.add_argument("--acepta-tanda", nargs=2, action="append", default=None, metavar=("N", "REFERENCIA"),
                    help="acepta la tanda N con su centinela en revisar (9.2, B2-P4) o con un estado-tanda "
                         "distinto de completa (N24); uno por tanda, repetible para otras tandas")
    ap.add_argument("--ensayo", choices=MODELOS_ENSAYO, default=None,
                    help="ensayo con resultados de ese modelo; la salida nunca es una lectura (B2-A1)")
    ap.add_argument("--salida", required=True, help="JSON nuevo; no se sobrescribe")
    args = ap.parse_args(argv)
    validar_args(ap, args)
    if os.path.exists(args.salida):
        print(f"Abortado: {args.salida} ya existe; no se sobrescribe")
        sys.exit(2)
    try:
        salida = analizar(args)
    except Negativa as e:
        print(f"NEGATIVA {e.codigo}: {e.motivo}")
        print(f"analisis {NOMBRE}: NEGATIVA {e.codigo}")
        sys.exit(2)
    datos = (json.dumps(salida, ensure_ascii=False, indent=2, sort_keys=True, default=_json) + "\n").encode("utf-8")
    with open(args.salida, "xb") as f:
        f.write(datos)
    t = salida["tandas"]
    if salida["contenido"] == "lectura":
        i = salida["insumos"]
        print(f"tandas {t['recibidas']} de {t['declaradas']}; pares {i['n']}; J={i['J']}; SumN={i['suma_N']}; "
              f"Sumx={i['suma_x']}; c={salida['f3']['c']} (regla {salida['f3']['regla']}); "
              f"candidatos BH {salida['f5']['bh']['k']}")
    else:
        a = salida["avance"]
        print(f"tandas {t['recibidas']} de {t['declaradas']}; pares medidos {a['n_pares']}; "
              f"sobre c = 3: {a['n_sobre_c3']}")
    print(f"salida {args.salida} sha256={hashlib.sha256(datos).hexdigest()}")
    if salida["tipo"] == "ensayo":
        print(f"analisis {NOMBRE}: ENSAYO (no es la lectura)")
    elif salida["tipo"] == "avance_descriptivo":
        print(f"analisis {NOMBRE}: AVANCE DESCRIPTIVO ({t['recibidas']} de {t['declaradas']} tandas; "
              "no es la lectura)")
    else:
        print(f"analisis {NOMBRE} OK")


if __name__ == "__main__":
    main()
