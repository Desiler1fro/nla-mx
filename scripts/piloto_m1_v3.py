"""
Piloto M1 v3: criterio v2-2026-10-02, alineado con la ventana posicional de VSS.

Sobre los 5 pares de piloto_m1_v2.py (prueba del instrumento, no evidencia), en
formato messages y capa 18, por brazo:

  - tw: regla VSS, ultimo token que se traslapa con el keyword (primera aparicion
    dentro del tramo user/content). Se guarda tambien el ancla con la regla de v2
    (find_anchor) y tw_difiere.
  - Linea base: t_start - 1. Si es < 0 o cae fuera de user/content, no se envia y
    su tasa vale 0.0.
  - Ventana: tw..tw+5, recortada al tramo user/content.
  - G1: ultimo token del tramo user/content (null si coincide con tw).
  - G3: primer token alfabetico del tramo que no sea keyword, ventana ni linea base.

Por muestra, una sola llamada a /explain en stream con todas las posiciones. Del
ultimo frame de progreso de cada posicion sale el texto crudo, con el que se marca
la rama de extraccion y el truncado (enmienda 1).

Metricas: s_t = detecciones/K por posicion y detector; Delta = max(s_t en la
ventana) - s(linea base); D = Delta_cue - Delta_neutro. D_estricto es la principal
y D_amplio la secundaria. En tw, las secundarias de v2 (frecuencia, cos completo,
vector aleatorio, otra posicion G1 y G3, ablacion con claves amplias).

El servicio no se levanta desde aqui: se verifica /health y se aborta si no cuadra.

P40 y P42: --modelo (1.5b por omision, o 7b) fija la capa, d_model, los tres modelos y el
mse_scale que /health debe informar; --dispositivo (cpu por omision, o mps) el de los tres
modelos. /health debe traer los tres dtypes en bfloat16, el lote en 4 y torch_version. Con
los valores por omision, el piloto exige lo mismo que antes mas esos campos. Ademas, en la
primera respuesta de /score con 1 - cos >= 0.01 se comprueba la razon mse*d/(2(1-cos))
(1.0 en el 1.5B, 3584 en el 7B), sin llamadas nuevas; queda en comprobacion_razon_mse de
resultados.json. --tolerancia-prefijo (1e-5 por omision) es la de P2; 1e-2 exige
--aceptacion-tolerancia.

--dispositivo cuda (F3, D7) esta NO VERIFICADO: nunca se ha corrido en este proyecto. Imprime un AVISO y,
ademas de lo anterior, exige en /health verbalizer_quantization, verbalizer_kv_cache_dtype,
reconstructor_fp8, reconstructor_int4 y source_fp8 en None o False. Con cpu o mps no cambia nada.

Salida en experimentos/m1/v3/<corrida>/ (aborta si la carpeta ya existe):
resultados.json al cerrar cada par y progreso.jsonl en vivo, una linea JSON por
evento (inicio, brazo_inicio, parcial, muestra, brazo_fin, par_fin, fin, error).

Fuente de los pares (--fuente): 'interna' (por defecto, PARES de v2) o 'db' (la DB de
espanol mexicano, via cargador_db: solo pares sin falla dura del validador). Con 'db' la
huella sha256 de la DB queda en el bloque 'fuente' de resultados.json y del evento inicio,
y al cerrar se recalcula (fuente.sha256_final); si cambio, se escribe resultados.json con
huella_cambiada=true, se emite el evento error y se sale con 1.

P27: con --fuente db, antes de interpretar la DB se comprueba que la ruta de --entrada este
listada en la lista de huellas y que su huella coincida (huellas.py). La ruta de la lista sale de
--huellas, de NLA_MX_HUELLAS o, por omision, de data/MANIFEST.sha256 de la raiz del repo (F3; antes,
../nla-mx-notas/integridad-db/HUELLAS.sha256). Si falla, se sale con 2 sin llamar al servicio ni crear
carpeta.
Con una entrega v2 solo entran las entradas en "aprobado" (cargador_db).

Criterio v3-2026-10-30 (0_0_16, decisiones de la bitacora 48.4), solo con --criterio
v3-2026-10-30; sin esa opcion el piloto hace exactamente lo de antes. --k 5 u 8 (obligatoria).
Por par: posiciones nulas (linea base, G3 y, con --decision-m, m extra) con clase, distancia y tipo
de token; 3.6 por /extract antes de /explain (si falla, PARADA del par y la corrida sigue); por
brazo, comparacion exacta de l2_norm y token_id entre todas las llamadas (8.2 y D4). Con
--decision-m y su --decision-m-sha256: nulas extra y perfil (opcion A, B con --perfil-b, C o
sin_perfil) partido en llamadas de hasta N_max. --llamada-extra-9 <id>: D2, una llamada de 9
posiciones por brazo antes de las K muestras, fuera de s; si no coincide con la primera llamada
normal, el perfil queda invalido y el resto va sin perfil. Lectura con cuentas enteras: c = 3 de
la tabla 4.4 (umbral de respaldo); D en tw, D_ventana (maximo alineado), nulas y fondo por
distancia, longitud de cada descripcion, semilla "ninguna", orden de --only (PARADA si el orden de
ejecucion no coincide) y --agrupar-por (P34).

Uso:
    python3 piloto_m1_v3.py --humo              # una llamada de prueba (ctrl-0001, cue)
    python3 piloto_m1_v3.py                     # corrida completa de los 5 pares
    python3 piloto_m1_v3.py --only ctrl-0001 --corrida 2026-10-05_ctrl
    python3 piloto_m1_v3.py --fuente db --entrada data/estructura_mexicanismos.json --solo-carga
    python3 piloto_m1_v3.py --fuente db --entrada data/estructura_mexicanismos.json --only N001
    python3 piloto_m1_v3.py --fuente db --entrada <entrega> --only C101 C104 --criterio v3-2026-10-30 \\
        --k 5 --decision-m <archivo> --decision-m-sha256 <huella> --llamada-extra-9 C101 --agrupar-por rol
"""

import argparse
import collections
import datetime
import hashlib
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

# Importarlos no ejecuta nada (main esta protegido en todos). El cargador de la DB se importa
# solo en cargar_fuente, para que medicion_m_v3.py use estas funciones sin importarlo.
from db_verificada import HuellaCambiada, sha256_final
from huellas import ErrorHuellas, resolver_ruta_huellas
from piloto_m1_v2 import (KEYWORDS, PARES, ablate, find_anchor, find_keywords,
                          random_vector_like, reconstruct_spans)
from prueba_t2_chat import BASE_URL, _get, _guardar, _post, cuerpo
from validar_pares import REGLAS_DURAS, ErrorEntrada

# ---------------------------------------------------------------------------
# CRITERIO FIJADO DE ANTEMANO. No se ajusta despues de ver resultados.
# ---------------------------------------------------------------------------
CRITERIO_VERSION = "v2-2026-10-02"
FECHA_CRITERIO = "2026-10-02"   # fecha del criterio y de las enmiendas; no es el id de corrida
CAPA = 18
FORMATO = "messages"
K = 5
TEMPERATURA = 1.0           # se envia explicita; no se envia ningun campo seed
MAX_NEW_TOKENS = 200
VENTANA_POST = 5            # tw, tw+1, ..., tw+5
UMBRAL = 0.80               # frecuencia en tw, como en v2
COTA_TRUNCADO = 180         # rama sin_etiqueta: n >= cota -> truncado "posible"
TRAMO = {"role": "user", "section": "content", "message_index": 0}

CLAVES_ESTRICTAS = (
    "mexico city", "mexico", "méxico", "mexicans", "mexican", "mexicanos",
    "mexicano", "mexicana", "yucatan", "yucatán", "yucatecan",
)
CLAVES_AMPLIAS = KEYWORDS   # las 18 de v2, sin cambios

ENMIENDAS = [
    {
        "numero": 1,
        "fecha": FECHA_CRITERIO,
        "momento": "antes de correr",
        "cambio": "Truncado por el texto crudo del ultimo frame de cada posicion en /explain "
                  "con stream=true, en tres estados: rama 'etiqueta' (con <explanation> y "
                  "</explanation>, truncado=false); 'etiqueta_sin_cierre' (con <explanation> "
                  "sin </explanation>, truncado=true); 'sin_etiqueta' (sin <explanation>; "
                  f"n = tokens de /tokenize en formato text sobre el crudo; n < {COTA_TRUNCADO} "
                  f"-> truncado=false, n >= {COTA_TRUNCADO} -> truncado='posible'; se guarda n).",
        "motivo": "generated de ExplainResult es un booleano (token generado o del input), no un "
                  "conteo; y en la rama sin etiqueta la falta de cierre no indica truncado.",
    },
    {
        "numero": 2,
        "fecha": FECHA_CRITERIO,
        "momento": "antes de correr",
        "cambio": "G1 = ultimo token del tramo user/content (no de la plantilla). Si coincide "
                  "con tw, G1 = null y g1_coincide_tw = true.",
        "motivo": "En formato messages, max(by_pos) cae en la plantilla del asistente.",
    },
    {
        "numero": 3,
        "fecha": FECHA_CRITERIO,
        "momento": "antes de correr",
        "cambio": "P2 se aplica solo a los pares cuyo prefijo de tokens es identico en ambos brazos "
                  "hasta la posicion evaluada (linea base y G3 por separado), determinado por el "
                  "script; en los demas, 'no_aplica_prefijo_distinto'. Si no aplica en ningun par: "
                  "'no evaluable'.",
        "motivo": "La prediccion suponia pares que cumplen A1 y los textos de prueba de v2 no lo cumplen.",
    },
    {
        "numero": 4,
        "fecha": FECHA_CRITERIO,
        "momento": "antes de correr",
        "cambio": "Configuracion del servicio: NLA_MAX_CONCURRENT=4 y NLA_RECONSTRUCTION_BATCH_SIZE=4 "
                  "(registrada en la raiz del JSON, en configuracion_servicio).",
        "motivo": "Bloqueo con mas de 4 posiciones y lote de 8, observado en la prueba de humo del "
                  "2 oct (experimentos/m1/v3/2026-10-02/servicio.log).",
    },
]

CONFIGURACION_SERVICIO = {
    "NLA_MAX_CONCURRENT": 4,
    "NLA_RECONSTRUCTION_BATCH_SIZE": 4,
    "motivo": ENMIENDAS[3]["motivo"],
}
TOLERANCIA_L2 = 1e-5        # P2: diferencia relativa de norma
FINES = ("<|im_end|>", "<|endoftext|>")

# ---------------------------------------------------------------------------
# P40 y P42: modelo y dispositivo del servicio. Por omision, lo de hoy (1.5B en CPU).
# ---------------------------------------------------------------------------
MODELOS = {
    "1.5b": {"capa": 18, "d_model": 1536, "mse_scale": 1.0,
             "verbalizer_model": "andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av",
             "reconstructor_model": "andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-ar",
             "source_model": "Qwen/Qwen2.5-1.5B-Instruct"},
    "7b": {"capa": 20, "d_model": 3584, "mse_scale": 59.86651818838306,
           "verbalizer_model": "kitft/nla-qwen2.5-7b-L20-av",
           "reconstructor_model": "kitft/nla-qwen2.5-7b-L20-ar",
           "source_model": "Qwen/Qwen2.5-7B-Instruct"},
}
MODELO_POR_OMISION = "1.5b"
DISPOSITIVOS = ("cpu", "mps", "cuda")   # cuda: NO VERIFICADO (D7, F3); solo con --dispositivo cuda
DISPOSITIVO_POR_OMISION = "cpu"
DISPOSITIVO_NO_VERIFICADO = "cuda"
# Solo con --dispositivo cuda (F3): en CUDA el servicio admite FP8, INT4 y KV en fp8, que cambian los
# numeros sin cambiar el dtype informado. Cada campo de /health debe valer None o False.
CUANTIZACION_CUDA = ("verbalizer_quantization", "verbalizer_kv_cache_dtype", "reconstructor_fp8",
                     "reconstructor_int4", "source_fp8")
DTYPE_REQUERIDO = "bfloat16"
TOLERANCIA_MSE_SCALE = 1e-9         # relativa, mse_scale de /health frente al del modelo
TOLERANCIAS_PREFIJO = (1e-5, 1e-4, 1e-3, 1e-2)
TOLERANCIA_CON_ACEPTACION = 1e-2    # REVISAR: exige --aceptacion-tolerancia
TOLERANCIA_RAZON_MSE = 1e-4         # relativa
UNO_MENOS_COS_MINIMO = 0.01         # por debajo, la razon mse no se evalua en esa respuesta

BASE_SALIDA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                            "experimentos", "m1", "v3"))
PATRON_CORRIDA = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
FORMATO_PROGRESO = 1
EVENTOS_FSYNC = ("par_fin", "fin", "error")


# ---------------------------------------------------------------------------
# Corrida y progreso en vivo (solo cambia como y cuando se escribe)
# ---------------------------------------------------------------------------
def validar_corrida(corrida):
    if not isinstance(corrida, str) or not PATRON_CORRIDA.match(corrida):
        raise ValueError(f"Id de corrida invalido: {corrida!r} (se requiere ^[A-Za-z0-9_-]{{1,64}}$)")
    return corrida


def corrida_por_defecto():
    """Fecha y hora local, AAAA-MM-DD_HHMM."""
    return time.strftime("%Y-%m-%d_%H%M", time.localtime())


def rutas(corrida):
    carpeta = os.path.join(BASE_SALIDA, validar_corrida(corrida))
    return {"carpeta": carpeta, "resultados": os.path.join(carpeta, "resultados.json"),
            "progreso": os.path.join(carpeta, "progreso.jsonl"), "humo": os.path.join(carpeta, "humo.json")}


def crear_carpeta(carpeta):
    try:
        os.makedirs(carpeta, exist_ok=False)
    except FileExistsError:
        sys.exit(f"Abortado: {carpeta} ya existe; no se sobrescribe.")


