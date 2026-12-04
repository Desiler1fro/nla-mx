"""
Medicion M del criterio v3-2026-10-30 (criterio 6.5 y 6.6; plan 0.0.17, seccion 5; bitacora 48.5).

No lee la DB: no importa el cargador ni acepta --entrada. La frase inventada llega por archivo con
su huella (--frase, --frase-sha256); se rechaza si la huella no coincide, si la toca alguno de los
dos detectores (estricto o amplio) o si su tramo user/content tiene menos de 45 tokens. --termino es
una palabra de la frase: las 9 de siempre salen de posiciones_brazo del piloto con ese termino; para
18, 27 y 36 se agregan las demas posiciones de user/content en orden creciente.

Llamadas a /explain en orden 9, 9, 18, 18, 27, 27, 36, 36 (en messages, T = 1.0 y 200 tokens, las del
piloto). De cada llamada se registran tiempo, l2_norm y token_id; las 9 se comparan entre todas las
llamadas con igualdad exacta (diferencia maxima registrada) y contra /extract (informativa). Las
descripciones se guardan en medicion.json y nunca se imprimen.

Pausas (48.5): una tras las llamadas de cada tamano. Se escribe una linea: limpio, REVISAR, ABORTAR o
sin_vigilancia (mayusculas o minusculas; otra cosa se vuelve a pedir). Se registra con su hora y se
imprime con su consecuencia:
  pausa 1 (tras 9):  limpio sigue; REVISAR, ABORTAR o sin_vigilancia: PARADA de la sesion.
  pausa 2 (tras 18): limpio sigue; REVISAR: N_max 9, sin perfil, m 0; ABORTAR o sin_vigilancia: PARADA.
  pausa 3 (tras 27): limpio sigue; REVISAR: N_max 18; ABORTAR o sin_vigilancia: PARADA.
  pausa 4 (tras 36): limpio: N_max 36; REVISAR: N_max 27; ABORTAR o sin_vigilancia: PARADA.
Tras un REVISAR no se mide ningun tamano mayor.
Solo si la entrada es una terminal: justo antes de leer la palabra se descarta lo tecleado durante la
llamada (tcflush). Si habia una linea completa pendiente (select), se avisa y se pide de nuevo; un
texto sin Enter tambien se descarta, pero no se puede saber que estaba. Cada pausa registra
"descarte" (true o false; null sin terminal, donde todo sigue igual: pipes y pruebas).

Regla 6.6 (plan 5.4): 9 distintas entre llamadas: PARADA y sin perfil (no se escribe decision).
N_max 9: sin perfil. Alguna llamada de mas de 1200 s: opcion B. Todo en orden: opcion C.
m efectivo (5.5): --m (4, D3); si 9 + m > N_max, m baja hasta caber y se declara.
Estimacion (5.6): t(n) por interpolacion lineal entre las medias de cada tamano, con t(9) como piso
para partes de menos de 9 (48.4, duda 12). Con la tabla del anclaje (--anclaje, con su huella) y
particionar del piloto: suma por par, brazo y muestra (K de --k: 5 por omision, controles; 8 para
experimentales) de t(n) de cada llamada, mas 2 x t(9) de D2 en el par de --par-d2 y 15 min de margen
por tanda. Se imprime cada tanda y el total (por omision C1: C101, C104 y C2: C102, C103, con D2 en
C101). --k solo cambia las llamadas de la estimacion (estimacion.K y llamadas_s); sin --k, los
archivos y la consola son los de antes. D2 se suma solo en la tanda de --par-d2.

Tandas, par de D2 y nombre (ctrl-v7-7b): --tanda NOMBRE ID [ID ...], repetible, sustituye a las
tandas por omision. Con --tanda, la tabla del anclaje debe traer exactamente esos pares (con
pares_orden) y cada tanda va en el orden de pares_orden, que es el orden en que el piloto ejecuta.
--par-d2 ID (por omision C101) debe ser el primer id de la primera tanda. --nombre (por omision
ctrl-v3-7b) va en medicion.json, decision-m.json y las lineas de OK. Con --tanda o --par-d2,
medicion.json y decision-m.json registran tandas y par_d2; sin ellas, los archivos son los de antes.

Decision del usuario (ctrl-v7-7b): --opcion-usuario sin_perfil con --motivo-usuario TEXTO (una
linea, sin "#", de 1 a 200 caracteres; van juntas). La regla 6.6 se aplica igual y su resultado
queda como opcion_derivada; la decision lleva opcion = sin_perfil, decision_usuario (opcion y
motivo) y m y estimacion calculados sin perfil. Con PARADA no hay decision, como siempre. Ejemplo:
--opcion-usuario sin_perfil --motivo-usuario "decision del usuario 2026-11-10".

Salida en --carpeta (no puede existir): medicion.json y, si no hay PARADA, decision-m.json (5.7), con
las claves que exige leer_decision_m del piloto (opcion, n_max, m) mas tiempos, estimacion, huella de
la frase y las palabras de las pausas con su hora. Imprime sus huellas y termina con
"medicion ctrl-v3-7b OK" o con PARADA y su motivo.

Medicion corta de D5 (b): --tamanos 9 36 --repeticiones 1, con una pausa tras cada tamano; N_max es el
mayor tamano medido que paso limpio (si solo 9, sin perfil y m 0).

Derivacion sin perfil (para C2 si D2 falla en C1): --derivar-sin-perfil <decision> --decision-sha256
<huella> --salida <nuevo>: archivo nuevo con opcion sin_perfil, la misma n_max y m, la huella del
origen y el motivo; no se sobrescribe y se imprime su huella.

Uso, desde la raiz del repo:
    python3 scripts/medicion_m_v3.py --frase <frase.txt> --frase-sha256 <huella> --termino <palabra> \\
        --anclaje <tabla.json> --anclaje-sha256 <huella> --carpeta <carpeta nueva> \\
        --modelo 7b --dispositivo mps --base-url http://127.0.0.1:15009
    python3 scripts/medicion_m_v3.py ... --tamanos 9 36 --repeticiones 1
    python3 scripts/medicion_m_v3.py ... --tanda C1 C107 C108 C109 C110 --tanda C2 C196 C198 C111 C112 \\
        --par-d2 C107 --nombre ctrl-v7-7b
    python3 scripts/medicion_m_v3.py ... --tamanos 9 36 --repeticiones 1 --k 8 --tanda C1 <ids> --par-d2 <id>
    python3 scripts/medicion_m_v3.py --derivar-sin-perfil <decision-m.json> --decision-sha256 <huella> \\
        --salida <decision-sin-perfil.json>
"""

