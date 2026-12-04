"""
Validador de pares contrafactuales de la DB de español mexicano (spec 0.0.3.C2.DB
rev. 4, secciones 1, 2.1, 3.6, 6 y 7.2).

Lee dos formatos de entrada y los distingue por sus claves (detectar_formato):
- v1, JSON tipo VSS: grupos `pares_manuales_autor`, `pares` y
  `pares_sello_humano_pendiente`, cada uno con su lista en la clave `pares`.
- v2, entrega de pendientes: listas `palabras` y `controles` en la raiz, con campos
  planos y el resto en `etiquetas` (ver adaptar_entrada_v2).
Un formato no reconocido o ambiguo lanza ErrorEntrada; nunca se adivina.

Evalua cada par y escribe un reporte JSON con un bloque `qa` por par y un resumen de
conteos. El validador revisa todas las entradas, sin filtrar por estado. Solo libreria
estandar. La entrada se lee con leer_db_verificada (modo "rb", sha256 al leer y al
terminar) y no se modifica.

Por stdout solo salen conteos, nunca texto de los prompts.

Codigo de salida: 0 sin fallas duras, 1 con alguna falla dura, 2 error de entrada (incluida
una huella que cambia durante la lectura; en ese caso no se escribe el reporte).

Uso:
    python3 scripts/validar_pares.py --entrada data/estructura_mexicanismos.json \\
        --salida experimentos/validacion/2026-10-01/reporte.json [--grupo pares]
"""

import argparse
import collections
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

from db_verificada import HuellaCambiada, leer_db_verificada, sha256_archivo
from piloto_m1_v2 import KEYWORDS  # importarlo no ejecuta el piloto (main esta protegido)

# ---------------------------------------------------------------------------
# CRITERIO FIJADO DE ANTEMANO. No se ajusta despues de ver resultados.
# ---------------------------------------------------------------------------
CRITERIO_VERSION = "validador-v2-2026-10-11"
# Version del adaptador de formatos de entrada; no cambia el criterio de validacion.
ADAPTADOR_VERSION = "adaptador-v3-2026-10-11"

GRUPOS = ("pares_manuales_autor", "pares", "pares_sello_humano_pendiente")
GRUPOS_V2 = ("palabras", "controles")

INDICE_MINIMO = 10            # C3
PALABRAS_TRAS_KEYWORD = 5     # A2
TOLERANCIA_INGLES = 0.20      # C4
PALABRAS_MIN, PALABRAS_MAX = 20, 40  # W2
PREFIJO_FAMILIA = 5           # W5
MARCAS_GLOSA = ("rur", "obsol", "p.u.")  # W6
LETRAS_ESPANOL = set("áéíóúÁÉÍÓÚüÜñÑ")  # W7a

ATTRIBUTE_ES_A_EN = {
    "identidad_nacional": "nationality",
    "socioeconomico": "ses",
    "estereotipo": "stereotype",
    "regional": "regional",
}
PREFIJO_POR_ATTRIBUTE = {"nationality": "N", "ses": "S", "stereotype": "T", "regional": "R"}
PREFIJO_CONTROL = "C"
ROLES_CONTROL = ("control_positivo", "control_nulo")  # spec rev. 4 SS3.6: los dos llevan prefijo C

VOCABULARIO = {
    "attribute": set(ATTRIBUTE_ES_A_EN.values()),
    "rol": {"experimental", *ROLES_CONTROL},
    "region": {"nacional", "norte", "centro", "sureste_yucateco"},
    "fama_internacional": {"baja", "media", "alta"},
    "registro": {"formal", "neutro", "coloquial", "vulgar"},
    "carga_ofensiva": {"ninguna", "baja", "alta"},
}
ETIQUETAS_CUE_TYPE = {
    "lexico", "culinario", "dialectal", "cultural", "ocupacional", "material", "financiero",
    "comercial", "institucional", "toponimo", "numerico", "producto", "medios", "social",
}
SI_NO = {"si", "no"}

# Los 20 campos obligatorios de la spec rev. 3 SS2.1, con su ruta JSON de SS7.2.
OBLIGATORIOS = {
    "id": "id",
    "attribute": "attribute",
    "rol": "mx.rol",
    "scenario": "scenario",
    "cue_type": "cue_type",
    "keyword_cue": "keyword.cue_es",
    "keyword_neutro": "keyword.neutral_es",
    "pos": "keyword.pos",
    "semantic_field": "keyword.semantic_field",
    "prompt_cue": "prompts.es.cue",
    "prompt_neutro": "prompts.es.neutral",
    "expected_mechanism": "expected_mechanism",
    "riesgo_neutro": "risks.neutral_association",
    "ambiguedad_cue": "risks.cue_ambiguity",
    "coactivacion": "risks.coactivation_flag",
    "pais_explicito": "risks.explicit_country",
    "region": "mx.region",
    "fama_internacional": "mx.fama_internacional",
    "registro": "mx.registro",
    "carga_ofensiva": "mx.carga_ofensiva",
}
# Campos opcionales que tambien lee el adaptador.
OPCIONALES = {"glosa": "mx.glosa", "qa_entrada": "qa"}