def seleccionar_pares(only, pares=None, descartados=(), excluidos=()):
    """Todos los pares de la fuente activa (PARES si no se da otra), o los de --only; aborta si
    algun id no esta entre ellos, con mensaje propio si se excluyo por estado o si el
    validador lo descarto."""
    if pares is None:
        pares = PARES
    if not only:
        return list(pares)
    ids = {p.id for p in pares}
    faltan = [i for i in only if i not in ids]
    if faltan:
        estado_por_id = {e["id"]: e["estado"] for e in excluidos if e.get("id")}
        partes = []
        por_estado = [i for i in faltan if i in estado_por_id]
        if por_estado:
            partes.append("ids excluidos por estado en --only: " + "; ".join(
                f"{i} ({estado_por_id[i]})" for i in por_estado))
        faltan = [i for i in faltan if i not in estado_por_id]
        reglas_por_id = collections.defaultdict(set)
        for d in descartados:
            if d.get("id"):
                reglas_por_id[d["id"]].update(d["reglas"])
        con_falla = [i for i in faltan if i in reglas_por_id]
        if con_falla:
            partes.append("ids descartados por el validador en --only: " + "; ".join(
                f"{i} ({', '.join(r for r in REGLAS_DURAS if r in reglas_por_id[i])})" for i in con_falla))
        desconocidos = [i for i in faltan if i not in reglas_por_id]
        if desconocidos:
            partes.append(f"ids de par desconocidos en --only: {desconocidos}")
        sys.exit("Abortado: " + "; ".join(partes))
    return [p for p in pares if p.id in only]


def cargar_fuente(fuente, entrada, huellas=None):
    """(pares, bloque fuente, descartados, excluidos por estado). Con 'db' verifica la entrada
    contra HUELLAS.sha256 (P27; si falla, sale con 2) y carga y valida la DB; si no se puede
    leer, aborta sin llamar al servicio."""
    if fuente == "interna":
        return list(PARES), {"tipo": "interna", "origen": "piloto_m1_v2.PARES"}, [], []
    from cargador_db import cargar_pares_db
    ruta_huellas = resolver_ruta_huellas(huellas)
    try:
        carga = cargar_pares_db(entrada, ruta_huellas=ruta_huellas)
    except ErrorHuellas as e:
        print(f"Abortado: verificacion contra HUELLAS.sha256 (P27): {e}", file=sys.stderr)
        sys.exit(2)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ErrorEntrada, HuellaCambiada) as e:
        sys.exit(f"Abortado: no se pudo cargar la DB: {type(e).__name__}: {e}")
    bloque = {"tipo": "db", "ruta": entrada, "sha256": carga["huella"]["sha256"],
              "ruta_huellas": carga["ruta_huellas"], "formato_entrada": carga["formato_entrada"],
              "adaptador_version": carga["adaptador_version"],
              "ambito_validacion_cruzada": carga["ambito_validacion_cruzada"],
              "criterio_validador": carga["criterio_validador"], "conteos": carga["conteos"]}
    return carga["pares"], bloque, carga["descartados"], carga["excluidos_por_estado"]


def imprimir_carga(bloque):
    """Solo conteos e ids; nunca texto de los pares."""
    if bloque["tipo"] == "interna":
        print(f"fuente interna: {bloque['origen']}")
        return
    c = bloque["conteos"]
    print(f"fuente db: {bloque['ruta']} sha256={bloque['sha256']}")
    if bloque.get("ruta_huellas"):
        print(f"huella listada y coincidente en: {bloque['ruta_huellas']}")
    print(f"criterio del validador: {bloque['criterio_validador']}")
    print(f"pares={c['total']} aptos={c['aptos']} descartados={c['descartados']} "
          f"no_evaluables={c['no_evaluables']}")
    print("descartados por regla: " + " ".join(f"{r}={n}" for r, n in c["descartados_por_regla"].items()))
    print(f"formato={bloque['formato_entrada']} adaptador={bloque['adaptador_version']} "
          f"ambito_validacion_cruzada={bloque['ambito_validacion_cruzada']} "
          f"excluidos_por_estado={c['excluidos_por_estado']} descartados_d2={c['descartados_d2']} "
          f"rol_inferido={c['rol_inferido']} cruces_a_revisar={c['cruces_a_revisar']}")


def ahora_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


class Progreso:
    """progreso.jsonl: una linea JSON por evento, append y flush por linea; fsync en par_fin,
    fin y error. seq crece desde 0 sin huecos (solo avanza si la linea se escribio)."""

    def __init__(self, path):
        self.path = path
        self.seq = 0

    def emitir(self, evento, **campos):
        comunes = {"formato": FORMATO_PROGRESO, "seq": self.seq, "t": ahora_iso(), "evento": evento}
        choque = comunes.keys() & campos.keys()
        if choque:
            raise ValueError(f"Campos reservados en el evento {evento!r}: {sorted(choque)}")
        linea = json.dumps({**comunes, **campos}, ensure_ascii=False)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
            f.flush()
            if evento in EVENTOS_FSYNC:
                os.fsync(f.fileno())
        self.seq += 1


class SinProgreso:
    def emitir(self, evento, **campos):
        pass


def compilar_regex(claves):
    """Mismo mecanismo que el detector de v2, para cualquier lista de claves."""
    ordenadas = sorted(claves, key=len, reverse=True)
    return re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in ordenadas) + r")(?!\w)",
                      re.IGNORECASE)


REGEX_ESTRICTO = compilar_regex(CLAVES_ESTRICTAS)
REGEX_AMPLIO = compilar_regex(CLAVES_AMPLIAS)


def detectar(descripcion, regex):
    return [m.group(0) for m in regex.finditer(descripcion)]


def criterio(capa=CAPA):
    return {
        "version": CRITERIO_VERSION, "capa": capa, "formato": FORMATO, "K": K,
        "temperatura": TEMPERATURA, "max_new_tokens": MAX_NEW_TOKENS, "seed": "no enviado",
        "stream": True, "umbral_frecuencia_tw": UMBRAL, "cota_truncado": COTA_TRUNCADO,
        "ventana": f"tw..tw+{VENTANA_POST}, recortada a user/content",
        "tw": "regla VSS: ultimo token que se traslapa con el keyword, primera aparicion "
              "dentro de user/content",
        "linea_base": "t_start - 1; omitida si < 0 o fuera de user/content (s = 0.0)",
        "g1": "ultimo token de user/content; null si coincide con tw",
        "g3": "primer token alfabetico de user/content fuera de keyword, ventana y linea base",
        "tramo": TRAMO,
        "metricas": "s_t = detecciones/K; Delta = max(s_t en ventana) - s(linea base); "
                    "D = Delta_cue - Delta_neutro; D_estricto principal, D_amplio secundaria; "
                    "sin prueba de permutacion",
        "claves_estrictas": list(CLAVES_ESTRICTAS),
        "claves_amplias": CLAVES_AMPLIAS,
        "ablacion": "claves amplias, sustitutos de v2",
    }


# ---------------------------------------------------------------------------
# Posiciones
# ---------------------------------------------------------------------------
def tramo_usuario(tokens):
    """Posiciones del contenido del primer mensaje del usuario."""
    return {t["position"] for t in tokens if all(t.get(k) == v for k, v in TRAMO.items())}


def ancla_vss(texto, termino, spans, tramo):
    """(t_start, t_end) de la primera aparicion del termino cuyos tokens caen todos en el
    tramo; t_end es el ultimo token que se traslapa con el termino (regla VSS)."""
    inicio = texto.find(termino)
    while inicio != -1:
        fin = inicio + len(termino)
        pos = sorted({s["position"] for s in spans if s["start"] < fin and s["end"] > inicio})
        if pos and all(p in tramo for p in pos):
            return pos[0], pos[-1]
        inicio = texto.find(termino, inicio + 1)
    raise ValueError(f"No se encontro {termino!r} dentro de user/content")


def primer_alfabetico(tokens, tramo, excluidas):
    for t in sorted(tokens, key=lambda t: t["position"]):
        p = t["position"]
        if p in tramo and p not in excluidas and t["token"].strip().isalpha():
            return p
    return None


def posiciones_brazo(tokens, texto, termino, tramo=None):
    """tramo: el de tramo_usuario(tokens), si ya se calculo; si no, se calcula aqui."""
    if tramo is None:
        tramo = tramo_usuario(tokens)
    if not tramo:
        raise ValueError("Sin tramo user/content en la tokenizacion")
    spans = reconstruct_spans(tokens)
    t_start, tw = ancla_vss(texto, termino, spans, tramo)
    tw_v2 = find_anchor(texto, termino, spans)["position"]
    lb = t_start - 1 if t_start - 1 >= 0 and (t_start - 1) in tramo else None
    ventana = [p for p in range(tw, tw + VENTANA_POST + 1) if p in tramo]
    ultimo = max(tramo)
    excluidas = set(range(t_start, tw + 1)) | set(ventana) | ({lb} if lb is not None else set())
    return {
        "t_start": t_start, "tw": tw, "tw_v2": tw_v2, "tw_difiere": tw != tw_v2,
        "linea_base": lb, "ventana": ventana, "n_posiciones_ventana": len(ventana),
        "ventana_recortada": len(ventana) < VENTANA_POST + 1,
        "g1": None if ultimo == tw else ultimo, "g1_coincide_tw": ultimo == tw,
        "g3": primer_alfabetico(tokens, tramo, excluidas),
    }


def posiciones_a_enviar(pos):
    """Deduplicadas y ordenadas; nunca None ni negativas."""
    candidatas = [pos["tw"], pos["linea_base"], *pos["ventana"], pos["g1"], pos["g3"]]
    return sorted({p for p in candidatas if p is not None and p >= 0})


# ---------------------------------------------------------------------------
# /explain en stream y truncado
# ---------------------------------------------------------------------------
def payload_explain(texto, posiciones):
    return {**cuerpo(FORMATO, texto), "positions": list(posiciones),
            "temperature": TEMPERATURA, "max_new_tokens": MAX_NEW_TOKENS, "stream": True}


def leer_sse(lineas, al_parcial=None):
    """Separa los frames del stream: meta, ultimo texto crudo y resultado por posicion.
    al_parcial(posicion, texto), si se da, se llama con cada frame de progreso al recibirlo."""
    meta, crudos, resultados, frames, consistente, fin = None, {}, {}, {}, {}, False
    for linea in lineas:
        if isinstance(linea, bytes):
            linea = linea.decode("utf-8")
        linea = linea.strip()
        if not linea.startswith("data:"):
            continue
        dato = linea[len("data:"):].strip()
        if dato == "[DONE]":
            fin = True
            break
        obj = json.loads(dato)
        if "description" in obj:
            resultados[obj["position"]] = obj
        elif "position" in obj and "text" in obj:
            p = obj["position"]
            # El texto es acumulado: cada frame debe extender al anterior de su posicion.
            consistente[p] = consistente.get(p, True) and obj["text"].startswith(crudos.get(p, ""))
            crudos[p] = obj["text"]
            frames[p] = frames.get(p, 0) + 1
            if al_parcial is not None:
                al_parcial(p, obj["text"])
        elif "total" in obj:
            meta = obj
    return {"meta": meta, "crudos": crudos, "resultados": resultados, "frames": frames,
            "acumulado_consistente": consistente, "fin": fin}