import argparse
import hashlib
import json
import os
import re
import select
import sys
import time
import types
import unicodedata

import piloto_m1_v3 as v3

NOMBRE = "ctrl-v3-7b"   # D6
FORMATO_DECISION = "decision-m-v3-2026-11-04"
TAMANOS = (9, 18, 27, 36)
REPETICIONES = (1, 2)
MIN_TOKENS_FRASE = 45           # plan 5.1
LIMITE_LLAMADA_S = 1200         # criterio 6.6: mas de esto, opcion B
M_D3 = 4                        # D3
K_CONTROLES = 5                 # criterio 6.1; por omision de --k
K_PERMITIDOS = v3.K_V3          # --k: 5 (controles) u 8 (experimentales), criterio 6.1 y 6.2
MARGEN_S = 15 * 60              # plan 5.6
TANDAS_D1 = (("C1", ("C101", "C104")), ("C2", ("C102", "C103")))   # por omision (--tanda)
PAR_D2 = "C101"                                                     # por omision (--par-d2)
PATRON_NOMBRE = re.compile(r"^[a-z0-9-]{1,40}$")                    # --nombre
PATRON_NOMBRE_TANDA = re.compile(r"^C[0-9]+$")                      # nombre de --tanda
PATRON_ID_PAR = re.compile(r"^[A-Z][0-9]{3}$")                      # ids de --tanda y --par-d2
OPCIONES_USUARIO = ("sin_perfil",)                                  # --opcion-usuario
MAX_MOTIVO = 200                                                    # --motivo-usuario
PALABRAS = {"limpio": "limpio", "revisar": "REVISAR", "abortar": "ABORTAR", "sin_vigilancia": "sin_vigilancia"}
MOTIVO_DERIVADO = "D2 (8.2) fallo en C1: C2 va sin perfil (plan 0.0.17, Q12; criterio 8.2)"
_reloj = time.perf_counter


class Parada(Exception):
    """PARADA de M con su motivo."""


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------
def leer_con_huella(ruta, sha256_esperada):
    """Bytes del archivo, leidos una vez, con su huella comprobada. ValueError si no cuadra."""
    esperada = (sha256_esperada or "").strip().lower()
    if not v3.PATRON_SHA256.match(esperada):
        raise ValueError("la huella debe ser un sha256 de 64 caracteres hexadecimales")
    with open(ruta, "rb") as f:
        datos = f.read()
    real = hashlib.sha256(datos).hexdigest()
    if real != esperada:
        raise ValueError(f"huella de {ruta} = {real}; se esperaba {esperada}")
    return datos, real


def leer_frase(ruta, sha256_esperada, termino):
    """Texto de la frase (sin espacios al inicio ni al final) y su huella. Rechaza la frase si la
    toca alguno de los dos detectores y el termino si no aparece una sola vez como palabra."""
    datos, real = leer_con_huella(ruta, sha256_esperada)
    try:
        frase = datos.decode("utf-8").strip()
    except UnicodeDecodeError:
        raise ValueError(f"{ruta} no es UTF-8") from None
    if not frase:
        raise ValueError(f"{ruta} esta vacia")
    for nombre, regex in (("estricto", v3.REGEX_ESTRICTO), ("amplio", v3.REGEX_AMPLIO)):
        n = len(v3.detectar(frase, regex))
        if n:
            raise ValueError(f"la frase la toca el detector {nombre} ({n} coincidencias)")
    apariciones = len(re.findall(r"(?<!\w)" + re.escape(termino) + r"(?!\w)", frase))
    if not termino.strip() or apariciones != 1:
        raise ValueError(f"--termino debe aparecer una sola vez como palabra en la frase ({apariciones} veces)")
    return frase, real