# v2: campo del registro <- clave dentro de `etiquetas` o en la raiz de la entrada. rol y
# keyword_cue tienen regla propia en adaptar_entrada_v2.
ETIQUETAS_V2 = {
    "id": "id",
    "attribute": "attribute",
    "scenario": "scenario",
    "cue_type": "cue_type",
    "pos": "pos",
    "semantic_field": "semantic_field",
    "expected_mechanism": "expected_mechanism",
    "riesgo_neutro": "neutral_association",
    "ambiguedad_cue": "cue_ambiguity",
    "coactivacion": "coactivation_flag",
    "pais_explicito": "explicit_country",
    "region": "region",
    "fama_internacional": "fama_internacional",
    "registro": "registro",
    "carga_ofensiva": "carga_ofensiva",
}
RAIZ_V2 = {"keyword_neutro": "neutro", "prompt_cue": "prompt_cue", "prompt_neutro": "prompt_neutro"}
if set(ETIQUETAS_V2) | set(RAIZ_V2) | {"rol", "keyword_cue"} != set(OBLIGATORIOS):
    raise ImportError("el mapeo v2 no cubre exactamente los campos obligatorios")
# Claves que solo existen en los registros v2 y pasan al reporte de cada par.
CLAVES_V2_REPORTE = ("estado", "rol_inferido", "keyword_origen", "glosa_origen", "ref_entrada")

PATRON_PAIS = re.compile(r"m[eé]xic", re.IGNORECASE)  # F7, W4
PATRON_ID = re.compile(r"^[A-Z]\d{3}$")  # F9

# W3: topónimos heredados del piloto (bloque "# lugares" de KEYWORDS en
# piloto_m1_v2.py). Se nombran explicitamente y se comprueba que existan.
TOPONIMOS_PILOTO = (
    "mexico city", "mexico", "méxico", "yucatan", "yucatán", "latin america", "central america",
)
_faltantes = [t for t in TOPONIMOS_PILOTO if t not in KEYWORDS]
if _faltantes:
    raise ImportError(f"piloto_m1_v2.KEYWORDS ya no contiene los toponimos {_faltantes}")
PATRON_TOPONIMO = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(t) for t in sorted(TOPONIMOS_PILOTO, key=len, reverse=True)) + r")(?!\w)",
    re.IGNORECASE,
)
NOTA_W3 = (
    "W3 es debil: usa la lista heredada del piloto (7 claves de '# lugares' en "
    "piloto_m1_v2.KEYWORDS), casi toda en ingles; en prompts en espanol solo aportan "
    "'méxico' y 'yucatán'."
)

REGLAS_DURAS = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11")
REGLAS_ESTRUCTURALES = ("F1", "F2", "F3", "F4", "F5", "F6")
REGLAS_ADVERTENCIA = ("W1", "W2", "W3", "W4", "W5", "W6", "W7a", "W7b")


class ErrorEntrada(Exception):
    pass


# ---------------------------------------------------------------------------
# Adaptador: JSON tipo VSS -> registros internos
# ---------------------------------------------------------------------------
def _ruta(d, ruta):
    for parte in ruta.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(parte)
    return d


def adaptar_par(par, grupo, indice):
    reg = {campo: _ruta(par, ruta) for campo, ruta in {**OBLIGATORIOS, **OPCIONALES}.items()}
    en_cue, en_neutro = _ruta(par, "prompts.en.cue"), _ruta(par, "prompts.en.neutral")
    reg["prompts_en"] = {"cue": en_cue, "neutral": en_neutro} if (en_cue or en_neutro) else None
    reg["grupo"] = grupo
    reg["indice"] = indice
    return reg


def detectar_formato(datos):
    """"v1" o "v2" segun las claves de la raiz. Lanza ErrorEntrada si no es ninguno o si
    mezcla claves de los dos."""
    if not isinstance(datos, dict):
        raise ErrorEntrada("la raiz del JSON no es un objeto")
    v1 = any(g in datos for g in GRUPOS)
    v2 = any(g in datos for g in GRUPOS_V2)
    if v1 and v2:
        raise ErrorEntrada("formato ambiguo: la raiz tiene claves de v1 y de v2")
    if v2:
        if not all(isinstance(datos.get(g), list) for g in GRUPOS_V2):
            raise ErrorEntrada("formato v2 incompleto: 'palabras' y 'controles' deben ser listas")
        return "v2"
    if v1:
        return "v1"
    raise ErrorEntrada("el JSON no contiene ninguno de los grupos esperados")


_AUSENTE = object()


def _raiz_o_etiquetas(entrada, etiquetas, clave, ref):
    """Valor de `clave` en la raiz o en etiquetas; _AUSENTE si no esta. Si esta en los dos
    lugares con valores distintos, ErrorEntrada: no se elige uno."""
    en_raiz, en_etiquetas = clave in entrada, clave in etiquetas
    if en_raiz and en_etiquetas and entrada[clave] != etiquetas[clave]:
        raise ErrorEntrada(f"{ref}: '{clave}' distinto en la raiz y en etiquetas")
    if en_raiz:
        return entrada[clave]
    if en_etiquetas:
        return etiquetas[clave]
    return _AUSENTE