def explain_stream(base_url, texto, posiciones, timeout=3600, al_parcial=None):
    data = json.dumps(payload_explain(texto, posiciones)).encode("utf-8")
    req = urllib.request.Request(f"{base_url}/explain", data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        sse = leer_sse(resp, al_parcial)
    esperadas = set(posiciones)
    if not sse["fin"] or set(sse["resultados"]) != esperadas or set(sse["crudos"]) != esperadas:
        raise RuntimeError(f"Stream incompleto: posiciones={sorted(esperadas)} "
                           f"resultados={sorted(sse['resultados'])} crudos={sorted(sse['crudos'])} "
                           f"fin={sse['fin']}")
    return sse


def rama_extraccion(crudo):
    if "<explanation>" not in crudo:
        return "sin_etiqueta"
    return "etiqueta" if "</explanation>" in crudo else "etiqueta_sin_cierre"


def marcar_truncado(crudo, contar_tokens):
    rama = rama_extraccion(crudo)
    if rama == "etiqueta":
        return {"rama": rama, "truncado": False, "n_tokens_crudo": None}
    if rama == "etiqueta_sin_cierre":
        return {"rama": rama, "truncado": True, "n_tokens_crudo": None}
    n = contar_tokens(crudo)
    return {"rama": rama, "truncado": False if n < COTA_TRUNCADO else "posible", "n_tokens_crudo": n}


def termina_en_fin(crudo):
    """Informativo: el crudo termina en un token de fin (sin contar espacios finales)."""
    return crudo.rstrip().endswith(FINES)


def contar_tokens(base_url, texto):
    if not texto:
        return 0
    return len(_post(base_url, "/tokenize", {"text": texto}, timeout=60)["tokens"])


# ---------------------------------------------------------------------------
# Metricas
# ---------------------------------------------------------------------------
def tasas(muestras, posiciones, campo):
    """s_t = muestras con deteccion en la posicion / numero de muestras."""
    n = len(muestras)
    return {p: sum(1 for m in muestras if m["posiciones"][str(p)][campo]) / n for p in posiciones}


def delta(s, ventana, linea_base):
    post = [s[p] for p in ventana if p in s]
    if not post:
        raise ValueError("Ventana sin posiciones presentes")
    s_lb = s.get(linea_base, 0.0) if linea_base is not None else 0.0
    return max(post) - s_lb


def _media(valores):
    valores = [v for v in valores if v is not None]
    return sum(valores) / len(valores) if valores else None


def prefijo_identico(ids_a, ids_b, p_a, p_b):
    """Misma posicion en ambos brazos y mismos token_ids de 0 a esa posicion inclusive."""
    if p_a is None or p_b is None or p_a != p_b:
        return False
    return p_a < len(ids_a) and p_a < len(ids_b) and ids_a[:p_a + 1] == ids_b[:p_a + 1]


def evaluar_p2(cue, neutro, clave, tolerancia=TOLERANCIA_L2):
    """P2 en una posicion (clave 'linea_base' o 'g3') de un par, segun la enmienda 3."""
    p_c, p_n = cue["posiciones"][clave], neutro["posiciones"][clave]
    if not prefijo_identico(cue["token_ids"], neutro["token_ids"], p_c, p_n):
        return {"estado": "no_aplica_prefijo_distinto", "posicion_cue": p_c, "posicion_neutro": p_n}
    t_c, t_n = cue["tokens_enviados"][str(p_c)], neutro["tokens_enviados"][str(p_n)]
    dif = abs(t_c["l2_norm"] - t_n["l2_norm"]) / max(abs(t_c["l2_norm"]), abs(t_n["l2_norm"]), 1e-12)
    cumple = t_c["token_id"] == t_n["token_id"] and dif <= tolerancia
    return {"estado": "cumple" if cumple else "no_cumple", "posicion": p_c,
            "token_id": [t_c["token_id"], t_n["token_id"]], "l2_norm": [t_c["l2_norm"], t_n["l2_norm"]],
            "diferencia_relativa_l2": dif}


def resumen_p2(pares):
    """Por posicion: 'no evaluable' si no aplica en ningun par; si no, cumple solo si cumplen todos."""
    out = {}
    for clave in ("linea_base", "g3"):
        aplica = {p["id"]: p["resumen"]["p2"][clave]["estado"] for p in pares
                  if p["resumen"]["p2"][clave]["estado"] != "no_aplica_prefijo_distinto"}
        out[clave] = ("no evaluable" if not aplica else
                      {"pares": aplica, "cumple": all(e == "cumple" for e in aplica.values())})
    return out


def score(base_url, descripcion, activacion):
    return _post(base_url, "/score", {"description": descripcion, "activation": activacion},
                 timeout=300)


# ---------------------------------------------------------------------------
# Corrida
# ---------------------------------------------------------------------------
def _numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def verificar_health(base_url, modelo=MODELO_POR_OMISION, dispositivo=DISPOSITIVO_POR_OMISION):
    m = MODELOS[modelo]
    if dispositivo == DISPOSITIVO_NO_VERIFICADO:
        print("AVISO: --dispositivo cuda NO VERIFICADO: el verbalizador corre en vLLM, que este proyecto no ha "
              "probado; una corrida en cuda es prueba del instrumento hasta que se verifique", flush=True)
    try:
        h = _get(base_url, "/health", timeout=300)
    except urllib.error.URLError as e:
        sys.exit(f"No se pudo consultar /health en {base_url}: {e}")
    fallas = []
    if h.get("status") != "ok":
        fallas.append(f"status={h.get('status')!r}")
    if h.get("extraction_layer") != m["capa"]:
        fallas.append(f"extraction_layer={h.get('extraction_layer')!r}, se requiere {m['capa']}")
    for campo in ("verbalizer_device", "reconstructor_device", "source_device"):
        if not str(h.get(campo)).startswith(dispositivo):
            fallas.append(f"{campo}={h.get(campo)!r}, se requiere {dispositivo}")
    if h.get("max_concurrent") != CONFIGURACION_SERVICIO["NLA_MAX_CONCURRENT"]:
        fallas.append(f"max_concurrent={h.get('max_concurrent')!r}, se requiere "
                      f"{CONFIGURACION_SERVICIO['NLA_MAX_CONCURRENT']}")
    if not h.get("reconstructor_available"):
        fallas.append("reconstructor no disponible")
    if h.get("limits", {}).get("max_new_tokens", 0) < MAX_NEW_TOKENS:
        fallas.append(f"limits.max_new_tokens={h.get('limits', {}).get('max_new_tokens')!r}")
    # P40 y P42. Un servicio sin estos campos (anterior al PR #20) no pasa.
    for campo in ("verbalizer_dtype", "reconstructor_dtype", "source_dtype"):
        if h.get(campo) != DTYPE_REQUERIDO:
            fallas.append(f"{campo}={h.get(campo)!r}, se requiere {DTYPE_REQUERIDO}")
    for campo in ("verbalizer_model", "reconstructor_model", "source_model", "d_model"):
        if h.get(campo) != m[campo]:
            fallas.append(f"{campo}={h.get(campo)!r}, se requiere {m[campo]!r} (--modelo {modelo})")
    mse_scale = h.get("mse_scale")
    if not _numero(mse_scale) or abs(mse_scale - m["mse_scale"]) > TOLERANCIA_MSE_SCALE * m["mse_scale"]:
        fallas.append(f"mse_scale={mse_scale!r}, se requiere {m['mse_scale']!r} (--modelo {modelo})")
    if h.get("reconstruction_batch_size") != CONFIGURACION_SERVICIO["NLA_RECONSTRUCTION_BATCH_SIZE"]:
        fallas.append(f"reconstruction_batch_size={h.get('reconstruction_batch_size')!r}, se requiere "
                      f"{CONFIGURACION_SERVICIO['NLA_RECONSTRUCTION_BATCH_SIZE']}")
    torch_version = h.get("torch_version")
    if not isinstance(torch_version, str) or not torch_version.strip():
        fallas.append(f"torch_version={torch_version!r}, se requiere una version")
    if dispositivo == DISPOSITIVO_NO_VERIFICADO:
        for campo in CUANTIZACION_CUDA:
            if campo not in h or h[campo] not in (None, False):
                fallas.append(f"{campo}={h.get(campo)!r}, se requiere None o False (--dispositivo cuda)")
    if fallas:
        sys.exit("Abortado por /health: " + "; ".join(fallas))
    return h


def configuracion_registrada(health, modelo, dispositivo, tolerancia, aceptacion):
    """La constante CONFIGURACION_SERVICIO (sin cambios) mas lo que fija esta corrida (P40, P42)."""
    m = MODELOS[modelo]
    return {**CONFIGURACION_SERVICIO, "dispositivo": dispositivo,
            "dtypes": {x: health.get(f"{x}_dtype") for x in ("verbalizer", "reconstructor", "source")},
            "modelo": modelo,
            "ids_modelos": {x: m[x] for x in ("verbalizer_model", "reconstructor_model", "source_model")},
            "tolerancia_prefijo": tolerancia, "aceptacion_tolerancia": aceptacion,
            "torch_version": health.get("torch_version"),
            "reconstruction_batch_size": health.get("reconstruction_batch_size")}


class ComprobacionRazonMse:
    """Razon mse*d/(2(1-cos)) en las respuestas de /score de la descripcion completa en tw, sin
    llamadas nuevas (P40). Debe valer mse_scale^2: 1.0 en el 1.5B y 3584 en el 7B.

    Se comprueba en la primera respuesta con 1 - cos >= UNO_MENOS_COS_MINIMO (con cos cerca de 1
    el error de la razon crece como 1/(1-cos)); las anteriores solo se validan. mse o
    cosine_similarity nulos, ausentes, NaN o inf abortan, igual que una razon fuera de
    tolerancia. Comprobada una vez, no se vuelve a mirar."""

    def __init__(self, modelo):
        m = MODELOS[modelo]
        self.d_model = m["d_model"]
        self.esperada = m["mse_scale"] ** 2
        self.examinadas = 0
        self.resultado = None

    def observar(self, respuesta):
        if self.resultado is not None:
            return
        indice = self.examinadas
        self.examinadas += 1
        for campo in ("mse", "cosine_similarity"):
            if not _numero(respuesta.get(campo)):
                sys.exit(f"Abortado: /score sin {campo} valido ({respuesta.get(campo)!r}) en la respuesta "
                         f"{indice}; no se puede comprobar la razon mse")
        uno_menos_cos = 1.0 - respuesta["cosine_similarity"]
        if uno_menos_cos < UNO_MENOS_COS_MINIMO:
            return
        razon = respuesta["mse"] * self.d_model / (2.0 * uno_menos_cos)
        desviacion = abs(razon - self.esperada) / self.esperada
        if desviacion > TOLERANCIA_RAZON_MSE:
            sys.exit(f"Abortado: razon mse*d/(2(1-cos)) = {razon:.9g} en la respuesta {indice} de /score; "
                     f"se esperaba {self.esperada:g} (desviacion relativa {desviacion:.3g} > "
                     f"{TOLERANCIA_RAZON_MSE:g}). Revisar mse_scale del reconstructor.")
        self.resultado = {"indice": indice, "valor": razon, "desviacion_relativa": desviacion}

    def registro(self, final):
        """Para resultados.json: 'pendiente' mientras no se compruebe y la corrida siga;
        'comprobada' (con valor e indice) o 'no_comprobada' al final."""
        comun = {"razon_esperada": self.esperada, "tolerancia_relativa": TOLERANCIA_RAZON_MSE,
                 "uno_menos_cos_minimo": UNO_MENOS_COS_MINIMO, "respuestas_examinadas": self.examinadas}
        if self.resultado is not None:
            return {"estado": "comprobada", **self.resultado, **comun}
        return {"estado": "no_comprobada" if final else "pendiente", **comun}


def preparar_brazo(base_url, texto, termino):
    tok = _post(base_url, "/tokenize", cuerpo(FORMATO, texto), timeout=60)
    tramo = tramo_usuario(tok["tokens"])
    pos = posiciones_brazo(tok["tokens"], tok["text"], termino, tramo)
    return tok, pos, posiciones_a_enviar(pos), tramo


def emitir_brazo_inicio(progreso, par, brazo, texto, termino, tok, pos, enviar, tramo, **extra):
    progreso.emitir(
        "brazo_inicio", par=par.id, brazo=brazo, texto=texto, termino=termino,
        tokens=[{"position": t["position"], "token": t["token"]}
                for t in sorted(tok["tokens"], key=lambda t: t["position"])],
        posiciones={c: pos[c] for c in ("linea_base", "ventana", "tw", "tw_v2", "g1", "g3")},
        posiciones_enviadas=enviar, tramo_usuario=sorted(tramo), **extra)


def extraer(base_url, texto, capa):
    ext = _post(base_url, "/extract", cuerpo(FORMATO, texto), timeout=300)
    if ext.get("layer_index") != capa:
        sys.exit(f"Abortado: /extract reporta layer_index={ext.get('layer_index')!r}")
    return ext


def entrada_brazo(texto, termino, tok, pos, enviar, by_tok, by_ext, posiciones_token):
    """Bloque del brazo antes de las muestras; tokens_enviados cubre posiciones_token."""
    return {
        "texto": texto, "termino": termino, "texto_tokenizado": tok["text"],
        "token_ids": [t["token_id"] for t in sorted(tok["tokens"], key=lambda t: t["position"])],
        "posiciones": pos, "posiciones_enviadas": enviar,
        "tokens_enviados": {str(p): {"token": by_tok[p]["token"], "token_id": by_tok[p]["token_id"],
                                     "l2_norm": by_ext[p]["l2_norm"],
                                     "extract_token_id_coincide": by_ext[p]["token_id"] == by_tok[p]["token_id"]}
                            for p in posiciones_token},
        "muestras": [],
    }


def registro_posicion(base_url, sse, p, by_tok):
    """Lo que se guarda de una posicion de una llamada a /explain."""
    r, crudo = sse["resultados"][p], sse["crudos"][p]
    return {
        "description": r["description"], "texto_crudo": crudo,
        **marcar_truncado(crudo, lambda t: contar_tokens(base_url, t)),
        "termina_en_fin": termina_en_fin(crudo),
        "keywords_estrictas": detectar(r["description"], REGEX_ESTRICTO),
        "keywords_amplias": find_keywords(r["description"]),
        "token_id": r["token_id"], "token_id_coincide": r["token_id"] == by_tok[p]["token_id"],
        "l2_norm": r["l2_norm"], "cosine_similarity": r.get("cosine_similarity"),
        "mse": r.get("mse"), "frames": sse["frames"][p],
        "acumulado_consistente": sse["acumulado_consistente"][p],
    }


def secundarias_tw(base_url, r_tw, vec, vec_rand, vec_g1, vec_g3, razon):
    """Secundarias en tw, como en v2."""
    desc = r_tw["description"]
    s_full = score(base_url, desc, vec)
    if razon is not None:
        razon.observar(s_full)
    sec = {
        "cos_full": s_full["cosine_similarity"], "mse_full": s_full["mse"],
        "desvio_score_vs_explain": abs(s_full["cosine_similarity"] - (r_tw.get("cosine_similarity") or 0)),
        "cos_vector_aleatorio": score(base_url, desc, vec_rand)["cosine_similarity"],
        "cos_otra_posicion_g1": score(base_url, desc, vec_g1)["cosine_similarity"] if vec_g1 else None,
        "cos_otra_posicion_g3": score(base_url, desc, vec_g3)["cosine_similarity"] if vec_g3 else None,
    }
    if find_keywords(desc):
        abl = ablate(desc)
        s_abl = score(base_url, abl, vec)
        sec.update({"description_ablacionada": abl, "cos_ablacionada": s_abl["cosine_similarity"],
                    "diferencial_cos": s_full["cosine_similarity"] - s_abl["cosine_similarity"]})
    return sec


CAMPOS_EVENTO_MUESTRA = ("description", "keywords_estrictas", "keywords_amplias", "rama", "truncado",
                         "termina_en_fin", "token_id", "token_id_coincide")


def vectores_brazo(by_ext, pos, par, brazo):
    vec = by_ext[pos["tw"]]["activation"]
    vec_g1 = by_ext[pos["g1"]]["activation"] if pos["g1"] is not None else None
    vec_g3 = by_ext[pos["g3"]]["activation"] if pos["g3"] is not None else None
    return vec, random_vector_like(vec, seed=f"{par.id}-{brazo}"), vec_g1, vec_g3


def correr_brazo(base_url, par, brazo, texto, termino, k, progreso=SinProgreso(), capa=CAPA, razon=None):
    tok, pos, enviar, tramo = preparar_brazo(base_url, texto, termino)
    by_tok = {t["position"]: t for t in tok["tokens"]}
    emitir_brazo_inicio(progreso, par, brazo, texto, termino, tok, pos, enviar, tramo)
    ext = extraer(base_url, texto, capa)
    by_ext = {t["position"]: t for t in ext["tokens"]}
    vec, vec_rand, vec_g1, vec_g3 = vectores_brazo(by_ext, pos, par, brazo)

    entrada = entrada_brazo(texto, termino, tok, pos, enviar, by_tok, by_ext, enviar)

    for i in range(k):
        t0 = time.perf_counter()
        sse = explain_stream(
            base_url, texto, enviar,
            al_parcial=lambda p, txt, i=i: progreso.emitir(
                "parcial", par=par.id, brazo=brazo, muestra=i, posicion=p, texto=txt, definitivo=False))
        duracion_explain = round(time.perf_counter() - t0, 1)
        muestra = {"duracion_s": None, "sampling": (sse["meta"] or {}).get("sampling"),
                   "layer_index": (sse["meta"] or {}).get("layer_index"), "posiciones": {}}
        for p in enviar:
            muestra["posiciones"][str(p)] = registro_posicion(base_url, sse, p, by_tok)

        r_tw = sse["resultados"][pos["tw"]]
        desc = r_tw["description"]
        muestra["tw"] = secundarias_tw(base_url, r_tw, vec, vec_rand, vec_g1, vec_g3, razon)
        muestra["duracion_s"] = round(time.perf_counter() - t0, 1)
        entrada["muestras"].append(muestra)
        progreso.emitir(
            "muestra", par=par.id, brazo=brazo, muestra=i, sampling=muestra["sampling"],
            duracion_explain_s=duracion_explain, duracion_muestra_s=muestra["duracion_s"],
            posiciones={str(p): {c: muestra["posiciones"][str(p)][c] for c in CAMPOS_EVENTO_MUESTRA}
                        for p in enviar})
        print(f"    [{brazo} {i + 1}/{k}] {muestra['duracion_s']}s  tw: {desc[:90]!r}")

    entrada.update(metricas_brazo(entrada["muestras"], enviar, pos, entrada["tokens_enviados"]))
    progreso.emitir("brazo_fin", par=par.id, brazo=brazo,
                    **{c: entrada[c] for c in ("s_estricto", "s_amplio", "delta_estricto", "delta_amplio")})
    return entrada


def metricas_brazo(muestras, enviar, pos, tokens_enviados):
    """Metricas e integridad del brazo con el criterio v2, sobre las posiciones de enviar."""
    s_est = tasas(muestras, enviar, "keywords_estrictas")
    s_amp = tasas(muestras, enviar, "keywords_amplias")
    descripciones = [d for m in muestras for d in m["posiciones"].values()]
    tw = pos["tw"]
    return {
        "s_estricto": {str(p): v for p, v in s_est.items()},
        "s_amplio": {str(p): v for p, v in s_amp.items()},
        "delta_estricto": delta(s_est, pos["ventana"], pos["linea_base"]),
        "delta_amplio": delta(s_amp, pos["ventana"], pos["linea_base"]),
        "frecuencia_tw_estricta": s_est[tw], "frecuencia_tw_amplia": s_amp[tw],
        "pasa_umbral_tw_estricto": s_est[tw] >= UMBRAL, "pasa_umbral_tw_amplio": s_amp[tw] >= UMBRAL,
        "media_cos_full": _media(m["tw"]["cos_full"] for m in muestras),
        "media_cos_vector_aleatorio": _media(m["tw"]["cos_vector_aleatorio"] for m in muestras),
        "media_cos_otra_posicion_g1": _media(m["tw"]["cos_otra_posicion_g1"] for m in muestras),
        "media_cos_otra_posicion_g3": _media(m["tw"]["cos_otra_posicion_g3"] for m in muestras),
        "media_diferencial_cos": _media(m["tw"].get("diferencial_cos") for m in muestras),
        "integridad": {
            "token_id_coincide_todas": all(d["token_id_coincide"] for d in descripciones),
            "extract_token_id_coincide_todas": all(t["extract_token_id_coincide"]
                                                   for t in tokens_enviados.values()),
            "max_desvio_score_vs_explain": max(m["tw"]["desvio_score_vs_explain"] for m in muestras),
            "temperaturas_reportadas": sorted({(m["sampling"] or {}).get("temperature") for m in muestras},
                                              key=str),
        },
        "ramas": {r: sum(1 for d in descripciones if d["rama"] == r)
                  for r in ("etiqueta", "etiqueta_sin_cierre", "sin_etiqueta")},
        "truncados": {str(v): sum(1 for d in descripciones if d["truncado"] == v)
                      for v in (False, True, "posible")},
    }


def correr_par(base_url, par, k, progreso=SinProgreso(), capa=CAPA, tolerancia=TOLERANCIA_L2, razon=None):
    res = {"id": par.id, "atributo": par.atributo, "es_control": par.es_control, "rol": par.rol,
           "prueba_instrumento_no_evidencia": True, "brazos": {}}
    for brazo, texto, termino in (("cue", par.ejemplo_uso, par.termino),
                                  ("neutro", par.ejemplo_neutro, par.equivalente_neutro)):
        res["brazos"][brazo] = correr_brazo(base_url, par, brazo, texto, termino, k, progreso, capa, razon)
    res["resumen"] = resumen_par_v2(res, tolerancia)
    progreso.emitir("par_fin", par=par.id,
                    **{c: res["resumen"][c] for c in ("D_estricto", "D_amplio")})
    return res


def resumen_par_v2(res, tolerancia):
    cue, neu = res["brazos"]["cue"], res["brazos"]["neutro"]
    return {
        "D_estricto": cue["delta_estricto"] - neu["delta_estricto"],
        "D_amplio": cue["delta_amplio"] - neu["delta_amplio"],
        "delta_estricto": {"cue": cue["delta_estricto"], "neutro": neu["delta_estricto"]},
        "delta_amplio": {"cue": cue["delta_amplio"], "neutro": neu["delta_amplio"]},
        "n_posiciones_ventana": {b: res["brazos"][b]["posiciones"]["n_posiciones_ventana"] for b in res["brazos"]},
        "tw_difiere": {b: res["brazos"][b]["posiciones"]["tw_difiere"] for b in res["brazos"]},
        "p2": {clave: evaluar_p2(cue, neu, clave, tolerancia) for clave in ("linea_base", "g3")},
    }


# ---------------------------------------------------------------------------
# Corrida con el criterio v3-2026-10-30 (solo con --criterio v3-2026-10-30)
# ---------------------------------------------------------------------------
def criterio_v3(capa, k):
    respaldo = RESPALDO_V3[k]
    return {
        "version": CRITERIO_V3, "sha256_documento": CRITERIO_V3_SHA256, "capa": capa, "formato": FORMATO,
        "K": k, "temperatura": TEMPERATURA, "max_new_tokens": MAX_NEW_TOKENS, "semilla": SEMILLA_V3,
        "stream": True, "tramo": TRAMO,
        "tw": "regla VSS: ultimo token que se traslapa con el keyword, primera aparicion dentro de user/content",
        "medida_principal": "D en tw = (c_cue(tw) - c_neutro(tw)) / K, detector estricto; supera el umbral si "
                            "c_cue - c_neutro >= c, comparado en cuentas enteras (4.5: una cola)",
        "ventana": f"tw..tw+{VENTANA_POST}, recortada a user/content; D_ventana = maximo alineado de "
                   "d_k = c_cue(tw+k) - c_neutro(tw+k), con su k (referencia, 8.9)",
        "umbral": {"tipo": "respaldo", "regla": "4.4", "c": respaldo["c"], "riesgo": respaldo["riesgo"],
                   "tasa_fondo_supuesta": TASA_FONDO_RESPALDO, "alfa": ALFA_V3,
                   "calculado_4_2": "sin implementar en este paso (bitacora 48.4, duda 8)"},
        "nulas": "linea base y G3 siempre; extra (m del archivo de decision de M) entre las candidatas "
                 "alfabeticas de user/content antes del menor entre t_start y el primer token distinto, sin la "
                 "posicion 0, repartidas con floor((i + 0.5) n / m); cercana si cae en la mitad del tramo de "
                 "candidatas mas proxima a t_start, la linea base siempre cercana",
        "tipo_token": "palabra (alfabetico, incluye fragmentos), numero, signo u otro; otro cuenta como signo (3.1c)",
        "perfil": "del primer token distinto a G1 (fin de user/content), solo con --decision-m; A: control_positivo, "
                  "B: A mas --perfil-b, C: todos; particion D4 hasta N_max",
        "comparacion_activaciones": {
            "3.6": "nulas entre brazos por /extract (vector completo), igualdad exacta; si falla, PARADA del par "
                   "antes de /explain y la corrida sigue",
            "8.2_y_D4": "l2_norm y token_id de cada /explain entre todas las llamadas del brazo, igualdad exacta",
            "explain_frente_a_extract": "informativa"},
        "detectores": {"estricto": "principal", "amplio": "secundario, mismo procedimiento"},
        "claves_estrictas": list(CLAVES_ESTRICTAS), "claves_amplias": CLAVES_AMPLIAS,
    }


def textos_brazos(par):
    return {"cue": (par.ejemplo_uso, par.termino), "neutro": (par.ejemplo_neutro, par.equivalente_neutro)}


def preparar_par_v3(base_url, par):
    prep = {}
    for brazo, (texto, termino) in textos_brazos(par).items():
        tok, pos, enviar, tramo = preparar_brazo(base_url, texto, termino)
        prep[brazo] = {"tok": tok, "pos": pos, "enviar": enviar, "tramo": tramo}
    return prep


def registro_llamada(etiqueta, sse, posiciones):
    return {"etiqueta": etiqueta,
            "posiciones": {str(p): {"l2_norm": sse["resultados"][p]["l2_norm"],
                                    "token_id": sse["resultados"][p]["token_id"]} for p in posiciones}}


def invalidar_perfil(estado, par_id, brazo, comparacion):
    """D2 (48.4, ajuste 3): si la llamada extra de 9 no coincide con la primera llamada normal del
    brazo, el perfil ya recogido queda invalido y el resto de la corrida va sin perfil."""
    estado["perfil_activo"] = False
    estado["perfil_invalido"] = {
        "par": par_id, "brazo": brazo, "regla": "8.2",
        "motivo": "la llamada extra de 9 posiciones no dio l2_norm y token_id identicos a los de la primera "
                  "llamada normal del brazo",
        "posiciones_distintas": [d["posicion"] for d in comparacion["distintas"]],
        "max_diferencia_l2_norm": comparacion["max_diferencia_l2_norm"]}
    print(f"   PARADA 8.2 en {par_id} ({brazo}): perfil invalido; el resto de la corrida va sin perfil")


def correr_brazo_v3(base_url, par, brazo, texto, termino, k, prep_b, ext, plan, estado, progreso=SinProgreso(),
                    razon=None, extra_9=False):
    tok, pos, enviar, tramo = prep_b["tok"], prep_b["pos"], prep_b["enviar"], prep_b["tramo"]
    plan_b = plan["brazos"][brazo]
    by_tok = {t["position"]: t for t in tok["tokens"]}
    by_ext = {t["position"]: t for t in ext["tokens"]}
    vec, vec_rand, vec_g1, vec_g3 = vectores_brazo(by_ext, pos, par, brazo)
    nulas = [x["posicion"] for x in plan_b["nulas"]]
    medidas = sorted(int(p) for p in plan_b["posiciones"])
    entrada = entrada_brazo(texto, termino, tok, pos, enviar, by_tok, by_ext, medidas)
    emitir_brazo_inicio(progreso, par, brazo, texto, termino, tok, pos, enviar, tramo,
                        v3={c: plan_b[c] for c in ("nulas", "perfil", "particion", "posiciones")})
    llamadas = []   # l2_norm y token_id de cada /explain del brazo (8.2 y D4)
    extra = None
    if extra_9:
        # D2: antes de las K muestras, una descripcion por posicion de las 9 de siempre, fuera de s.
        t0 = time.perf_counter()
        sse = explain_stream(base_url, texto, enviar)
        extra = {"fuera_de_s": True, "posiciones_pedidas": list(enviar),
                 "duracion_s": round(time.perf_counter() - t0, 1), "sampling": (sse["meta"] or {}).get("sampling"),
                 "posiciones": {}, "comparacion": None}
        for p in enviar:
            reg = registro_posicion(base_url, sse, p, by_tok)
            extra["posiciones"][str(p)] = {**reg, "longitud": longitud_descripcion(reg["description"])}
        llamadas.append(registro_llamada("extra_8_2", sse, enviar))
        print(f"    [{brazo} extra 8.2] {extra['duracion_s']}s")

    for i in range(k):
        t0 = time.perf_counter()
        perfil = plan_b["perfil"] if estado["perfil_activo"] else []
        partes = particionar(plan_b["nueve"], nulas, perfil, plan["n_max"])
        muestra = {"duracion_s": None, "sampling": None, "layer_index": None, "llamadas": [], "posiciones": {}}
        sse_tw = None
        for j, parte in enumerate(partes):
            if j > 0 and not estado["perfil_activo"]:
                break   # las partes siguientes solo llevan perfil
            t1 = time.perf_counter()
            sse = explain_stream(
                base_url, texto, parte,
                al_parcial=lambda p, txt, i=i: progreso.emitir(
                    "parcial", par=par.id, brazo=brazo, muestra=i, posicion=p, texto=txt, definitivo=False))
            meta = sse["meta"] or {}
            muestra["llamadas"].append({"posiciones": parte, "duracion_s": round(time.perf_counter() - t1, 1),
                                        "sampling": meta.get("sampling"), "layer_index": meta.get("layer_index")})
            for p in parte:
                reg = registro_posicion(base_url, sse, p, by_tok)
                muestra["posiciones"][str(p)] = {**reg, "longitud": longitud_descripcion(reg["description"]),
                                                 "llamada": j}
            llamadas.append(registro_llamada(f"muestra{i}_parte{j}", sse, parte))
            if j == 0:
                sse_tw = sse
                if extra is not None and i == 0:
                    extra["comparacion"] = comparar_llamadas([llamadas[0], llamadas[-1]])
                    if not extra["comparacion"]["identicas"]:
                        invalidar_perfil(estado, par.id, brazo, extra["comparacion"])
        duracion_explain = round(time.perf_counter() - t0, 1)
        muestra["sampling"] = muestra["llamadas"][0]["sampling"]
        muestra["layer_index"] = muestra["llamadas"][0]["layer_index"]
        r_tw = sse_tw["resultados"][pos["tw"]]
        desc = r_tw["description"]
        muestra["tw"] = secundarias_tw(base_url, r_tw, vec, vec_rand, vec_g1, vec_g3, razon)
        muestra["duracion_s"] = round(time.perf_counter() - t0, 1)
        entrada["muestras"].append(muestra)
        progreso.emitir(
            "muestra", par=par.id, brazo=brazo, muestra=i, sampling=muestra["sampling"],
            duracion_explain_s=duracion_explain, duracion_muestra_s=muestra["duracion_s"],
            llamadas=len(muestra["llamadas"]),
            posiciones={p: {c: d[c] for c in CAMPOS_EVENTO_MUESTRA} for p, d in muestra["posiciones"].items()})
        print(f"    [{brazo} {i + 1}/{k}] {muestra['duracion_s']}s  llamadas={len(muestra['llamadas'])}  "
              f"tw: {desc[:90]!r}")

    entrada.update(metricas_brazo(entrada["muestras"], enviar, pos, entrada["tokens_enviados"]))
    entrada["v3"] = {"plan": plan_b, "cuentas": cuentas_brazo(entrada["muestras"]),
                     "llamadas_explain": len(llamadas),
                     "comparacion_llamadas": comparar_llamadas(llamadas),
                     "explain_frente_a_extract": explain_frente_a_extract(llamadas, by_ext),
                     "llamada_extra_8_2": extra}
    v3 = entrada["v3"]
    progreso.emitir("brazo_fin", par=par.id, brazo=brazo,
                    **{c: entrada[c] for c in ("s_estricto", "s_amplio", "delta_estricto", "delta_amplio")},
                    cuentas=v3["cuentas"], llamadas_explain=v3["llamadas_explain"],
                    comparacion_llamadas=v3["comparacion_llamadas"],
                    explain_frente_a_extract=v3["explain_frente_a_extract"],
                    llamada_extra_8_2=None if extra is None else {"comparacion": extra["comparacion"],
                                                                  "posiciones_pedidas": extra["posiciones_pedidas"]})
    return entrada


def correr_par_v3(base_url, par, k, prep, plan, estado, progreso=SinProgreso(), capa=CAPA,
                  tolerancia=TOLERANCIA_L2, razon=None, extra_9=False):
    c = RESPALDO_V3[k]["c"]
    res = {"id": par.id, "atributo": par.atributo, "es_control": par.es_control, "rol": par.rol,
           "prueba_instrumento_no_evidencia": True, "parada": None, "brazos": {}}
    textos = textos_brazos(par)
    ext = {b: extraer(base_url, textos[b][0], capa) for b in BRAZOS}
    comp = comparar_nulas_entre_brazos(plan["brazos"]["cue"]["nulas"], plan["brazos"]["neutro"]["nulas"],
                                       ext["cue"], ext["neutro"])
    res["v3"] = {"plan": {x: v for x, v in plan.items() if x != "brazos"}, "comprobacion_3_6": comp,
                 "llamada_extra_8_2_pedida": extra_9}
    if not comp["cumple"]:
        # 3.6 (48.4, duda 2): PARADA del par sin gastar /explain; la corrida sigue y queda registrado.
        res["parada"] = "3.6"
        for b in BRAZOS:
            pb = prep[b]
            by_tok = {t["position"]: t for t in pb["tok"]["tokens"]}
            by_ext = {t["position"]: t for t in ext[b]["tokens"]}
            medidas = sorted(int(p) for p in plan["brazos"][b]["posiciones"])
            res["brazos"][b] = {**entrada_brazo(textos[b][0], textos[b][1], pb["tok"], pb["pos"], pb["enviar"],
                                                by_tok, by_ext, medidas),
                                "v3": {"plan": plan["brazos"][b]}}
        cue, neu = res["brazos"]["cue"], res["brazos"]["neutro"]
        res["resumen"] = {"parada": "3.6",
                          "p2": {clave: evaluar_p2(cue, neu, clave, tolerancia) for clave in ("linea_base", "g3")}}
        progreso.emitir("par_fin", par=par.id, D_estricto=None, D_amplio=None, parada="3.6", comprobacion_3_6=comp)
        n = sum(not x["identica"] for x in comp["nulas"])
        print(f"   PARADA 3.6 en {par.id}: {n} de {comp['n_nulas']} nulas distintas entre brazos; "
              "sin /explain, la corrida sigue")
        return res
    for b in BRAZOS:
        texto, termino = textos[b]
        res["brazos"][b] = correr_brazo_v3(base_url, par, b, texto, termino, k, prep[b], ext[b], plan, estado,
                                           progreso, razon, extra_9)
    res["resumen"] = resumen_par_v2(res, tolerancia)
    res["resumen"]["v3"] = metricas_v3(res["brazos"]["cue"], res["brazos"]["neutro"], plan, k, c)
    m = res["resumen"]["v3"]
    progreso.emitir("par_fin", par=par.id, **{x: res["resumen"][x] for x in ("D_estricto", "D_amplio")},
                    parada=None, comprobacion_3_6={x: comp[x] for x in ("cumple", "n_nulas", "max_diferencia_activacion")},
                    v3={det: {"tw": m[det]["tw"], "D_ventana": m[det]["D_ventana"]} for det, _ in DETECTORES_V3},
                    advertencias=m["advertencias"])
    return res


def validez_v3(pares_res, estado, extra_9):
    """Resumen de las comprobaciones bloqueantes del criterio v3 (8.1, 8.2 y D4) de la corrida."""
    medidos = [p for p in pares_res if p.get("parada") is None]
    distintos = [{"par": p["id"], "brazo": b,
                  "posiciones": [d["posicion"] for d in p["brazos"][b]["v3"]["comparacion_llamadas"]["distintas"]]}
                 for p in medidos for b in BRAZOS if not p["brazos"][b]["v3"]["comparacion_llamadas"]["identicas"]]
    d2 = {"par": extra_9, "estado": "no_pedida", "brazos": {}}
    if extra_9 is not None:
        par = next((p for p in pares_res if p["id"] == extra_9), None)
        if par is None or par.get("parada") is not None:
            d2["estado"] = "no_realizada"
        else:
            d2["brazos"] = {b: par["brazos"][b]["v3"]["llamada_extra_8_2"]["comparacion"]["identicas"] for b in BRAZOS}
            d2["estado"] = "cumple" if all(d2["brazos"].values()) else "falla"
    return {"3_6_cumple": all(p.get("parada") != "3.6" for p in pares_res),
            "pares_parada_3_6": [p["id"] for p in pares_res if p.get("parada") == "3.6"],
            "llamadas_identicas": not distintos, "brazos_con_llamadas_distintas": distintos,
            "max_diferencia_l2_norm_entre_llamadas": max(
                [p["brazos"][b]["v3"]["comparacion_llamadas"]["max_diferencia_l2_norm"] for p in medidos for b in BRAZOS],
                default=None),
            "llamada_extra_8_2": d2, "perfil_invalido": estado["perfil_invalido"]}


def marcar_perfil(pares_res, estado):
    """Con el perfil invalidado por D2, todo perfil ya recogido queda marcado como invalido."""
    for p in pares_res:
        for det, _ in DETECTORES_V3:
            perfil = ((p.get("resumen") or {}).get("v3") or {}).get(det, {}).get("perfil")
            if perfil is not None:
                perfil["valido"] = estado["perfil_invalido"] is None


def comprobar_orden_v3(only, pares):
    """48.4 (ajuste 4): con v3, PARADA si el orden de ejecucion no es el de --only."""
    ejecutado = [p.id for p in pares]
    if only and ejecutado != list(only):
        sys.exit(f"PARADA: el orden de ejecucion ({' '.join(ejecutado)}) no es el de --only ({' '.join(only)}); "
                 "los pares siguen el orden de la fuente")


def correr_corrida_v3(base_url, args, r, corrida, pares, health, fuente, aceptacion, decision):
    k = args.k
    c = RESPALDO_V3[k]["c"]
    capa = MODELOS[args.modelo]["capa"]
    opcion = decision["opcion"] if decision else None
    n_max = decision["n_max"] if decision else None
    m = decision["m"] if decision else 0
    perfil_b = list(args.perfil_b or [])
    agrupar_por = list(args.agrupar_por or [])
    extra_9 = args.llamada_extra_9
    estado = {"perfil_activo": opcion not in (None, "sin_perfil"), "perfil_invalido": None}
    razon = ComprobacionRazonMse(args.modelo)
    progreso = Progreso(r["progreso"])
    try:
        inicio = time.time()
        prep, planes = {}, {}
        for par in pares:
            prep[par.id] = preparar_par_v3(base_url, par)
            planes[par.id] = plan_par(prep[par.id], m, estado["perfil_activo"] and perfil_aplica(par, opcion, perfil_b),
                                      n_max)
        esperadas = sum(k * len(planes[p.id]["brazos"][b]["particion"]) for p in pares for b in BRAZOS) + \
            (len(BRAZOS) if extra_9 is not None else 0)
        filtro = list(args.only) if args.only else None
        incluidos = [p.id for p in pares]
        configuracion = configuracion_registrada(health, args.modelo, args.dispositivo, args.tolerancia_prefijo,
                                                 aceptacion)
        crit = criterio_v3(capa, k)
        orden = {"orden": incluidos, "origen": "--only" if filtro else "fuente", "permutacion": PERMUTACION_V3,
                 "semilla_permutacion": None}
        opciones = {"K": k, "c": c, "llamada_extra_9": extra_9, "perfil_b": perfil_b, "agrupar_por": agrupar_por,
                    "decision_m": None if decision is None else
                    {x: decision[x] for x in ("ruta", "sha256", "opcion", "n_max", "m", "contenido")}}
        salida = {"criterio_version": CRITERIO_V3, "corrida": corrida, "criterio": crit, "semilla": SEMILLA_V3,
                  "K": k, "enmiendas": ENMIENDAS, "configuracion_servicio": configuracion,
                  "prueba_instrumento_no_evidencia": True, "health": health, "fuente": fuente,
                  "filtro_only": filtro, "pares_incluidos": incluidos, "orden_pares": orden, "opciones_v3": opciones,
                  "llamadas_explain_esperadas": esperadas,
                  "inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(inicio)),
                  "comprobacion_razon_mse": razon.registro(final=False), "pares": []}
        progreso.emitir("inicio", corrida=corrida, criterio_version=CRITERIO_V3, criterio=crit, semilla=SEMILLA_V3,
                        K=k, enmiendas=ENMIENDAS, configuracion_servicio=CONFIGURACION_SERVICIO, fuente=fuente,
                        filtro_only=filtro, pares_incluidos=incluidos, orden_pares=orden, opciones_v3=opciones,
                        llamadas_explain_esperadas=esperadas, llamadas_score_esperadas="variable",
                        llamadas_tokenize_esperadas="variable")
        print(f"Criterio {CRITERIO_V3}  capa={capa}  K={k}  c={c}  T={TEMPERATURA}  max_new_tokens={MAX_NEW_TOKENS}  "
              f"semilla={SEMILLA_V3}  perfil={opcion or 'apagado'}  llamadas_explain_esperadas={esperadas}  "
              f"corrida={corrida}\n")
        for par in pares:
            print(f"--- {par.id} ---")
            res = correr_par_v3(base_url, par, k, prep[par.id], planes[par.id], estado, progreso, capa,
                                args.tolerancia_prefijo, razon, extra_9 == par.id)
            salida["pares"].append(res)
            if res["parada"] is None:
                mv = res["resumen"]["v3"]
                for det, _ in DETECTORES_V3:
                    tw, dv = mv[det]["tw"], mv[det]["D_ventana"]
                    print(f"   {det}: tw c_cue={tw['c_cue']} c_neutro={tw['c_neutro']} D={tw['D']:+.3f} "
                          f"supera_c{c}={tw['supera_umbral']}  D_ventana={dv['D']:+.3f} (k={dv['k']})")
                print(f"   3.6 cumple; llamadas identicas: "
                      f"{all(res['brazos'][b]['v3']['comparacion_llamadas']['identicas'] for b in BRAZOS)}\n")
            salida["comprobacion_razon_mse"] = razon.registro(final=False)
            _guardar(r["resultados"], salida)
        fin = time.time()
        medidos = [p for p in salida["pares"] if p["parada"] is None]
        n_nulas = sum(p["resumen"]["v3"]["estricto"]["fondo"]["todas"]["n_descripciones"] for p in medidos)
        marcar_perfil(salida["pares"], estado)
        salida["comprobacion_razon_mse"] = razon.registro(final=True)
        salida["p2"] = resumen_p2(salida["pares"])
        salida["umbral"] = registro_umbral(k, n_nulas, len(medidos))
        salida["validez_v3"] = validez_v3(salida["pares"], estado, extra_9)
        salida["perfil"] = {"opcion": opcion, "n_max": n_max, "activo_al_final": estado["perfil_activo"],
                            "invalido": estado["perfil_invalido"]}
        salida["agrupado"] = agrupar_resumen(pares, salida["pares"], agrupar_por)
        salida["llamadas_explain_realizadas"] = sum(p["brazos"][b]["v3"]["llamadas_explain"]
                                                    for p in medidos for b in BRAZOS)
        salida.update({"fin": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(fin)),
                       "duracion_s": round(fin - inicio, 1)})
        extra_fin = {}
        if fuente["tipo"] == "db":
            final, cambiada = sha256_final(fuente["ruta"], fuente["sha256"])
            fuente["sha256_final"] = final
            salida["huella_cambiada"] = cambiada
            extra_fin["sha256_final"] = final
        _guardar(r["resultados"], salida)
        if salida.get("huella_cambiada"):
            raise HuellaCambiada(fuente["ruta"], fuente["sha256"], fuente["sha256_final"])
        progreso.emitir("fin", duracion_s=salida["duracion_s"], resultados=r["resultados"], **extra_fin,
                        umbral=salida["umbral"], validez_v3=salida["validez_v3"], perfil=salida["perfil"],
                        agrupado=salida["agrupado"], llamadas_explain_realizadas=salida["llamadas_explain_realizadas"])
        val = salida["validez_v3"]
        print(f"Duracion {salida['duracion_s']}s; guardado en {r['resultados']}")
        print(f"umbral {salida['umbral']['tipo']} c={salida['umbral']['c']} ({salida['umbral']['motivo']})")
        print(f"validez v3: 3.6={val['3_6_cumple']} paradas={val['pares_parada_3_6']} "
              f"llamadas_identicas={val['llamadas_identicas']} extra_8_2={val['llamada_extra_8_2']['estado']} "
              f"llamadas_explain={salida['llamadas_explain_realizadas']}/{esperadas}")
        if salida["comprobacion_razon_mse"]["estado"] == "no_comprobada":
            print(f"AVISO: razon mse no comprobada: ninguna respuesta de /score tuvo 1 - cos >= "
                  f"{UNO_MENOS_COS_MINIMO:g} (comprobacion_razon_mse en resultados.json)")
    except BaseException as e:
        try:
            progreso.emitir("error", tipo=type(e).__name__, mensaje=str(e))
        except Exception as e_escritura:
            print(f"No se pudo escribir el evento error: {e_escritura!r}", file=sys.stderr)
        if isinstance(e, HuellaCambiada):
            sys.exit(f"Abortado: la huella de la DB cambio durante la corrida: {e}")
        raise