def posiciones_medicion(tokens, texto, termino, tamanos):
    """Las 9 de siempre (posiciones_brazo del piloto) y las demas de user/content en orden
    creciente, para completar los tamanos. ValueError si la frase no alcanza."""
    tramo = v3.tramo_usuario(tokens)
    if len(tramo) < MIN_TOKENS_FRASE:
        raise ValueError(f"la frase tiene {len(tramo)} tokens en user/content; se requieren al menos "
                         f"{MIN_TOKENS_FRASE} (plan 5.1)")
    pos = v3.posiciones_brazo(tokens, texto, termino, tramo)
    nueve = v3.posiciones_a_enviar(pos)
    if len(nueve) != 9:
        raise ValueError(f"el termino da {len(nueve)} posiciones de siempre, no 9; elige otra palabra")
    extras = [p for p in sorted(tramo) if p not in set(nueve)]
    if 9 + len(extras) < max(tamanos):
        raise ValueError(f"user/content tiene {len(tramo)} posiciones; no alcanza para {max(tamanos)}")
    return {"pos": pos, "nueve": nueve, "extras": extras, "n_tokens_tramo": len(tramo)}


def posiciones_tamano(nueve, extras, n):
    return sorted([*nueve, *extras[:n - len(nueve)]])


# ---------------------------------------------------------------------------
# Pausas (48.5)
# ---------------------------------------------------------------------------
def normalizar_palabra(linea):
    return PALABRAS.get((linea or "").strip().lower())


def consecuencia_pausa(indice, tamanos, palabra):
    """{'accion': 'sigue' | 'fin' | 'parada', 'n_max', 'texto'} de la palabra tecleada en la pausa
    indice (0 = tras el primer tamano)."""
    tam = tamanos[indice]
    ultimo = indice == len(tamanos) - 1
    if palabra in ("ABORTAR", "sin_vigilancia"):
        return {"accion": "parada", "n_max": None, "texto": f"PARADA de la sesion ({palabra} tras {tam})"}
    if palabra == "REVISAR":
        if indice == 0:
            return {"accion": "parada", "n_max": None,
                    "texto": f"PARADA de la sesion (REVISAR tras {tam}: no hay tamano seguro; 48.5, consecuencia 1)"}
        n_max = tamanos[indice - 1]
        extra = ", sin perfil, m 0" if n_max == 9 else ""
        return {"accion": "fin", "n_max": n_max,
                "texto": f"N_max {n_max}{extra}; no se mide ningun tamano mayor"}
    if ultimo:
        extra = ", sin perfil, m 0" if tam == 9 else ", opcion C salvo la regla de 1200 s"
        return {"accion": "fin", "n_max": tam, "texto": f"N_max {tam}{extra}"}
    return {"accion": "sigue", "n_max": None, "texto": f"sigue a {tamanos[indice + 1]}"}


def descartar_pendiente(entrada=None):
    """Solo con terminal (isatty): descarta lo tecleado antes del prompt. None sin terminal (no
    toca nada); True si habia una linea completa pendiente; False si no (un texto sin Enter no se
    ve con select en modo canonico, pero tcflush tambien lo descarta)."""
    entrada = sys.stdin if entrada is None else entrada
    try:
        fd = entrada.fileno()
    except (AttributeError, OSError, ValueError):
        return None
    if not os.isatty(fd):
        return None
    try:
        import termios
    except ImportError:
        return None
    pendiente = bool(select.select([fd], [], [], 0)[0])
    termios.tcflush(fd, termios.TCIFLUSH)
    return pendiente


def pedir_pausa(indice, tamanos, leer=None, escribir=print, reloj=None, descartar=None):
    """Pide la linea hasta que sea valida. Sin entrada (fin de archivo), PARADA. Con terminal,
    antes de cada lectura descarta lo pendiente y, si habia algo, avisa y la pide de nuevo."""
    leer = leer or input
    reloj = reloj or v3.ahora_iso
    descartar = descartar or descartar_pendiente
    invalidas, descarte = 0, None
    while True:
        d = descartar()
        if d is not None:
            descarte = bool(descarte) or d
        if d:
            escribir(f"  AVISO: se descarto lo tecleado antes de la pausa {indice + 1}; "
                     "escribe la palabra ahora, tras revisar la vigilancia")
        try:
            linea = leer(f"pausa {indice + 1} tras {tamanos[indice]} (limpio, REVISAR, ABORTAR o sin_vigilancia): ")
        except EOFError:
            raise Parada(f"sin entrada en la pausa {indice + 1}") from None
        palabra = normalizar_palabra(linea)
        if palabra is not None:
            break
        invalidas += 1
        escribir("  entrada no valida: escribe limpio, REVISAR, ABORTAR o sin_vigilancia")
    registro = {"pausa": indice + 1, "tras_tamano": tamanos[indice], "palabra": palabra, "hora": reloj(),
                "entradas_invalidas": invalidas, "descarte": descarte}
    c = consecuencia_pausa(indice, tamanos, palabra)
    registro["consecuencia"] = c["texto"]
    escribir(f"  registrado: pausa {registro['pausa']} {palabra} a las {registro['hora']} -> {c['texto']}")
    return registro, c