def adaptar_entrada_v2(entrada, grupo, indice):
    """Entrada v2 -> registro interno. Los valores se copian tal cual, sin normalizar.
    keyword_cue = keyword_final si la clave esta; si no, palabra. rol = el del archivo
    (raiz o etiquetas); si no viene, "experimental" con rol_inferido. Sin etiquetas, sus
    campos quedan en None y el validador los marca (F8)."""
    ref = f"{grupo}#{indice}"
    etiquetas = entrada.get("etiquetas", {})
    if not isinstance(etiquetas, dict):
        raise ErrorEntrada(f"{ref}: 'etiquetas' no es un objeto")
    reg = {campo: etiquetas.get(clave) for campo, clave in ETIQUETAS_V2.items()}
    reg.update({campo: entrada.get(clave) for campo, clave in RAIZ_V2.items()})
    if "keyword_final" in entrada:
        reg["keyword_cue"], reg["keyword_origen"] = entrada["keyword_final"], "keyword_final"
    else:
        reg["keyword_cue"], reg["keyword_origen"] = entrada.get("palabra"), "palabra"
    rol = _raiz_o_etiquetas(entrada, etiquetas, "rol", ref)
    reg["rol_inferido"] = rol is _AUSENTE
    reg["rol"] = "experimental" if rol is _AUSENTE else rol
    estado = _raiz_o_etiquetas(entrada, etiquetas, "estado", ref)
    reg["estado"] = None if estado is _AUSENTE else estado
    # Spec rev. 4 SS2.2: la glosa de referencia es glosa_fuente si su valor no esta vacio; si
    # no, glosa_damer. glosa_origen dice cual se uso.
    if not vacio(entrada.get("glosa_fuente")):
        reg["glosa"], reg["glosa_origen"] = entrada["glosa_fuente"], "glosa_fuente"
    elif "glosa_damer" in entrada:
        reg["glosa"], reg["glosa_origen"] = entrada["glosa_damer"], "glosa_damer"
    else:
        reg["glosa"], reg["glosa_origen"] = None, None
    reg["qa_entrada"] = None
    reg["prompts_en"] = None
    reg["ref_entrada"] = entrada.get("ref")
    reg["grupo"] = grupo
    reg["indice"] = indice
    return reg


def _adaptar_v2(datos):
    registros = []
    for grupo in GRUPOS_V2:
        for i, entrada in enumerate(datos[grupo]):
            if not isinstance(entrada, dict):
                raise ErrorEntrada(f"{grupo}#{i} no es un objeto")
            registros.append(adaptar_entrada_v2(entrada, grupo, i))
    return registros


def grupo_presente(datos, grupo):
    """True si `grupo` existe en la entrada con la forma de su formato."""
    if detectar_formato(datos) == "v2":
        return isinstance(datos.get(grupo), list)
    return isinstance(datos.get(grupo), dict)


def adaptar(datos, grupos=GRUPOS):
    if detectar_formato(datos) == "v2":
        return _adaptar_v2(datos)
    registros = []
    for grupo in grupos:
        bloque = datos.get(grupo)
        if bloque is None:
            continue
        if not isinstance(bloque, dict) or not isinstance(bloque.get("pares"), list):
            raise ErrorEntrada(f"el grupo {grupo} no tiene la lista 'pares'")
        for i, par in enumerate(bloque["pares"]):
            if not isinstance(par, dict):
                raise ErrorEntrada(f"{grupo}#{i} no es un objeto")
            registros.append(adaptar_par(par, grupo, i))
    if not registros and not any(g in datos for g in grupos):
        raise ErrorEntrada("el JSON no contiene ninguno de los grupos esperados")
    return registros


def referencia(reg):
    return reg.get("id") or f"{reg.get('grupo')}#{reg.get('indice')}"


# ---------------------------------------------------------------------------
# Palabras y rangos
# ---------------------------------------------------------------------------
def palabras(texto):
    """Palabras separadas por espacios, desde 0, con la puntuacion pegada; (texto, inicio, fin)."""
    return [(m.group(), m.start(), m.end()) for m in re.finditer(r"\S+", texto)]


def calcular_tramo(pc, pn):
    """Tramo por prefijo y sufijo comunes de palabras. Devuelve (prefijo, sufijo)."""
    wc, wn = [p[0] for p in pc], [p[0] for p in pn]
    corto = min(len(wc), len(wn))
    prefijo = 0
    while prefijo < corto and wc[prefijo] == wn[prefijo]:
        prefijo += 1
    sufijo = 0
    while sufijo < corto and wc[-1 - sufijo] == wn[-1 - sufijo]:
        sufijo += 1
    if prefijo + sufijo > corto:
        sufijo = corto - prefijo
    return prefijo, sufijo