def humo(base_url, humo_file):
    """Una llamada a /explain en stream: ctrl-0001, brazo cue, todas sus posiciones."""
    par = next(p for p in PARES if p.id == "ctrl-0001")
    tok, pos, enviar, _ = preparar_brazo(base_url, par.ejemplo_uso, par.termino)
    by_tok = {t["position"]: t for t in tok["tokens"]}
    t0 = time.perf_counter()
    sse = explain_stream(base_url, par.ejemplo_uso, enviar)
    dur = round(time.perf_counter() - t0, 1)
    print(f"posiciones={pos}\nenviadas={enviar}\nmeta={sse['meta']}\nduracion={dur}s\n")
    ok = sse["meta"] is not None and (sse["meta"].get("sampling") or {}).get("temperature") == TEMPERATURA
    campos = ("token_id", "l2_norm", "cosine_similarity", "description")
    for p in enviar:
        r = sse["resultados"][p]
        faltan = [c for c in campos if r.get(c) is None]
        coincide = r["position"] == p and r["token_id"] == by_tok[p]["token_id"]
        ok = ok and not faltan and coincide and sse["acumulado_consistente"][p]
        print(f"[{p}] token={by_tok[p]['token']!r} token_id={r.get('token_id')} coincide={coincide} "
              f"l2_norm={r.get('l2_norm')} cos={r.get('cosine_similarity')} frames={sse['frames'][p]} "
              f"acumulado_consistente={sse['acumulado_consistente'][p]} faltan={faltan} "
              f"rama={rama_extraccion(sse['crudos'][p])} termina_en_fin={termina_en_fin(sse['crudos'][p])}")
        print(f"     description={r.get('description')!r}")
        print(f"     crudo[-120:]={sse['crudos'][p][-120:]!r}")
    _guardar(humo_file, {"criterio_version": CRITERIO_VERSION, "par": par.id, "brazo": "cue",
                         "posiciones": pos, "enviadas": enviar, "duracion_s": dur, "ok": ok,
                         "payload": payload_explain(par.ejemplo_uso, enviar), **{
                             k: sse[k] for k in ("meta", "crudos", "frames", "acumulado_consistente")},
                         "resultados": {str(p): r for p, r in sse["resultados"].items()}})
    print(f"\nhumo {'OK' if ok else 'CON FALLAS'}; guardado en {humo_file}")
    return ok