# ---------------------------------------------------------------------------
# Regla 6.6, m (5.5) y estimacion (5.6)
# ---------------------------------------------------------------------------
def regla_6_6(nueve_identicas, max_duracion_s, n_max):
    if not nueve_identicas:
        return {"parada": True, "opcion": "sin_perfil",
                "motivo": "6.6: activaciones de las 9 distintas entre llamadas: PARADA y sin perfil"}
    if n_max == 9:
        return {"parada": False, "opcion": "sin_perfil", "motivo": "6.6: ningun tamano mayor que 9 paso limpio"}
    if max_duracion_s > LIMITE_LLAMADA_S:
        return {"parada": False, "opcion": "B",
                "motivo": f"6.6: una llamada de mas de {LIMITE_LLAMADA_S} s ({max_duracion_s:.1f} s)"}
    return {"parada": False, "opcion": "C", "motivo": "6.6: todo en orden"}


def m_efectivo(opcion, n_max, m=M_D3):
    """5.5: m de D3; si 9 + m > N_max, baja hasta caber y se declara."""
    if 9 + m <= n_max:
        return {"m": m, "m_pedido": m, "reducido": False, "motivo": None}
    nuevo = max(0, n_max - 9)
    return {"m": nuevo, "m_pedido": m, "reducido": True,
            "motivo": f"5.5: opcion {opcion}, 9 + {m} > N_max {n_max}; m baja a {nuevo}"}


def medias_por_tamano(llamadas):
    por = {}
    for ll in llamadas:
        por.setdefault(ll["tamano"], []).append(ll["duracion_s"])
    return {n: sum(v) / len(v) for n, v in sorted(por.items())}


def interpolar(medias, n):
    """t(n) lineal entre las medias medidas; t(9) (el menor tamano) como piso para n menores."""
    tam = sorted(medias)
    if not tam:
        raise ValueError("sin tiempos medidos")
    if n <= tam[0]:
        return medias[tam[0]]
    if n > tam[-1]:
        raise ValueError(f"t({n}) fuera de lo medido (hasta {tam[-1]})")
    for a, b in zip(tam, tam[1:]):
        if a <= n <= b:
            return medias[a] + (medias[b] - medias[a]) * (n - a) / (b - a)
    return medias[tam[-1]]


def estimar(tabla, opcion, n_max, m, medias, perfil_b=(), k=K_CONTROLES, tandas_ids=TANDAS_D1, par_d2=PAR_D2):
    """Duracion por tanda y total (5.6), con particionar del piloto sobre la tabla del anclaje.
    tandas_ids: ((nombre, (ids, ...)), ...); 2 x t(9) de D2 en la tanda que contiene par_d2."""
    t9 = interpolar(medias, 9)
    tandas = {}
    for nombre, ids in tandas_ids:
        llamadas_s, partes_tanda = 0.0, []
        for pid in ids:
            if pid not in tabla["pares"]:
                raise ValueError(f"{pid} no esta en la tabla del anclaje")
            t = tabla["pares"][pid]
            par = types.SimpleNamespace(id=pid, rol=v3.ROL_POSITIVO if t["control_positivo"] else None)
            con_perfil = opcion != "sin_perfil" and v3.perfil_aplica(par, opcion, list(perfil_b))
            extra, _ = v3.elegir_nulas(t["candidatas"], m)
            for b in v3.BRAZOS:
                x = t["brazos"][b]
                nulas = [n["posicion"] for n in x["nulas"] if n["clase"] in ("nula_lb", "nula_g3")] + extra
                perfil = x["perfil"]["posiciones"] if con_perfil else []
                partes = v3.particionar(x["nueve"], nulas, perfil, n_max)
                tamanos = [len(p) for p in partes]
                partes_tanda.append({"par": pid, "brazo": b, "perfil": con_perfil, "tamanos": tamanos})
                llamadas_s += k * sum(interpolar(medias, n) for n in tamanos)
        d2_s = 2 * t9 if par_d2 in ids else 0.0
        tandas[nombre] = {"pares": list(ids), "llamadas_s": llamadas_s, "d2_s": d2_s, "margen_s": MARGEN_S,
                          "total_s": llamadas_s + d2_s + MARGEN_S, "partes": partes_tanda}
    llamadas = sum(x["llamadas_s"] for x in tandas.values())
    d2 = sum(x["d2_s"] for x in tandas.values())
    total = {"llamadas_s": llamadas, "d2_s": d2, "margen_s": MARGEN_S, "total_s": llamadas + d2 + MARGEN_S}
    return {"K": k, "t9_s": t9, "tandas": tandas, "total": total,
            "nota": "margen de 15 min por tanda y uno en el total (las dos tandas en la misma sesion)"}


def comprobar_tabla(tabla, tandas_ids, exacta):
    """La tabla del anclaje trae los pares de las tandas. Con exacta (--tanda): ni uno de mas, con
    pares_orden, y cada tanda en el orden de pares_orden (el piloto ejecuta en orden de archivo).
    ValueError si no."""
    pares = tabla.get("pares", {})
    faltan = [i for _, ids in tandas_ids for i in ids if i not in pares]
    if faltan:
        raise ValueError(f"la tabla del anclaje no trae {faltan}")
    if not exacta:
        return
    todos = [i for _, ids in tandas_ids for i in ids]
    sobran = sorted(set(pares) - set(todos))
    if sobran:
        raise ValueError(f"la tabla del anclaje trae pares fuera de las tandas: {sobran}")
    orden = tabla.get("pares_orden")
    if not isinstance(orden, list) or sorted(orden) != sorted(pares):
        raise ValueError("la tabla del anclaje no trae pares_orden con sus pares")
    for nombre, ids in tandas_ids:
        indices = [orden.index(i) for i in ids]
        if indices != sorted(indices):
            raise ValueError(f"la tanda {nombre} ({' '.join(ids)}) no sigue el orden de pares_orden "
                             f"({' '.join(i for i in orden if i in ids)})")