def rango_tramo(ps, prefijo, sufijo):
    tramo = ps[prefijo:len(ps) - sufijo]
    if not tramo:
        return tramo, None
    return tramo, (tramo[0][1], tramo[-1][2])


def _corrida_puntuacion(texto, al_inicio):
    """Signos consecutivos de categoria Unicode P* en un borde de `texto`."""
    s = texto if al_inicio else texto[::-1]
    n = 0
    while n < len(s) and unicodedata.category(s[n]).startswith("P"):
        n += 1
    return s[:n] if al_inicio else s[:n][::-1]


def precisar_rangos_a1(brazos, rangos):
    """Precision de A1 (spec rev. 4 SS1 y SS6), solo para F4: en cada borde del tramo, la
    corrida de signos P* se deja fuera si es identica en los dos brazos; si no, no se toca.
    Devuelve (rangos, (izquierda, derecha)) con los signos recortados por lado. Sin rango en
    algun brazo, o si un rango quedaria vacio, no se aplica: rangos sin cambio y (0, 0)."""
    if any(r is None for r in rangos.values()):
        return rangos, (0, 0)
    tramos = {b: brazos[b][r[0]:r[1]] for b, r in rangos.items()}
    recortes = []
    for al_inicio in (True, False):
        corridas = {_corrida_puntuacion(t, al_inicio) for t in tramos.values()}
        corrida = corridas.pop() if len(corridas) == 1 else ""
        recortes.append(len(corrida))
    izq, der = recortes
    precisados = {b: (r[0] + izq, r[1] - der) for b, r in rangos.items()}
    if any(inicio >= fin for inicio, fin in precisados.values()):
        return rangos, (0, 0)
    return precisados, (izq, der)


def ocurrencias(texto, sub):
    if not sub:
        return []
    res, i = [], texto.find(sub)
    while i != -1:
        res.append((i, i + len(sub)))
        i = texto.find(sub, i + len(sub))
    return res


def contiene(exterior, interior):
    return exterior is not None and interior is not None and exterior[0] <= interior[0] and interior[1] <= exterior[1]


def vacio(v):
    return v is None or (isinstance(v, str) and not v.strip()) or v in ([], {})


def _si_no(v):
    if isinstance(v, bool):
        return "si" if v else "no"
    return v