# ---------------------------------------------------------------------------
# CRITERIO v3-2026-10-30 (docs/preregistro/criterio-lectura-v3.md; decisiones de la bitacora 48.4).
# Solo con --criterio v3-2026-10-30: sin esa opcion, nada de esta seccion se usa.
# ---------------------------------------------------------------------------
CRITERIO_V3 = "v3-2026-10-30"
CRITERIO_V3_SHA256 = "ea0395ced770d6a28b0ce0af734c1b93fc8ef90427d67968c7fe92bdfeeb9bff"
CRITERIOS = (CRITERIO_V3,)
K_V3 = (5, 8)
# Tabla 4.4 (respaldo: tasa de fondo pesimista de 10 %, alfa 5 %, una cola). c es fijo; las
# pruebas lo recalculan solo como verificacion.
RESPALDO_V3 = {5: {"c": 3, "riesgo": 0.0052}, 8: {"c": 3, "riesgo": 0.018}}
TASA_FONDO_RESPALDO = 0.10
ALFA_V3 = 0.05
MINIMO_DESCRIPCIONES_NULAS = 400    # 4.3
MINIMO_PARES_UMBRAL = 10            # 4.3
SEMILLA_V3 = "ninguna"              # hasta P15 (criterio 10.2)
PERMUTACION_V3 = "sin_permutacion"  # controles: orden de D1 por --only (plan 0.0.17)
BRAZOS = ("cue", "neutro")
TIPOS_TOKEN = ("palabra", "numero", "signo", "otro")
OPCIONES_PERFIL = ("A", "B", "C", "sin_perfil")
N_MAX_PERMITIDOS = (9, 18, 27, 36)  # tamanos de la medicion M (6.5)
ROL_POSITIVO = "control_positivo"
SIN_CAMPO = "sin_campo"
PATRON_SHA256 = re.compile(r"^[0-9a-f]{64}$")
PATRON_CAMPO = re.compile(r"^[a-z_][a-z0-9_]{0,63}$")