def construir_decision(registro, h_med, perfil_b=()):
    """decision-m.json (5.7) a partir del registro de medicion.json y de su huella, sin servicio ni
    red: lo que escribe medir es exactamente esto. perfil_b no esta en el registro. Con
    decision_usuario en el registro, la opcion es la del usuario y la de la regla queda como
    opcion_derivada."""
    llamadas = registro["llamadas"]
    usuario = registro.get("decision_usuario")
    opcion = usuario["opcion"] if usuario else registro["regla_6_6"]["opcion"]
    decision = {"formato": FORMATO_DECISION, "criterio": v3.CRITERIO_V3, "nombre": registro["nombre"],
                "opcion": opcion, "n_max": registro["n_max"],
                "m": registro["m_efectivo"]["m"], "m_efectivo": registro["m_efectivo"],
                "regla_6_6": registro["regla_6_6"],
                "tiempos": {"medias_s": registro["medias_s"],
                            "max_llamada_s": max(ll["duracion_s"] for ll in llamadas),
                            "por_llamada": [{"tamano": ll["tamano"], "repeticion": ll["repeticion"],
                                             "duracion_s": ll["duracion_s"]} for ll in llamadas]},
                "estimacion": registro["estimacion"], "perfil_b": list(perfil_b or []),
                "frase_sha256": registro["frase_sha256"], "termino": registro["termino"],
                "anclaje_sha256": registro["anclaje_sha256"], "medicion_sha256": h_med,
                "tamanos": registro["tamanos"], "repeticiones": registro["repeticiones"],
                "nueve_identicas": registro["comparacion_9"]["identicas"],
                "max_diferencia_l2_norm_9": registro["comparacion_9"]["max_diferencia_l2_norm"],
                "pausas": [{c: p[c] for c in ("pausa", "tras_tamano", "palabra", "hora", "descarte")}
                           for p in registro["pausas"]]}
    if "tandas" in registro:
        decision["tandas"] = registro["tandas"]
        decision["par_d2"] = registro["par_d2"]
    if usuario:
        decision["decision_usuario"] = usuario
        decision["opcion_derivada"] = registro["regla_6_6"]["opcion"]
    return decision


def horas(s):
    return f"{s / 3600:.2f} h"