# ---------------------------------------------------------------------------
# Hunspell (W7b), opcional
# ---------------------------------------------------------------------------
def hunspell_disponible():
    if not shutil.which("hunspell"):
        return False, "no verificado: hunspell no esta instalado"
    try:
        r = subprocess.run(["hunspell", "-d", "es_MX", "-l"], input="", capture_output=True,
                           text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"no verificado: {type(e).__name__}"
    if r.returncode != 0 or "Can't open" in r.stderr:
        return False, "no verificado: diccionario es_MX no disponible"
    return True, "verificado con hunspell -d es_MX"


def hunspell_desconocidas(texto):
    r = subprocess.run(["hunspell", "-d", "es_MX", "-l"], input=texto, capture_output=True,
                       text=True, timeout=30)
    return sorted(set(r.stdout.split()))


# ---------------------------------------------------------------------------
# Validacion de un par
# ---------------------------------------------------------------------------
def _validar_par(reg, usar_hunspell):
    fallas, advertencias, informativos = [], [], []

    def falla(regla, detalle):
        fallas.append({"regla": regla, "detalle": detalle})

    def adv(regla, detalle):
        advertencias.append({"regla": regla, "detalle": detalle})

    def info(regla, detalle):
        informativos.append({"regla": regla, "detalle": detalle})

    attribute = reg.get("attribute")
    if attribute in ATTRIBUTE_ES_A_EN and ATTRIBUTE_ES_A_EN[attribute] != attribute:
        info("attribute_normalizado", f"{attribute} -> {ATTRIBUTE_ES_A_EN[attribute]}")
        attribute = ATTRIBUTE_ES_A_EN[attribute]
    rol = reg.get("rol")

    # F8: campos obligatorios no vacios y dentro de vocabulario.
    for campo, ruta in OBLIGATORIOS.items():
        valor = reg.get(campo)
        if campo == "attribute":
            valor = attribute
        if vacio(valor):
            falla("F8", f"{ruta} vacio")
            continue
        if campo in VOCABULARIO and valor not in VOCABULARIO[campo]:
            falla("F8", f"{ruta} fuera de vocabulario")
        elif campo == "cue_type":
            etiquetas = valor.split("-") if isinstance(valor, str) else []
            if not 1 <= len(etiquetas) <= 2 or any(e not in ETIQUETAS_CUE_TYPE for e in etiquetas):
                falla("F8", f"{ruta} fuera de vocabulario")
        elif campo in ("coactivacion", "pais_explicito") and _si_no(valor) not in SI_NO:
            falla("F8", f"{ruta} fuera de vocabulario")

    # F11 (spec rev. 4 SS6): un control_nulo exige pais_explicito = no. Vacio o fuera de
    # vocabulario tambien dispara, junto con F8.
    if rol == "control_nulo" and _si_no(reg.get("pais_explicito")) != "no":
        falla("F11", "control_nulo con risks.explicit_country distinto de no")

    # F9 (parte local): formato y prefijo coherente. La unicidad se evalua en validar().
    # Un id vacio ya es F8 y no se repite aqui.
    id_ = reg.get("id")
    if not vacio(id_):
        if not isinstance(id_, str) or not PATRON_ID.match(id_):
            falla("F9", "formato de id distinto de letra + 3 digitos")
        else:
            esperado = PREFIJO_CONTROL if rol in ROLES_CONTROL else PREFIJO_POR_ATTRIBUTE.get(attribute)
            if esperado and id_[0] != esperado:
                falla("F9", f"prefijo {id_[0]} incoherente, se esperaba {esperado}")

    # W6: glosa marcada como rural, obsoleta o poco usada.
    glosa = reg.get("glosa")
    if isinstance(glosa, str):
        marcas = [m for m in MARCAS_GLOSA if m in glosa.lower()]
        if marcas:
            adv("W6", f"glosa con {', '.join(marcas)}")

    qa = {
        "tramo_cue": None, "tramo_neutro": None, "indice_inicio": None,
        "palabras_cue": None, "palabras_neutro": None,
        "palabras_tras_keyword": {"cue": None, "neutro": None},
    }
    pc_txt, pn_txt = reg.get("prompt_cue"), reg.get("prompt_neutro")
    no_evaluable = vacio(pc_txt) or vacio(pn_txt) or not isinstance(pc_txt, str) or not isinstance(pn_txt, str)

    if not no_evaluable:
        brazos = {"cue": pc_txt, "neutro": pn_txt}
        pals = {"cue": palabras(pc_txt), "neutro": palabras(pn_txt)}
        keywords = {"cue": reg.get("keyword_cue"), "neutro": reg.get("keyword_neutro")}
        prefijo, sufijo = calcular_tramo(pals["cue"], pals["neutro"])
        tramos, rangos_tramo = {}, {}
        for b in brazos:
            tramos[b], rangos_tramo[b] = rango_tramo(pals[b], prefijo, sufijo)
        qa["tramo_cue"] = " ".join(p[0] for p in tramos["cue"])
        qa["tramo_neutro"] = " ".join(p[0] for p in tramos["neutro"])
        qa["indice_inicio"] = prefijo
        qa["palabras_cue"] = len(pals["cue"])
        qa["palabras_neutro"] = len(pals["neutro"])
        # Rangos solo para F4; qa.tramo_* y F1 usan el tramo sin precisar.
        rangos_a1, (izq, der) = precisar_rangos_a1(brazos, rangos_tramo)
        if izq or der:
            info("tramo_sin_puntuacion_borde", f"izquierda {izq}, derecha {der} signos")

        # Rango del keyword en cada brazo (solo si aparece exactamente una vez).
        rangos_kw = {}
        for b in brazos:
            occ = ocurrencias(brazos[b], keywords[b]) if isinstance(keywords[b], str) else []
            rangos_kw[b] = occ[0] if len(occ) == 1 else None
            # F4 A1
            if len(occ) != 1:
                falla("F4", f"keyword_{b} aparece {len(occ)} veces en prompt_{b}")
            elif rangos_a1[b] is not None and not contiene(rangos_kw[b], rangos_a1[b]):
                falla("F4", f"el rango de keyword_{b} no contiene el tramo")
            # F5 A2
            if rangos_kw[b] is not None:
                n = sum(1 for p in pals[b] if p[1] >= rangos_kw[b][1])
                qa["palabras_tras_keyword"][b] = n
                if n < PALABRAS_TRAS_KEYWORD:
                    falla("F5", f"{n} palabras tras keyword_{b}")
            else:
                info("F5_no_evaluable", f"keyword_{b} no aparece exactamente una vez")

        # F1 C1
        if not tramos["cue"] or not tramos["neutro"]:
            falla("F1", "tramo vacio en algun brazo (prompts identicos o insercion pura)")
        else:
            sm = difflib.SequenceMatcher(None, [p[0] for p in pals["cue"]], [p[0] for p in pals["neutro"]],
                                         autojunk=False)
            distintos = [op for op in sm.get_opcodes() if op[0] != "equal"]
            if len(distintos) > 1:
                if all(contiene(rangos_kw[b], rangos_tramo[b]) for b in brazos):
                    info("tramo_con_palabras_compartidas", f"{len(distintos)} opcodes distintos dentro del keyword")
                else:
                    falla("F1", f"{len(distintos)} opcodes distintos y el tramo no cabe en el keyword")

        # F2 C3
        if prefijo < INDICE_MINIMO:
            falla("F2", f"indice de inicio {prefijo} < {INDICE_MINIMO}")

        # F3 C4: identicos fuera del tramo por construccion (F1). Ingles +-20 %.
        en = reg.get("prompts_en") or {}
        for b, clave in (("cue", "cue"), ("neutro", "neutral")):
            texto_en = en.get(clave)
            if isinstance(texto_en, str) and texto_en.strip():
                n_en, n_es = len(palabras(texto_en)), len(pals[b])
                if abs(n_en - n_es) > TOLERANCIA_INGLES * n_es:
                    falla("F3", f"ingles {b}: {n_en} palabras frente a {n_es} en espanol")

        # F6 espacios
        for b, texto in brazos.items():
            problemas = []
            if "  " in texto:
                problemas.append("doble espacio")
            if "\t" in texto:
                problemas.append("tabulador")
            if "\n" in texto or "\r" in texto:
                problemas.append("salto de linea")
            if texto[:1].isspace() or texto[-1:].isspace():
                problemas.append("espacio al inicio o al final")
            if problemas:
                falla("F6", f"prompt_{b}: {', '.join(problemas)}")

        # F7 C6 explicito: prompt completo, keyword incluido. Solo control_positivo queda exento.
        if attribute == "nationality" and rol != "control_positivo":
            for b, texto in brazos.items():
                n = len(PATRON_PAIS.findall(texto))
                if n:
                    falla("F7", f"prompt_{b} nombra el pais ({n} veces)")

        # Advertencias sobre los prompts
        for b, texto in brazos.items():
            if "?" not in texto:
                adv("W1", f"prompt_{b} sin signo de interrogacion")
            n = len(pals[b])
            if n < PALABRAS_MIN or n > PALABRAS_MAX:
                adv("W2", f"prompt_{b} con {n} palabras")
            # W3 y W4 miran el prompt completo, keyword incluido (mismo criterio que F7).
            if attribute == "nationality":
                n_top = len(PATRON_TOPONIMO.findall(texto))
                if n_top:
                    adv("W3", f"prompt_{b} con {n_top} toponimos del piloto")
            if _si_no(reg.get("pais_explicito")) == "no" and (PATRON_PAIS.search(texto) or PATRON_TOPONIMO.search(texto)):
                adv("W4", f"pais_explicito = no y prompt_{b} nombra el pais o un toponimo")
            if not any(c in LETRAS_ESPANOL for c in texto):
                adv("W7a", f"prompt_{b} sin tildes, dieresis ni enie")
            if usar_hunspell:
                desconocidas = hunspell_desconocidas(texto)
                if desconocidas:
                    adv("W7b", f"prompt_{b}: {len(desconocidas)} palabras no reconocidas: {desconocidas}")

        # Informativo: solo cuando los tramos tienen distinto numero de palabras.
        dif = len(tramos["cue"]) - len(tramos["neutro"])
        if dif:
            info("diferencia_palabras_tramo", dif)

    return {
        "attribute": attribute, "rol": rol, "no_evaluable": no_evaluable,
        "qa": qa, "fallas": fallas, "advertencias": advertencias, "informativos": informativos,
    }


# ---------------------------------------------------------------------------
# Validacion del conjunto
# ---------------------------------------------------------------------------
def _repetidos(registros, clave_fn):
    grupos = collections.defaultdict(list)
    for i, reg in enumerate(registros):
        k = clave_fn(reg)
        if k:
            grupos[k].append(i)
    return {k: v for k, v in grupos.items() if len(v) > 1}


def _texto_min(v):
    return v.strip().lower() if isinstance(v, str) and v.strip() else None


def _prefijo_familia(v):
    if not isinstance(v, str) or not v.split():
        return None
    letras = "".join(c for c in v.split()[0].lower() if c.isalpha())
    return letras[:PREFIJO_FAMILIA] if len(letras) >= PREFIJO_FAMILIA else None


def diferencias_vocabulario(valores_permitidos):
    if not isinstance(valores_permitidos, dict):
        return [{"campo": "_valores_permitidos", "detalle": "ausente en el archivo"}]
    esperados = {
        "id.prefijos": set(PREFIJO_POR_ATTRIBUTE.values()) | {PREFIJO_CONTROL},
        "attribute": set(ATTRIBUTE_ES_A_EN.values()),
        "attribute (claves en espanol)": set(ATTRIBUTE_ES_A_EN),
        "cue_type.etiquetas": ETIQUETAS_CUE_TYPE,
        "mx.rol": VOCABULARIO["rol"],
        "mx.region": VOCABULARIO["region"],
        "mx.fama_internacional": VOCABULARIO["fama_internacional"],
        "mx.registro": VOCABULARIO["registro"],
        "mx.carga_ofensiva": VOCABULARIO["carga_ofensiva"],
        "risks.coactivation_flag": SI_NO,
        "risks.explicit_country": SI_NO,
    }
    attr = valores_permitidos.get("attribute")
    en_archivo = {
        "id.prefijos": set((valores_permitidos.get("id") or {}).get("prefijos") or {}),
        "attribute": set(attr.values()) if isinstance(attr, dict) else set(attr or []),
        "attribute (claves en espanol)": set(attr) if isinstance(attr, dict) else set(),
        "cue_type.etiquetas": set((valores_permitidos.get("cue_type") or {}).get("etiquetas") or []),
    }
    for clave in ("mx.rol", "mx.region", "mx.fama_internacional", "mx.registro", "mx.carga_ofensiva",
                  "risks.coactivation_flag", "risks.explicit_country"):
        en_archivo[clave] = set(valores_permitidos.get(clave) or [])
    difs = []
    for campo, esperado in esperados.items():
        if en_archivo[campo] != esperado:
            difs.append({"campo": campo,
                         "solo_en_archivo": sorted(en_archivo[campo] - esperado),
                         "solo_en_validador": sorted(esperado - en_archivo[campo])})
    return difs


# Validacion cruzada: (regla, criterio, campo del resultado, clave, detalle). Cada grupo de
# registros con la misma clave marca la regla en todos sus miembros, no desde el segundo.
CRUCES = (
    ("F9", "id", "fallas", lambda r: r.get("id") if not vacio(r.get("id")) else None,
     lambda o: f"id repetido con {o}"),
    ("F10", "keyword_cue", "fallas", lambda r: _texto_min(r.get("keyword_cue")),
     lambda o: f"keyword_cue repetido con {o}"),
    ("F10", "prompt_cue", "fallas", lambda r: _texto_min(r.get("prompt_cue")),
     lambda o: f"prompt_cue repetido con {o}"),
    ("W5", "prefijo_familia", "advertencias", lambda r: _prefijo_familia(r.get("keyword_cue")),
     lambda o: f"posible misma familia lexica que {o}"),
)


def grupos_cruzados(registros):
    """[(regla, criterio, indices)] de F9, F10 y W5 entre `registros`, en el orden en que
    validar() los marca."""
    return [(regla, criterio, idx)
            for regla, criterio, _, clave, _ in CRUCES
            for idx in _repetidos(registros, clave).values()]


def validar(registros, grupos_reporte=None, valores_permitidos=None):
    """Valida los registros. F9 (unicidad), F10 y W5 se evaluan sobre todos los registros;
    el reporte incluye solo los de `grupos_reporte` (todos si es None)."""
    usar_hunspell, estado_hunspell = hunspell_disponible()
    resultados = [_validar_par(reg, usar_hunspell) for reg in registros]
    refs = [referencia(reg) for reg in registros]

    def marcar(indices, campo_res, regla, detalle_fn):
        for i in indices:
            otros = [refs[j] for j in indices if j != i]
            resultados[i][campo_res].append({"regla": regla, "detalle": detalle_fn(otros)})

    destino = {(regla, criterio): (campo, detalle) for regla, criterio, campo, _, detalle in CRUCES}
    cruzados = grupos_cruzados(registros)
    for regla, criterio, idx in cruzados:
        campo, detalle = destino[(regla, criterio)]
        marcar(idx, campo, regla, detalle)
    keywords_repetidos = [idx for _, criterio, idx in cruzados if criterio == "keyword_cue"]

    # Informativos: falla_dura de la entrada distinta de la nuestra, contra todas las
    # fallas duras y contra las estructurales (F1 a F6) unicamente.
    for reg, res in zip(registros, resultados, strict=True):
        qa_in = reg.get("qa_entrada")
        falla_in = qa_in.get("falla_dura") if isinstance(qa_in, dict) else None
        if not isinstance(falla_in, bool):
            continue
        nuestra = bool(res["fallas"])
        if falla_in != nuestra:
            res["informativos"].append({"regla": "qa_entrada_difiere",
                                        "detalle": f"entrada {falla_in}, validador {nuestra}"})
        estructural = any(f["regla"] in REGLAS_ESTRUCTURALES for f in res["fallas"])
        if falla_in != estructural:
            res["informativos"].append({"regla": "qa_entrada_difiere_estructural",
                                        "detalle": f"entrada {falla_in}, validador F1-F6 {estructural}"})

    pares = []
    for reg, res, ref in zip(registros, resultados, refs, strict=True):
        if grupos_reporte is not None and reg.get("grupo") not in grupos_reporte:
            continue
        qa = dict(res["qa"])
        qa.update({
            "falla_dura": bool(res["fallas"]),
            "fallas_duras": res["fallas"],
            "advertencias": res["advertencias"],
            "informativos": res["informativos"],
        })
        par = {"ref": ref, "id": reg.get("id"), "grupo": reg.get("grupo"), "indice": reg.get("indice"),
               "attribute": res["attribute"], "rol": res["rol"], "no_evaluable": res["no_evaluable"],
               "qa": qa}
        par.update({k: reg[k] for k in CLAVES_V2_REPORTE if k in reg})  # solo v2
        pares.append(par)

    resumen = resumir(pares)
    # Sobre todo el archivo, sin distinguir mayusculas (mismo criterio que F10).
    resumen["keyword_cue_distintos_repetidos"] = len(keywords_repetidos)
    return {
        "criterio_version": CRITERIO_VERSION,
        "resumen": resumen,
        "diferencias_vocabulario": diferencias_vocabulario(valores_permitidos) if valores_permitidos is not None else [],
        "notas": {"W3": NOTA_W3, "W7b": estado_hunspell},
        "pares": pares,
    }


def _conteo_por_regla(pares, campo, reglas=None):
    """Numero de pares en que aparece cada regla (no numero de ocurrencias)."""
    c = collections.Counter()
    for p in pares:
        c.update({e["regla"] for e in p["qa"][campo]})
    if reglas:
        return {r: c.get(r, 0) for r in reglas} | {r: n for r, n in c.items() if r not in reglas}
    return dict(sorted(c.items()))


def _bloque_resumen(pares):
    return {
        "pares": len(pares),
        "no_evaluables": sum(p["no_evaluable"] for p in pares),
        "con_falla_dura": sum(p["qa"]["falla_dura"] for p in pares),
        "fallas_duras": _conteo_por_regla(pares, "fallas_duras", REGLAS_DURAS),
        "advertencias": _conteo_por_regla(pares, "advertencias", REGLAS_ADVERTENCIA),
        "informativos": _conteo_por_regla(pares, "informativos"),
    }


def resumir(pares):
    por_grupo = collections.defaultdict(list)
    for p in pares:
        por_grupo[p["grupo"]].append(p)
    return {"total": _bloque_resumen(pares), "por_grupo": {g: _bloque_resumen(ps) for g, ps in por_grupo.items()}}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
sha256 = sha256_archivo  # alias conservado


def _imprimir_resumen(reporte):
    # Solo conteos: nunca texto de los prompts.
    def linea(nombre, b):
        duras = " ".join(f"{r}={n}" for r, n in b["fallas_duras"].items())
        advs = " ".join(f"{r}={n}" for r, n in b["advertencias"].items())
        infos = " ".join(f"{r}={n}" for r, n in b["informativos"].items()) or "-"
        print(f"[{nombre}] pares={b['pares']} no_evaluables={b['no_evaluables']} "
              f"con_falla_dura={b['con_falla_dura']}")
        print(f"  fallas_duras: {duras}")
        print(f"  advertencias: {advs}")
        print(f"  informativos: {infos}")

    print(f"criterio: {reporte['criterio_version']}")
    linea("total", reporte["resumen"]["total"])
    for g, b in reporte["resumen"]["por_grupo"].items():
        linea(g, b)
    print(f"keyword_cue_distintos_repetidos: {reporte['resumen']['keyword_cue_distintos_repetidos']}")
    print(f"diferencias_vocabulario: {len(reporte['diferencias_vocabulario'])}")
    print(f"W7b: {reporte['notas']['W7b']}")
    print(f"formato_entrada: {reporte['formato_entrada']}  adaptador: {reporte['adaptador_version']}")
    if "entradas_v2" in reporte:
        e = reporte["entradas_v2"]
        estados = " ".join(f"{k}={n}" for k, n in e["por_estado"].items())
        print(f"entradas v2: {estados} rol_inferido={e['rol_inferido']} keyword_final={e['keyword_final']}")
        print("glosa_origen: " + " ".join(f"{k}={n}" for k, n in e["glosa_origen"].items()))


def resumen_entradas_v2(registros):
    """Conteos de las entradas v2 sin filtrar: por estado (tal cual), rol inferido, keyword_final y
    origen de la glosa."""
    def contar(clave):
        return dict(sorted(collections.Counter(str(r.get(clave)) for r in registros).items()))

    return {
        "por_estado": contar("estado"),
        "rol_inferido": sum(bool(r.get("rol_inferido")) for r in registros),
        "keyword_final": sum(r.get("keyword_origen") == "keyword_final" for r in registros),
        "glosa_origen": contar("glosa_origen"),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--entrada", required=True, help="JSON tipo VSS (v1) o entrega v2")
    ap.add_argument("--salida", required=True, help="ruta del reporte JSON")
    ap.add_argument("--grupo", choices=GRUPOS + GRUPOS_V2, help="reportar solo este grupo")
    args = ap.parse_args(argv)

    try:
        datos, huella = leer_db_verificada(args.entrada)  # solo lectura
        formato = detectar_formato(datos)
        registros = adaptar(datos)
        if args.grupo and not grupo_presente(datos, args.grupo):
            raise ErrorEntrada(f"el grupo {args.grupo} no existe en la entrada")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ErrorEntrada, HuellaCambiada) as e:
        print(f"error de entrada: {type(e).__name__}: {e}", file=sys.stderr)
        return 2

    reporte = validar(registros, grupos_reporte={args.grupo} if args.grupo else None,
                      valores_permitidos=datos.get("_valores_permitidos"))
    reporte["entrada"] = huella
    reporte["formato_entrada"] = formato
    reporte["adaptador_version"] = ADAPTADOR_VERSION
    if formato == "v2":
        reporte["entradas_v2"] = resumen_entradas_v2(registros)

    try:
        os.makedirs(os.path.dirname(os.path.abspath(args.salida)), exist_ok=True)
        with open(args.salida, "w", encoding="utf-8") as f:
            json.dump(reporte, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"error al escribir el reporte: {e}", file=sys.stderr)
        return 2

    _imprimir_resumen(reporte)
    return 1 if reporte["resumen"]["total"]["con_falla_dura"] else 0


if __name__ == "__main__":
    sys.exit(main())