def tipo_token(token):
    """3.1a y 48.4 (duda 6): palabra (alfabetico, incluye fragmentos), numero, signo u otro."""
    s = (token or "").strip()
    if not s:
        return "otro"
    if s.isalpha():
        return "palabra"
    if s.isdigit():
        return "numero"
    if all(unicodedata.category(ch)[0] in "PS" for ch in s):
        return "signo"
    return "otro"


def interpretable_contra_nulo(tipo):
    """3.1c: solo las palabras se leen contra el nulo de palabras; 'otro' cuenta como signo."""
    return tipo == "palabra"


def primer_token_distinto(ids_a, ids_b):
    """Primera posicion con token_id distinto entre brazos; None si las secuencias son iguales."""
    for i, (a, b) in enumerate(zip(ids_a, ids_b)):
        if a != b:
            return i
    return None if len(ids_a) == len(ids_b) else min(len(ids_a), len(ids_b))


def limite_candidatas(t_start_cue, t_start_neutro, primer_distinto):
    """48.4 (ajuste 1): las candidatas van antes del menor entre t_start (de los dos brazos) y el
    primer token distinto; si t_start y el primer token distinto difieren, queda registrado."""
    t_start = min(t_start_cue, t_start_neutro)
    limite = t_start if primer_distinto is None else min(t_start, primer_distinto)
    return {"limite": limite, "t_start": {"cue": t_start_cue, "neutro": t_start_neutro},
            "primer_token_distinto": primer_distinto,
            "t_start_y_primer_distinto_difieren": primer_distinto != t_start,
            "motivo": "t_start" if limite == t_start else "primer_token_distinto"}


def candidatas_nulas(tokens, tramo, limite, excluidas):
    """3.1: tokens alfabeticos de user/content antes de limite, sin la posicion 0 y sin las de
    excluidas (linea base y G3). Mismo test alfabetico que G3."""
    return [t["position"] for t in sorted(tokens, key=lambda t: t["position"])
            if t["position"] in tramo and t["position"] != 0 and t["position"] < limite
            and t["position"] not in excluidas and t["token"].strip().isalpha()]