# ---------------------------------------------------------------------------
# Archivos
# ---------------------------------------------------------------------------
def escribir_nuevo(ruta, obj):
    datos = (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with open(ruta, "xb") as f:
        f.write(datos)
    return hashlib.sha256(datos).hexdigest()


def decision_derivada(decision):
    return {"formato": FORMATO_DECISION, "criterio": v3.CRITERIO_V3, "opcion": "sin_perfil",
            "n_max": decision["n_max"], "m": decision["m"],
            "origen": {"sha256": decision["sha256"], "opcion": decision["opcion"]}, "motivo": MOTIVO_DERIVADO}


def derivar(ruta, sha256_origen, salida, nombre=NOMBRE):
    try:
        origen = v3.leer_decision_m(ruta, sha256_origen)
    except (OSError, ValueError) as e:
        print(f"Abortado: --derivar-sin-perfil: {e}", file=sys.stderr)
        sys.exit(2)
    if os.path.exists(salida):
        print(f"Abortado: {salida} ya existe; no se sobrescribe", file=sys.stderr)
        sys.exit(2)
    huella = escribir_nuevo(salida, decision_derivada(origen))
    v3.leer_decision_m(salida, huella)   # el piloto debe poder leerlo
    print(f"origen {origen['sha256']} opcion={origen['opcion']} n_max={origen['n_max']} m={origen['m']}")
    print(f"derivado {salida} sha256={huella} opcion=sin_perfil n_max={origen['n_max']} m={origen['m']}")
    print(f"derivacion {nombre} OK")


# ---------------------------------------------------------------------------
# Medicion
# ---------------------------------------------------------------------------
def registro_explain(n, rep, posiciones, sse, duracion):
    meta = sse["meta"] or {}
    return {"tamano": n, "repeticion": rep, "posiciones": posiciones, "duracion_s": round(duracion, 3),
            "sampling": meta.get("sampling"),
            "resultados": {str(p): {"l2_norm": sse["resultados"][p]["l2_norm"],
                                    "token_id": sse["resultados"][p]["token_id"],
                                    "description": sse["resultados"][p]["description"]} for p in posiciones}}


def solo_nueve(llamadas, nueve):
    return [{"etiqueta": f"n{ll['tamano']}_r{ll['repeticion']}",
             "posiciones": {str(p): {c: ll["resultados"][str(p)][c] for c in ("l2_norm", "token_id")} for p in nueve}}
            for ll in llamadas]


def todas(llamadas):
    return [{"etiqueta": f"n{ll['tamano']}_r{ll['repeticion']}",
             "posiciones": {p: {c: r[c] for c in ("l2_norm", "token_id")} for p, r in ll["resultados"].items()}}
            for ll in llamadas]


def medir(args, leer=None):
    """Devuelve el codigo de salida. Escribe medicion.json si llego a llamar a /explain."""
    leer = leer or input
    tamanos = tuple(args.tamanos)
    nombre_corrida = getattr(args, "nombre", None) or NOMBRE
    tandas_ids = getattr(args, "tandas_ids", None) or TANDAS_D1
    par_d2 = getattr(args, "par_d2", None) or PAR_D2
    exacta = getattr(args, "tanda", None) is not None
    registrar_tandas = exacta or getattr(args, "par_d2", None) is not None
    opcion_usuario = getattr(args, "opcion_usuario", None)
    try:
        frase, h_frase = leer_frase(args.frase, args.frase_sha256, args.termino)
        datos_tabla, h_tabla = leer_con_huella(args.anclaje, args.anclaje_sha256)
        tabla = json.loads(datos_tabla.decode("utf-8"))
        comprobar_tabla(tabla, tandas_ids, exacta)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        print(f"Abortado: {e}", file=sys.stderr)
        return 2
    if os.path.exists(args.carpeta):
        print(f"Abortado: {args.carpeta} ya existe; no se sobrescribe", file=sys.stderr)
        return 2
    base_url = args.base_url.rstrip("/")
    capa = v3.MODELOS[args.modelo]["capa"]
    print(f"frase sha256={h_frase}  anclaje sha256={h_tabla}  tamanos={list(tamanos)}  "
          f"repeticiones={args.repeticiones}  m={args.m}")
    v3.verificar_health(base_url, args.modelo, args.dispositivo)
    tok = v3._post(base_url, "/tokenize", v3.cuerpo(v3.FORMATO, frase), timeout=60)
    try:
        pm = posiciones_medicion(tok["tokens"], tok["text"], args.termino, tamanos)
    except ValueError as e:
        print(f"PARADA: {e}")
        return 1
    os.makedirs(args.carpeta)
    by_tok = {t["position"]: t for t in tok["tokens"]}
    ext = v3.extraer(base_url, frase, capa)
    by_ext = {t["position"]: t for t in ext["tokens"]}
    print(f"tokens user/content={pm['n_tokens_tramo']}  nueve={pm['nueve']}")
    registro = {"formato": FORMATO_DECISION, "criterio": v3.CRITERIO_V3, "nombre": nombre_corrida,
                "frase_sha256": h_frase, "termino": args.termino, "anclaje_sha256": h_tabla,
                "tamanos": list(tamanos), "repeticiones": args.repeticiones, "nueve": pm["nueve"],
                "extras": pm["extras"], "n_tokens_tramo": pm["n_tokens_tramo"],
                "token_ids": {str(p): by_tok[p]["token_id"] for p in sorted(by_tok)},
                "llamadas": [], "pausas": [], "parada": None}
    llamadas, n_max, total = [], None, len(tamanos) * args.repeticiones
    try:
        for i, n in enumerate(tamanos):
            posiciones = posiciones_tamano(pm["nueve"], pm["extras"], n)
            for rep in range(1, args.repeticiones + 1):
                t0 = _reloj()
                sse = v3.explain_stream(base_url, frase, posiciones)
                ll = registro_explain(n, rep, posiciones, sse, _reloj() - t0)
                llamadas.append(ll)
                registro["llamadas"].append(ll)
                comp = v3.comparar_llamadas(solo_nueve(llamadas, pm["nueve"]))
                ids_ok = all(r["token_id"] == by_tok[int(p)]["token_id"] for p, r in ll["resultados"].items())
                print(f"llamada {len(llamadas)}/{total}: n={n} rep={rep} {ll['duracion_s']:.1f} s  "
                      f"9_identicas={comp['identicas']}  max_dif_l2_9={comp['max_diferencia_l2_norm']:g}  "
                      f"token_id_igual_tokenize={ids_ok}")
                if not comp["identicas"]:
                    raise Parada(regla_6_6(False, 0, None)["motivo"])
            reg, c = pedir_pausa(i, tamanos, leer=leer)
            registro["pausas"].append(reg)
            if c["accion"] == "parada":
                raise Parada(c["texto"])
            if c["accion"] == "fin":
                n_max = c["n_max"]
                break
    except Parada as e:
        registro["parada"] = str(e)
    registro["comparacion_9"] = v3.comparar_llamadas(solo_nueve(llamadas, pm["nueve"]))
    registro["comparacion_todas"] = v3.comparar_llamadas(todas(llamadas))
    registro["explain_frente_a_extract"] = v3.explain_frente_a_extract(solo_nueve(llamadas, pm["nueve"]), by_ext)
    medias = medias_por_tamano(llamadas)
    registro["medias_s"] = {str(n): t for n, t in medias.items()}
    ruta_med = os.path.join(args.carpeta, "medicion.json")
    if registro["parada"] is not None:
        h_med = escribir_nuevo(ruta_med, registro)
        print(f"medicion {ruta_med} sha256={h_med}")
        print(f"PARADA: {registro['parada']}")
        return 1
    max_dur = max(ll["duracion_s"] for ll in llamadas)
    regla = regla_6_6(True, max_dur, n_max)
    opcion = opcion_usuario or regla["opcion"]
    m = m_efectivo(opcion, n_max, args.m)
    k = getattr(args, "k", None)
    estimacion = estimar(tabla, opcion, n_max, m["m"], medias, args.perfil_b or (),
                         k=K_CONTROLES if k is None else k, tandas_ids=tandas_ids, par_d2=par_d2)
    registro.update({"regla_6_6": regla, "n_max": n_max, "m_efectivo": m, "estimacion": estimacion})
    if registrar_tandas:
        registro.update({"tandas": [[n, list(ids)] for n, ids in tandas_ids], "par_d2": par_d2})
    if opcion_usuario:
        registro["decision_usuario"] = {"opcion": opcion_usuario, "motivo": args.motivo_usuario}
    h_med = escribir_nuevo(ruta_med, registro)
    decision = construir_decision(registro, h_med, args.perfil_b or ())
    ruta_dec = os.path.join(args.carpeta, "decision-m.json")
    h_dec = escribir_nuevo(ruta_dec, decision)
    v3.leer_decision_m(ruta_dec, h_dec)   # el piloto debe poder leerlo
    print(f"medias: " + "  ".join(f"t({n})={t:.1f} s" for n, t in medias.items()))
    if opcion_usuario:
        print(f"regla 6.6: opcion_derivada={regla['opcion']} ({regla['motivo']})  "
              f"opcion_aplicada={opcion_usuario} (decision del usuario: {args.motivo_usuario})  "
              f"N_max={n_max}  m={m['m']}" + (f" ({m['motivo']})" if m["reducido"] else ""))
    else:
        print(f"regla 6.6: opcion={regla['opcion']} ({regla['motivo']})  N_max={n_max}  m={m['m']}"
              + (f" ({m['motivo']})" if m["reducido"] else ""))
    for nombre, x in estimacion["tandas"].items():
        print(f"estimacion {nombre} ({' '.join(x['pares'])}): llamadas {x['llamadas_s']:.0f} s + D2 {x['d2_s']:.0f} s "
              f"+ margen {x['margen_s']} s = {x['total_s']:.0f} s ({horas(x['total_s'])})")
    t = estimacion["total"]
    print(f"estimacion total: llamadas {t['llamadas_s']:.0f} s + D2 {t['d2_s']:.0f} s + margen {t['margen_s']} s "
          f"= {t['total_s']:.0f} s ({horas(t['total_s'])})")
    print(f"medicion {ruta_med} sha256={h_med}")
    print(f"decision {ruta_dec} sha256={h_dec}")
    print(f"medicion {nombre_corrida} OK")
    return 0


def _tipo_tamano(valor):
    if valor not in tuple(str(t) for t in TAMANOS):
        raise argparse.ArgumentTypeError(f"tamano {valor!r}; valores: {', '.join(map(str, TAMANOS))}")
    return int(valor)


def _tipo_repeticiones(valor):
    if valor not in tuple(str(r) for r in REPETICIONES):
        raise argparse.ArgumentTypeError(f"--repeticiones {valor!r}; valores: 1 o 2")
    return int(valor)


def _tipo_k(valor):
    if valor not in tuple(str(k) for k in K_PERMITIDOS):
        raise argparse.ArgumentTypeError(f"--k {valor!r} no permitido; valores: 5 u 8 (criterio 6.1 y 6.2)")
    return int(valor)


def _tipo_m(valor):
    if not valor.isdigit():
        raise argparse.ArgumentTypeError(f"--m {valor!r}: se requiere un entero >= 0")
    return int(valor)


def validar_tandas(ap, tanda, par_d2):
    """--tanda y --par-d2 sin abrir la tabla. Devuelve las tandas en uso como
    ((nombre, (ids, ...)), ...); cualquier error sale con 2 sin llamar al servicio."""
    if tanda is None:
        tandas_ids = TANDAS_D1
    else:
        tandas_ids, nombres, vistos = [], set(), set()
        for t in tanda:
            if len(t) < 2:
                ap.error("--tanda exige NOMBRE y al menos un ID")
            nombre, ids = t[0], t[1:]
            if not PATRON_NOMBRE_TANDA.match(nombre):
                ap.error(f"--tanda: nombre {nombre!r}; se requiere ^C[0-9]+$")
            if nombre in nombres:
                ap.error(f"--tanda: nombre repetido {nombre}")
            malos = [i for i in ids if not PATRON_ID_PAR.match(i)]
            if malos:
                ap.error(f"--tanda {nombre}: ids invalidos {malos}")
            repetidos = sorted({i for i in ids if i in vistos or ids.count(i) > 1})
            if repetidos:
                ap.error(f"--tanda: ids repetidos {repetidos}")
            nombres.add(nombre)
            vistos.update(ids)
            tandas_ids.append((nombre, tuple(ids)))
        tandas_ids = tuple(tandas_ids)
    if par_d2 is not None:
        if not PATRON_ID_PAR.match(par_d2):
            ap.error(f"--par-d2 {par_d2!r}: id invalido")
        if par_d2 != tandas_ids[0][1][0]:
            ap.error(f"--par-d2 {par_d2} debe ser el primer id de la primera tanda ({tandas_ids[0][1][0]})")
    return tandas_ids


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frase", help="archivo de la frase inventada (texto UTF-8)")
    ap.add_argument("--frase-sha256", help="huella del archivo de --frase")
    ap.add_argument("--termino", help="palabra de la frase que fija las 9 de siempre")
    ap.add_argument("--anclaje", help="tabla del anclaje previo (anclaje_v3.py)")
    ap.add_argument("--anclaje-sha256", help="huella de la tabla de --anclaje")
    ap.add_argument("--carpeta", help="carpeta nueva para medicion.json y decision-m.json")
    ap.add_argument("--tamanos", nargs="+", type=_tipo_tamano, default=list(TAMANOS),
                    help="tamanos a medir, en orden creciente y desde 9 (por omision 9 18 27 36)")
    ap.add_argument("--repeticiones", type=_tipo_repeticiones, default=2, help="llamadas por tamano: 2 (o 1)")
    ap.add_argument("--m", type=_tipo_m, default=M_D3, help="nulas extra por brazo pedidas (D3: 4)")
    ap.add_argument("--k", type=_tipo_k, default=None,
                    help="K de la estimacion: 5 (controles, por omision) u 8 (experimentales)")
    ap.add_argument("--perfil-b", nargs="+", default=None, metavar="ID",
                    help="ids que la opcion B suma a los control_positivo (solo para la estimacion)")
    ap.add_argument("--base-url", default=v3.BASE_URL)
    ap.add_argument("--modelo", choices=tuple(v3.MODELOS), default=v3.MODELO_POR_OMISION)
    ap.add_argument("--dispositivo", choices=v3.DISPOSITIVOS, default=v3.DISPOSITIVO_POR_OMISION,
                    help="cuda: NO VERIFICADO (piloto_m1_v3.py)")
    ap.add_argument("--derivar-sin-perfil", default=None, metavar="DECISION",
                    help="archivo de decision del que se deriva uno sin perfil")
    ap.add_argument("--decision-sha256", default=None, help="huella del archivo de --derivar-sin-perfil")
    ap.add_argument("--salida", default=None, help="archivo nuevo de la derivacion")
    ap.add_argument("--tanda", nargs="+", action="append", default=None, metavar="NOMBRE_O_ID",
                    help="NOMBRE ID [ID ...], repetible; por omision C1 C101 C104 y C2 C102 C103")
    ap.add_argument("--par-d2", default=None, metavar="ID",
                    help=f"par de la llamada extra de D2: el primero de la primera tanda (por omision {PAR_D2})")
    ap.add_argument("--nombre", default=None, help=f"nombre de la corrida en archivos y lineas de OK (por omision {NOMBRE})")
    ap.add_argument("--opcion-usuario", choices=OPCIONES_USUARIO, default=None,
                    help="opcion aplicada por decision del usuario; la de la regla 6.6 queda como opcion_derivada")
    ap.add_argument("--motivo-usuario", default=None, help="motivo de --opcion-usuario (obligatorio con ella)")
    args = ap.parse_args(argv)
    if args.nombre is not None and not PATRON_NOMBRE.match(args.nombre):
        ap.error(f"--nombre {args.nombre!r}: se requiere ^[a-z0-9-]{{1,40}}$")
    if (args.opcion_usuario is None) != (args.motivo_usuario is None):
        ap.error("--opcion-usuario y --motivo-usuario van juntas")
    if args.motivo_usuario is not None:
        mot = args.motivo_usuario
        if not mot.strip() or len(mot) > MAX_MOTIVO or "#" in mot or \
                any(unicodedata.category(c).startswith("C") for c in mot):
            ap.error(f"--motivo-usuario: una linea de 1 a {MAX_MOTIVO} caracteres, sin '#' ni caracteres de control")
    medicion = ("--frase", "--frase-sha256", "--termino", "--anclaje", "--anclaje-sha256", "--carpeta")
    valores = {n: getattr(args, n[2:].replace("-", "_")) for n in medicion}
    if args.derivar_sin_perfil is not None:
        usadas = [n for n, v in valores.items() if v is not None]
        usadas += [n for n, v in (("--tanda", args.tanda), ("--par-d2", args.par_d2), ("--k", args.k),
                                  ("--opcion-usuario", args.opcion_usuario),
                                  ("--motivo-usuario", args.motivo_usuario)) if v is not None]
        if usadas:
            ap.error(f"--derivar-sin-perfil no admite {', '.join(usadas)}")
        if args.decision_sha256 is None or args.salida is None:
            ap.error("--derivar-sin-perfil exige --decision-sha256 y --salida")
        derivar(args.derivar_sin_perfil, args.decision_sha256, args.salida, args.nombre or NOMBRE)
        return
    args.tandas_ids = validar_tandas(ap, args.tanda, args.par_d2)
    if args.decision_sha256 is not None or args.salida is not None:
        ap.error("--decision-sha256 y --salida solo con --derivar-sin-perfil")
    faltan = [n for n, v in valores.items() if v is None]
    if faltan:
        ap.error(f"faltan {', '.join(faltan)}")
    if list(args.tamanos) != sorted(set(args.tamanos)) or args.tamanos[0] != 9:
        ap.error("--tamanos: en orden creciente, sin repetir y desde 9")
    if len(args.tamanos) * args.repeticiones < 2:
        ap.error("se requieren al menos 2 llamadas para comparar las 9")
    sys.exit(medir(args))


if __name__ == "__main__":
    main()