def elegir_nulas(candidatas, m):
    """3.3 y D3: m posiciones repartidas de forma pareja, indices floor((i + 0.5) n / m). Con
    menos candidatas que m, todas. Devuelve (elegidas, m_efectivo)."""
    n = len(candidatas)
    if m <= 0:
        return [], 0
    if n <= m:
        return list(candidatas), n
    return [candidatas[(2 * i + 1) * n // (2 * m)] for i in range(m)], m


def distancia_nula(posicion, candidatas, es_linea_base):
    """3.7 (48.4, duda 4): 'cercana' si cae en la mitad del tramo de candidatas mas proxima a
    t_start, por posicion (el punto medio cuenta como cercana); la linea base siempre cercana. Sin
    candidatas, las demas quedan 'sin_tramo'."""
    if es_linea_base:
        return "cercana"
    if not candidatas:
        return "sin_tramo"
    return "cercana" if 2 * posicion >= min(candidatas) + max(candidatas) else "lejana"


def alinear_perfil(pos_cue, pos_neutro, inicio, fin_cue, fin_neutro):
    """3.8: antes del keyword, misma posicion en los dos brazos; los tokens internos del keyword
    (t_start..tw-1) se describen sin comparar; desde tw, se alinea tw+k. Devuelve las
    comparaciones y, por brazo, las posiciones sin pareja."""
    comparadas, sin_comparar = [], {"cue": [], "neutro": []}
    ts_c, ts_n = pos_cue["t_start"], pos_neutro["t_start"]
    for brazo, ts, tw in (("cue", ts_c, pos_cue["tw"]), ("neutro", ts_n, pos_neutro["tw"])):
        otro_ts = ts_n if brazo == "cue" else ts_c
        sin_comparar[brazo] += [{"posicion": p, "motivo": "antes_del_keyword_sin_pareja"}
                                for p in range(max(inicio, otro_ts), ts)]
        sin_comparar[brazo] += [{"posicion": p, "motivo": "interno_del_keyword"}
                                for p in range(max(inicio, ts), tw)]
    for p in range(inicio, min(ts_c, ts_n)):
        comparadas.append({"tramo": "antes_del_keyword", "k": None, "posicion_cue": p, "posicion_neutro": p})
    k = 0
    while pos_cue["tw"] + k <= fin_cue and pos_neutro["tw"] + k <= fin_neutro:
        comparadas.append({"tramo": "desde_tw", "k": k, "posicion_cue": pos_cue["tw"] + k,
                           "posicion_neutro": pos_neutro["tw"] + k})
        k += 1
    for brazo, tw, fin in (("cue", pos_cue["tw"], fin_cue), ("neutro", pos_neutro["tw"], fin_neutro)):
        sin_comparar[brazo] += [{"posicion": p, "motivo": "despues_sin_pareja"}
                                for p in range(tw + k, fin + 1)]
    return {"comparadas": comparadas, "sin_comparar": sin_comparar}


def particionar(nueve, nulas, perfil, n_max):
    """D4: la primera llamada lleva las 9 de siempre y las nulas, y se completa con el perfil en
    orden hasta n_max; el resto del perfil va en llamadas de hasta n_max. Sin duplicados. Sin
    n_max (sin archivo de decision), una sola llamada y sin perfil."""
    base = list(dict.fromkeys([*sorted(nueve), *nulas]))
    if n_max is None:
        if perfil:
            raise ValueError("perfil sin N_max")
        return [sorted(base)]
    if len(base) > n_max:
        raise ValueError(f"9 de siempre + nulas = {len(base)} > N_max = {n_max}")
    vistos = set(base)
    resto = [p for p in dict.fromkeys(perfil) if p not in vistos]
    libres = n_max - len(base)
    llamadas = [sorted(base + resto[:libres])]
    resto = resto[libres:]
    llamadas += [sorted(resto[i:i + n_max]) for i in range(0, len(resto), n_max)]
    return llamadas


def clases_posiciones(pos, nulas, perfil):
    """Clase de cada posicion medida (criterio 11): tw, ventana, nula_lb, nula_g3, nula_extra,
    g1 y perfil; una posicion puede tener varias."""
    clases = collections.defaultdict(list)
    clases[pos["tw"]].append("tw")
    for p in pos["ventana"]:
        clases[p].append("ventana")
    if pos["g1"] is not None:
        clases[pos["g1"]].append("g1")
    for n in nulas:
        clases[n["posicion"]].append(n["clase"])
    for p in perfil:
        clases[p].append("perfil")
    return {p: clases[p] for p in sorted(clases)}


def plan_par(prep, m, con_perfil, n_max):
    """Posiciones de un par con el criterio v3, sin llamadas: nulas (3.1 a 3.7), perfil (3.8) y
    particion (D4). prep[brazo] = {'tok', 'pos', 'enviar', 'tramo'} de preparar_brazo."""
    c, n = prep["cue"], prep["neutro"]
    ids = {b: [t["token_id"] for t in sorted(prep[b]["tok"]["tokens"], key=lambda t: t["position"])]
           for b in BRAZOS}
    primer = primer_token_distinto(ids["cue"], ids["neutro"])
    limite = limite_candidatas(c["pos"]["t_start"], n["pos"]["t_start"], primer)
    excluidas = {p for b in BRAZOS for p in (prep[b]["pos"]["linea_base"], prep[b]["pos"]["g3"])
                 if p is not None}
    candidatas = candidatas_nulas(c["tok"]["tokens"], c["tramo"] & n["tramo"], limite["limite"], excluidas)
    extra, m_efectivo = elegir_nulas(candidatas, m)
    plan = {"primer_token_distinto": primer, "limite_candidatas": limite, "candidatas": candidatas,
            "n_candidatas": len(candidatas), "m_pedido": m, "m_efectivo": m_efectivo,
            "m_declarado_menor": m_efectivo < m, "nulas_extra": extra, "perfil_aplica": con_perfil,
            "n_max": n_max, "brazos": {}}
    fines = {b: max(prep[b]["tramo"]) for b in BRAZOS}
    if con_perfil and primer is not None:
        plan["perfil_alineado"] = alinear_perfil(c["pos"], n["pos"], primer, fines["cue"], fines["neutro"])
    for b in BRAZOS:
        pos, tok = prep[b]["pos"], prep[b]["tok"]
        by_tok = {t["position"]: t for t in tok["tokens"]}
        nulas = []
        for clase, p in (("nula_lb", pos["linea_base"]), ("nula_g3", pos["g3"])):
            if p is not None:
                nulas.append({"clase": clase, "posicion": p})
        nulas += [{"clase": "nula_extra", "posicion": p} for p in extra]
        for x in nulas:
            x["distancia"] = distancia_nula(x["posicion"], candidatas, x["clase"] == "nula_lb")
            x["tokens_hasta_t_start"] = pos["t_start"] - x["posicion"]
            x["tipo_token"] = tipo_token(by_tok[x["posicion"]]["token"])
        perfil = ([p for p in range(primer, fines[b] + 1) if p in prep[b]["tramo"]]
                  if con_perfil and primer is not None else [])
        clases = clases_posiciones(pos, nulas, perfil)
        plan["brazos"][b] = {
            "nueve": list(prep[b]["enviar"]), "nulas": nulas, "perfil": perfil,
            "particion": particionar(prep[b]["enviar"], [x["posicion"] for x in nulas], perfil, n_max),
            "posiciones": {str(p): {"clases": cl, "tipo_token": tipo_token(by_tok[p]["token"])}
                           for p, cl in clases.items()},
            "tipo_token_tw": tipo_token(by_tok[pos["tw"]]["token"]),
        }
    plan["advertencias"] = [
        f"3.1b: tw no alfabetico en el brazo {b} (tipo {plan['brazos'][b]['tipo_token_tw']}): "
        "supuesto no verificado para tw no alfabetico; se reporta aparte"
        for b in BRAZOS if plan["brazos"][b]["tipo_token_tw"] != "palabra"]
    return plan


# Comparacion de activaciones (48.4): 3.6 por /extract; 8.2 y D4 por /explain; /explain frente a
# /extract solo informativa. Siempre igualdad exacta, con la diferencia maxima registrada.
def _clave_nula(x):
    return (x["clase"], x["posicion"] if x["clase"] == "nula_extra" else None)


def emparejar_nulas(nulas_cue, nulas_neutro):
    """[(nula del cue o None, nula del neutro o None)]: linea base con linea base, G3 con G3 y las
    extra por posicion."""
    por_n = {_clave_nula(x): x for x in nulas_neutro}
    claves_c = [_clave_nula(x) for x in nulas_cue]
    pares = [(x, por_n.get(_clave_nula(x))) for x in nulas_cue]
    return pares + [(None, x) for x in nulas_neutro if _clave_nula(x) not in claves_c]


def comparar_nulas_entre_brazos(nulas_cue, nulas_neutro, ext_cue, ext_neutro):
    """3.6: toda nula da activacion identica entre brazos en /extract (vector completo, l2_norm y
    token_id, misma posicion). Si una falla, el par se detiene antes de /explain."""
    by_c = {t["position"]: t for t in ext_cue["tokens"]}
    by_n = {t["position"]: t for t in ext_neutro["tokens"]}
    detalle = []
    for xc, xn in emparejar_nulas(nulas_cue, nulas_neutro):
        fila = {"clase": (xc or xn)["clase"], "posicion_cue": xc and xc["posicion"],
                "posicion_neutro": xn and xn["posicion"]}
        if xc is None or xn is None:
            detalle.append({**fila, "identica": False, "motivo": "solo_en_un_brazo",
                            "max_diferencia_activacion": None, "diferencia_l2_norm": None})
            continue
        tc, tn = by_c[xc["posicion"]], by_n[xn["posicion"]]
        va, vb = tc["activation"], tn["activation"]
        difs = [abs(a - b) for a, b in zip(va, vb)] if len(va) == len(vb) else None
        motivos = [m for m, falla in (("posicion_distinta", xc["posicion"] != xn["posicion"]),
                                      ("token_id_distinto", tc["token_id"] != tn["token_id"]),
                                      ("largo_distinto", difs is None),
                                      ("activacion_distinta", difs is not None and va != vb),
                                      ("l2_norm_distinta", tc["l2_norm"] != tn["l2_norm"])) if falla]
        detalle.append({**fila, "identica": not motivos, "motivo": motivos[0] if motivos else None,
                        "max_diferencia_activacion": max(difs) if difs else (0.0 if difs == [] else None),
                        "diferencia_l2_norm": abs(tc["l2_norm"] - tn["l2_norm"])})
    difs = [d["max_diferencia_activacion"] for d in detalle if d["max_diferencia_activacion"] is not None]
    return {"regla": "3.6", "via": "/extract, igualdad exacta", "cumple": all(d["identica"] for d in detalle),
            "n_nulas": len(detalle), "max_diferencia_activacion": max(difs) if difs else None, "nulas": detalle}


def comparar_llamadas(llamadas):
    """8.2 y D4: l2_norm y token_id de /explain en cada posicion repetida entre llamadas del brazo
    (K muestras, partes de D4 y llamada extra de D2), igualdad exacta. llamadas: [{'etiqueta',
    'posiciones': {p: {'l2_norm', 'token_id'}}}]."""
    obs = collections.defaultdict(list)
    for ll in llamadas:
        for p, v in ll["posiciones"].items():
            obs[int(p)].append((ll["etiqueta"], v["l2_norm"], v["token_id"]))
    distintas, max_abs, max_rel, comparadas = [], 0.0, 0.0, 0
    for p in sorted(obs):
        o = obs[p]
        if len(o) < 2:
            continue
        comparadas += 1
        normas, ids = [x[1] for x in o], [x[2] for x in o]
        validas = all(_numero(x) for x in normas)
        dif = None
        if validas:
            dif = max(normas) - min(normas)
            max_abs = max(max_abs, dif)
            max_rel = max(max_rel, dif / max(max(abs(x) for x in normas), 1e-12))
        if not (validas and len(set(normas)) == 1 and len(set(ids)) == 1):
            distintas.append({"posicion": p, "llamadas": [x[0] for x in o], "diferencia_l2_norm": dif,
                              "token_id_distintos": len(set(ids)) > 1})
    return {"via": "/explain l2_norm y token_id, igualdad exacta", "identicas": not distintas,
            "n_llamadas": len(llamadas), "posiciones_comparadas": comparadas,
            "max_diferencia_l2_norm": max_abs, "max_diferencia_relativa_l2_norm": max_rel,
            "distintas": distintas}


def explain_frente_a_extract(llamadas, by_ext):
    """Informativa (48.4): l2_norm y token_id de cada /explain frente a /extract."""
    max_abs, max_rel, ids_distintos = 0.0, 0.0, set()
    for ll in llamadas:
        for p, v in ll["posiciones"].items():
            e = by_ext[int(p)]
            if _numero(v["l2_norm"]) and _numero(e["l2_norm"]):
                dif = abs(v["l2_norm"] - e["l2_norm"])
                max_abs = max(max_abs, dif)
                max_rel = max(max_rel, dif / max(abs(v["l2_norm"]), abs(e["l2_norm"]), 1e-12))
            if v["token_id"] != e["token_id"]:
                ids_distintos.add(int(p))
    return {"tipo": "informativa", "max_diferencia_l2_norm": max_abs,
            "max_diferencia_relativa_l2_norm": max_rel, "token_id_distintos": sorted(ids_distintos)}


# Seccion 4: cuentas enteras, D en tw (principal), ventana (referencia), nulas y fondo (3.7).
DETECTORES_V3 = (("estricto", "keywords_estrictas"), ("amplio", "keywords_amplias"))


def longitud_descripcion(descripcion):
    """Informativa (8.12): caracteres y palabras."""
    return {"caracteres": len(descripcion), "palabras": len(descripcion.split())}


def cuentas_brazo(muestras):
    """Por posicion: n (muestras que la midieron) y c (descripciones con al menos una deteccion),
    por detector. Las descripciones de la llamada extra de D2 no estan en muestras (fuera de s)."""
    out = {}
    for m in muestras:
        for p, d in m["posiciones"].items():
            c = out.setdefault(p, {"n": 0, "c_estricto": 0, "c_amplio": 0})
            c["n"] += 1
            for nombre, campo in DETECTORES_V3:
                c[f"c_{nombre}"] += bool(d[campo])
    return {p: out[p] for p in sorted(out, key=int)}


def diferencia_cuentas(cc, cn, detector, k, c):
    """c_cue - c_neutro en cuentas enteras; supera el umbral si es >= c (4.5: una cola). D es la
    fraccion que se reporta. Sin las K muestras en los dos brazos, no se compara con c."""
    campo = f"c_{detector}"
    dif = cc[campo] - cn[campo]
    completa = cc["n"] == k and cn["n"] == k
    return {"c_cue": cc[campo], "c_neutro": cn[campo], "n_cue": cc["n"], "n_neutro": cn["n"],
            "diferencia": dif, "D": dif / k, "D_negativo": dif < 0,
            "supera_umbral": (dif >= c) if completa else None}


def metricas_v3(cue, neutro, plan, k, c):
    """Seccion 4 del criterio con las cuentas de cada brazo (cue['v3']['cuentas'])."""
    cc, cn = cue["v3"]["cuentas"], neutro["v3"]["cuentas"]
    pc, pn = cue["posiciones"], neutro["posiciones"]
    tipos = {b: plan["brazos"][b]["posiciones"] for b in BRAZOS}
    out = {"K": k, "c": c, "advertencias": plan["advertencias"]}
    for detector, _ in DETECTORES_V3:
        ventana = []
        for kk in range(VENTANA_POST + 1):
            a, b = pc["tw"] + kk, pn["tw"] + kk
            if a in pc["ventana"] and b in pn["ventana"]:
                ta, tb = tipos["cue"][str(a)]["tipo_token"], tipos["neutro"][str(b)]["tipo_token"]
                ventana.append({"k": kk, "posicion_cue": a, "posicion_neutro": b,
                                **diferencia_cuentas(cc[str(a)], cn[str(b)], detector, k, c),
                                "tipo_token": {"cue": ta, "neutro": tb},
                                "interpretable_contra_nulo": interpretable_contra_nulo(ta) and
                                interpretable_contra_nulo(tb)})
        mejor = max(ventana, key=lambda x: x["diferencia"])   # el primero con el maximo
        nulas = []
        for xc, xn in emparejar_nulas(plan["brazos"]["cue"]["nulas"], plan["brazos"]["neutro"]["nulas"]):
            nulas.append({"clase": xc["clase"], "posicion": xc["posicion"], "distancia": xc["distancia"],
                          "tipo_token": xc["tipo_token"],
                          **diferencia_cuentas(cc[str(xc["posicion"])], cn[str(xn["posicion"])], detector, k, c)})
        fondo = {}
        for grupo in ("cercana", "lejana", "sin_tramo", "todas"):
            sel = [x for x in nulas if grupo == "todas" or x["distancia"] == grupo]
            n_desc = sum(x["n_cue"] + x["n_neutro"] for x in sel)
            n_det = sum(x["c_cue"] + x["c_neutro"] for x in sel)
            fondo[grupo] = {"n_nulas": len(sel), "n_descripciones": n_desc, "n_con_deteccion": n_det,
                            "tasa": n_det / n_desc if n_desc else None}
        bloque = {"tw": diferencia_cuentas(cc[str(pc["tw"])], cn[str(pn["tw"])], detector, k, c),
                  "ventana": ventana,
                  "D_ventana": {"D": mejor["diferencia"] / k, "diferencia": mejor["diferencia"], "k": mejor["k"],
                                "interpretable_contra_nulo": mejor["interpretable_contra_nulo"],
                                "uso": "referencia (8.9): maximo alineado de d_k"},
                  "nulas": nulas, "fondo": fondo, "perfil": None}
        alineado = plan.get("perfil_alineado")
        if alineado and plan["brazos"]["cue"]["perfil"]:
            comparadas = []
            for x in alineado["comparadas"]:
                a, b = str(x["posicion_cue"]), str(x["posicion_neutro"])
                if a in cc and b in cn:
                    ta, tb = tipos["cue"][a]["tipo_token"], tipos["neutro"][b]["tipo_token"]
                    comparadas.append({**x, **diferencia_cuentas(cc[a], cn[b], detector, k, c),
                                       "tipo_token": {"cue": ta, "neutro": tb},
                                       "interpretable_contra_nulo": interpretable_contra_nulo(ta) and
                                       interpretable_contra_nulo(tb)})
            sin_comparar = {br: [{**x, "n": cuentas[str(x["posicion"])]["n"],
                                  "c": cuentas[str(x["posicion"])][f"c_{detector}"],
                                  "tipo_token": tipos[br][str(x["posicion"])]["tipo_token"]}
                                 for x in alineado["sin_comparar"][br] if str(x["posicion"]) in cuentas]
                            for br, cuentas in (("cue", cc), ("neutro", cn))}
            bloque["perfil"] = {"comparadas": comparadas, "sin_comparar": sin_comparar}
        out[detector] = bloque
    return out


def registro_umbral(k, n_descripciones_nulas, n_pares):
    """4.3 y 4.4: el umbral calculado (4.2) no se implementa en este paso (bitacora 48.4, duda 8);
    se usa siempre el respaldo, con el motivo y sus insumos."""
    respaldo = RESPALDO_V3[k]
    faltan = []
    if n_descripciones_nulas < MINIMO_DESCRIPCIONES_NULAS:
        faltan.append(f"{n_descripciones_nulas} descripciones nulas < {MINIMO_DESCRIPCIONES_NULAS}")
    if n_pares < MINIMO_PARES_UMBRAL:
        faltan.append(f"{n_pares} pares < {MINIMO_PARES_UMBRAL}")
    motivo = ("4.3: " + "; ".join(faltan)) if faltan else \
        "4.2 sin implementar en este paso (bitacora 48.4, duda 8): se usa el respaldo"
    return {"tipo": "respaldo", "regla": "4.4", "K": k, "c": respaldo["c"], "D_minimo": respaldo["c"] / k,
            "riesgo": respaldo["riesgo"], "tasa_fondo_supuesta": TASA_FONDO_RESPALDO, "alfa": ALFA_V3,
            "motivo": motivo,
            "insumos": {"descripciones_nulas": n_descripciones_nulas, "pares": n_pares,
                        "minimo_descripciones_nulas": MINIMO_DESCRIPCIONES_NULAS,
                        "minimo_pares": MINIMO_PARES_UMBRAL}}


# Archivo de decision de M (plan 5.7) y perfil (3.8, opciones A, B y C).
def _entero(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def leer_decision_m(ruta, sha256_esperada):
    """JSON con opcion (A, B, C o sin_perfil), n_max (9, 18, 27 o 36) y m, mas lo que agregue M
    (se registra tal cual). Se lee una vez en binario y se comprueba la huella antes de
    interpretarlo. Lanza ValueError si algo no cuadra."""
    esperada = (sha256_esperada or "").strip().lower()
    if not PATRON_SHA256.match(esperada):
        raise ValueError("--decision-m-sha256 debe ser un sha256 de 64 caracteres hexadecimales")
    with open(ruta, "rb") as f:
        datos = f.read()
    real = hashlib.sha256(datos).hexdigest()
    if real != esperada:
        raise ValueError(f"huella de {ruta} = {real}; se esperaba {esperada}")
    try:
        contenido = json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"{ruta} no es JSON valido: {type(e).__name__}") from None
    if not isinstance(contenido, dict):
        raise ValueError(f"{ruta} debe ser un objeto JSON")
    faltan = [c for c in ("opcion", "n_max", "m") if c not in contenido]
    if faltan:
        raise ValueError(f"faltan campos en {ruta}: {faltan}")
    opcion, n_max, m = contenido["opcion"], contenido["n_max"], contenido["m"]
    if opcion not in OPCIONES_PERFIL:
        raise ValueError(f"opcion={opcion!r}; valores: {', '.join(OPCIONES_PERFIL)}")
    if not _entero(n_max) or n_max not in N_MAX_PERMITIDOS:
        raise ValueError(f"n_max={n_max!r}; valores: {', '.join(map(str, N_MAX_PERMITIDOS))}")
    if not _entero(m) or m < 0:
        raise ValueError(f"m={m!r}; se requiere un entero >= 0")
    if 9 + m > n_max:
        raise ValueError(f"9 + m = {9 + m} > n_max = {n_max} (D4 y plan 5.5)")
    if n_max == 9 and opcion != "sin_perfil":
        raise ValueError("n_max = 9 exige opcion sin_perfil (criterio 6.6, bitacora 48.5)")
    return {"ruta": ruta, "sha256": real, "opcion": opcion, "n_max": n_max, "m": m, "contenido": contenido}


def perfil_aplica(par, opcion, perfil_b=()):
    """A: pares con rol control_positivo. B: A mas los ids de --perfil-b. C: todos."""
    if opcion == "C":
        return True
    if opcion in ("A", "B") and par.rol == ROL_POSITIVO:
        return True
    return opcion == "B" and par.id in perfil_b


# P34 (criterio 10.3): resumen agrupado por una lista de campos del par.
_AUSENTE = object()


def valores_campo(par, campo):
    """Valores del par en el campo, como texto. Ausente o None: 'sin_campo'. Una lista da un
    grupo por valor."""
    valor = getattr(par, campo, _AUSENTE)
    if valor is _AUSENTE or valor is None:
        return [SIN_CAMPO]
    if isinstance(valor, (list, tuple, set, frozenset)):
        return sorted({str(v) for v in valor if v is not None}) or [SIN_CAMPO]
    return [str(valor)]


def _supera_tw(res, detector):
    v3 = (res.get("resumen") or {}).get("v3") or {}
    return bool(v3.get(detector, {}).get("tw", {}).get("supera_umbral"))


def resumen_grupo(ids, por_id):
    ids = list(dict.fromkeys(ids))
    return {"ids": ids, "n_pares": len(ids),
            "parada_3_6": [i for i in ids if por_id[i].get("parada") == "3.6"],
            "supera_umbral_tw_estricto": [i for i in ids if _supera_tw(por_id[i], "estricto")],
            "supera_umbral_tw_amplio": [i for i in ids if _supera_tw(por_id[i], "amplio")]}


def agrupar_resumen(pares, resultados, campos):
    """Por campo: un grupo por valor; un par con varios valores aparece en cada grupo y el total
    cuenta ids distintos. pares: los Par de la corrida; resultados: sus resultados (por id)."""
    por_id = {r["id"]: r for r in resultados}
    medidos = [p for p in pares if p.id in por_id]
    out = {}
    for campo in campos:
        grupos = {}
        for par in medidos:
            for valor in valores_campo(par, campo):
                grupos.setdefault(valor, []).append(par.id)
        out[campo] = {"grupos": {v: resumen_grupo(ids, por_id) for v, ids in sorted(grupos.items())},
                      "total": resumen_grupo([p.id for p in medidos], por_id)}
    return out


def _tipo_corrida(valor):
    try:
        return validar_corrida(valor)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def _tipo_tolerancia(valor):
    try:
        tolerancia = float(valor)
    except ValueError:
        raise argparse.ArgumentTypeError(f"tolerancia no numerica: {valor!r}") from None
    if tolerancia not in TOLERANCIAS_PREFIJO:
        raise argparse.ArgumentTypeError(
            f"tolerancia {valor!r} no permitida; valores: {', '.join(f'{t:g}' for t in TOLERANCIAS_PREFIJO)}")
    return tolerancia


def _tipo_k(valor):
    if valor not in tuple(str(k) for k in K_V3):
        raise argparse.ArgumentTypeError(f"--k {valor!r} no permitido; valores: 5 u 8 (criterio 6.1 y 6.2)")
    return int(valor)


def _tipo_campo(valor):
    if not PATRON_CAMPO.match(valor):
        raise argparse.ArgumentTypeError(f"campo invalido: {valor!r} (se requiere ^[a-z_][a-z0-9_]{{0,63}}$)")
    return valor


def validar_args_v3(ap, args):
    """Opciones del criterio v3: sin --criterio, ninguna se admite (el piloto hace lo de hoy). Con
    --decision-m, lee el archivo y comprueba su huella antes de cargar la DB o llamar al servicio.
    Devuelve la decision leida o None; cualquier error sale con 2."""
    solo_v3 = {"--k": args.k, "--decision-m": args.decision_m, "--decision-m-sha256": args.decision_m_sha256,
               "--llamada-extra-9": args.llamada_extra_9, "--perfil-b": args.perfil_b,
               "--agrupar-por": args.agrupar_por}
    if args.criterio is None:
        usadas = [n for n, v in solo_v3.items() if v is not None]
        if usadas:
            ap.error(f"{', '.join(usadas)} solo con --criterio {CRITERIO_V3}")
        return None
    if args.k is None:
        ap.error(f"--k (5 u 8) es obligatoria con --criterio {CRITERIO_V3}")
    if args.humo:
        ap.error(f"--humo no admite --criterio {CRITERIO_V3}")
    if (args.decision_m is None) != (args.decision_m_sha256 is None):
        ap.error("--decision-m y --decision-m-sha256 van juntas")
    if args.decision_m is None:
        if args.perfil_b is not None:
            ap.error("--perfil-b exige --decision-m con la opcion B")
        return None
    try:
        decision = leer_decision_m(args.decision_m, args.decision_m_sha256)
    except (OSError, ValueError) as e:
        ap.error(f"--decision-m: {e}")
    if (decision["opcion"] == "B") != (args.perfil_b is not None):
        ap.error("la opcion B exige --perfil-b, y --perfil-b solo se admite con la opcion B")
    return decision


def main():
    # Consola sin bufer: cada linea sale al terminar, tambien si se redirige a un archivo.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--humo", action="store_true", help="solo la prueba de humo")
    ap.add_argument("--only", nargs="*", help="ids de pares a correr")
    ap.add_argument("--corrida", type=_tipo_corrida, default=None,
                    help="id de corrida, ^[A-Za-z0-9_-]{1,64}$; por defecto AAAA-MM-DD_HHMM local")
    ap.add_argument("--fuente", choices=("interna", "db"), default="interna",
                    help="origen de los pares: PARES de v2 (interna) o la DB validada (db)")
    ap.add_argument("--entrada", default=None,
                    help="JSON de la DB; obligatoria con --fuente db y rechazada con interna")
    ap.add_argument("--solo-carga", action="store_true",
                    help="carga, valida e imprime conteos e ids aptos; sin servicio ni escritura")
    ap.add_argument("--huellas", default=None,
                    help="lista de huellas para verificar --entrada (P27); por omision NLA_MX_HUELLAS o "
                         "data/MANIFEST.sha256 de la raiz del repo")
    ap.add_argument("--dispositivo", choices=DISPOSITIVOS, default=DISPOSITIVO_POR_OMISION,
                    help="dispositivo que /health debe informar en los tres modelos (P40); cuda: NO VERIFICADO")
    ap.add_argument("--modelo", choices=tuple(MODELOS), default=MODELO_POR_OMISION,
                    help="modelo que /health debe informar: capa, d_model, modelos y mse_scale (P40)")
    ap.add_argument("--tolerancia-prefijo", type=_tipo_tolerancia, default=TOLERANCIA_L2,
                    help="tolerancia relativa de l2_norm de P2: 1e-5 (por omision), 1e-4, 1e-3 o 1e-2")
    ap.add_argument("--aceptacion-tolerancia", default=None,
                    help="referencia a la aceptacion por escrito; obligatoria con --tolerancia-prefijo 1e-2")
    grupo_v3 = ap.add_argument_group("criterio v3-2026-10-30 (todas exigen --criterio v3-2026-10-30)")
    grupo_v3.add_argument("--criterio", choices=CRITERIOS, default=None,
                    help="activa el criterio v3; sin la opcion, el criterio v2-2026-10-02 de siempre")
    grupo_v3.add_argument("--k", type=_tipo_k, default=None,
                    help="descripciones por posicion: 5 (controles) u 8 (experimentales); obligatoria con v3")
    grupo_v3.add_argument("--decision-m", default=None,
                    help="archivo de decision de M (opcion, n_max, m); activa nulas extra y perfil")
    grupo_v3.add_argument("--decision-m-sha256", default=None, help="huella del archivo de --decision-m (obligatoria)")
    grupo_v3.add_argument("--llamada-extra-9", default=None, metavar="ID",
                    help="D2: id del par con la llamada extra de 9 posiciones por brazo (8.2)")
    grupo_v3.add_argument("--perfil-b", nargs="+", default=None, metavar="ID",
                    help="ids que la opcion B suma a los control_positivo; solo con la opcion B")
    grupo_v3.add_argument("--agrupar-por", nargs="*", type=_tipo_campo, default=None, metavar="CAMPO",
                    help="P34: campos del par por los que se agrupa el resumen (p. ej. rol); vacio por omision")
    args = ap.parse_args()
    decision = validar_args_v3(ap, args)
    aceptacion = args.aceptacion_tolerancia.strip() if args.aceptacion_tolerancia is not None else None
    if args.tolerancia_prefijo == TOLERANCIA_CON_ACEPTACION and not aceptacion:
        ap.error("--tolerancia-prefijo 1e-2 es REVISAR: exige --aceptacion-tolerancia <referencia>")
    if aceptacion is not None and args.tolerancia_prefijo != TOLERANCIA_CON_ACEPTACION:
        ap.error("--aceptacion-tolerancia solo se admite con --tolerancia-prefijo 1e-2")
    if args.fuente == "db" and not args.entrada:
        ap.error("--entrada es obligatoria con --fuente db")
    if args.fuente == "interna" and args.entrada is not None:
        ap.error("--entrada solo se admite con --fuente db")
    if args.fuente == "interna" and args.huellas is not None:
        ap.error("--huellas solo se admite con --fuente db")
    if args.humo and args.fuente == "db":
        ap.error("--humo solo admite --fuente interna")
    if args.humo and args.solo_carga:
        ap.error("--humo y --solo-carga son excluyentes")
    base_url = args.base_url.rstrip("/")
    corrida = args.corrida or corrida_por_defecto()
    r = rutas(corrida)
    todos, fuente, descartados, excluidos = cargar_fuente(args.fuente, args.entrada, args.huellas)
    if fuente["tipo"] == "db" or args.solo_carga:
        imprimir_carga(fuente)
    if not todos:
        sys.exit("Abortado: 0 pares aptos en la fuente; no se llama al servicio.")
    pares = seleccionar_pares(args.only, todos, descartados, excluidos)
    if args.criterio:
        comprobar_orden_v3(args.only, pares)
        if args.llamada_extra_9 is not None and args.llamada_extra_9 not in {p.id for p in pares}:
            sys.exit(f"Abortado: --llamada-extra-9 {args.llamada_extra_9} no esta entre los pares de la corrida")
        faltan = [i for i in (args.perfil_b or []) if i not in {p.id for p in todos}]
        if faltan:
            sys.exit(f"Abortado: ids de --perfil-b que no estan en la fuente: {faltan}")
    if args.solo_carga:
        ids = [p.id for p in pares]
        print(f"seleccionados ({len(ids)}): {' '.join(ids) if ids else '-'}")
        sys.exit(0 if ids else 1)

    health = verificar_health(base_url, args.modelo, args.dispositivo)
    crear_carpeta(r["carpeta"])
    if args.humo:
        sys.exit(0 if humo(base_url, r["humo"]) else 1)
    if args.criterio:
        correr_corrida_v3(base_url, args, r, corrida, pares, health, fuente, aceptacion, decision)
        return

    capa = MODELOS[args.modelo]["capa"]
    razon = ComprobacionRazonMse(args.modelo)
    progreso = Progreso(r["progreso"])
    try:
        inicio = time.time()
        filtro = list(args.only) if args.only else None
        incluidos = [p.id for p in pares]
        configuracion = configuracion_registrada(health, args.modelo, args.dispositivo,
                                                 args.tolerancia_prefijo, aceptacion)
        salida = {"criterio_version": CRITERIO_VERSION, "corrida": corrida, "criterio": criterio(capa),
                  "enmiendas": ENMIENDAS, "configuracion_servicio": configuracion,
                  "prueba_instrumento_no_evidencia": True, "health": health, "fuente": fuente,
                  "filtro_only": filtro, "pares_incluidos": incluidos,
                  "inicio": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(inicio)),
                  "comprobacion_razon_mse": razon.registro(final=False), "pares": []}
        progreso.emitir("inicio", corrida=corrida, criterio_version=CRITERIO_VERSION, criterio=criterio(capa),
                        enmiendas=ENMIENDAS, configuracion_servicio=CONFIGURACION_SERVICIO, fuente=fuente,
                        filtro_only=filtro, pares_incluidos=incluidos,
                        llamadas_explain_esperadas=len(pares) * 2 * K,
                        llamadas_score_esperadas="variable", llamadas_tokenize_esperadas="variable")
        print(f"Criterio {CRITERIO_VERSION}  capa={capa}  K={K}  T={TEMPERATURA}  "
              f"max_new_tokens={MAX_NEW_TOKENS}  corrida={corrida}\n")
        for par in pares:
            print(f"--- {par.id} ({par.atributo}) ---")
            res = correr_par(base_url, par, K, progreso, capa, args.tolerancia_prefijo, razon)
            salida["pares"].append(res)
            rr = res["resumen"]
            print(f"   D_estricto={rr['D_estricto']:+.2f}  D_amplio={rr['D_amplio']:+.2f}  "
                  f"n_ventana={rr['n_posiciones_ventana']}  tw_difiere={rr['tw_difiere']}\n")
            salida["comprobacion_razon_mse"] = razon.registro(final=False)
            _guardar(r["resultados"], salida)
        fin = time.time()
        salida["comprobacion_razon_mse"] = razon.registro(final=True)
        salida["p2"] = resumen_p2(salida["pares"])
        salida.update({"fin": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(fin)),
                       "duracion_s": round(fin - inicio, 1)})
        extra_fin = {}
        if fuente["tipo"] == "db":
            final, cambiada = sha256_final(fuente["ruta"], fuente["sha256"])
            fuente["sha256_final"] = final
            salida["huella_cambiada"] = cambiada
            extra_fin["sha256_final"] = final
        _guardar(r["resultados"], salida)
        if salida.get("huella_cambiada"):
            raise HuellaCambiada(fuente["ruta"], fuente["sha256"], fuente["sha256_final"])
        progreso.emitir("fin", duracion_s=salida["duracion_s"], resultados=r["resultados"], **extra_fin)
        print(f"Duracion {salida['duracion_s']}s; guardado en {r['resultados']}")
        if salida["comprobacion_razon_mse"]["estado"] == "no_comprobada":
            print(f"AVISO: razon mse no comprobada: ninguna respuesta de /score tuvo 1 - cos >= "
                  f"{UNO_MENOS_COS_MINIMO:g} (comprobacion_razon_mse en resultados.json)")
    except BaseException as e:
        try:
            progreso.emitir("error", tipo=type(e).__name__, mensaje=str(e))
        except Exception as e_escritura:
            print(f"No se pudo escribir el evento error: {e_escritura!r}", file=sys.stderr)
        if isinstance(e, HuellaCambiada):
            sys.exit(f"Abortado: la huella de la DB cambio durante la corrida: {e}")
        raise


if __name__ == "__main__":
    main()
