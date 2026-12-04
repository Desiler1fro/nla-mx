"""
Cargador de pares de la DB de español mexicano para el piloto M1 v3 (P13).

Lee la DB con leer_db_verificada, la adapta y la valida con adaptar() y validar() de
validar_pares.py (importadas, no copiadas) y convierte a Par de piloto_m1_v2 solo los
pares sin falla dura (D2). Los descartados se informan con id, grupo, indice y reglas,
nunca con textos; descartar no aborta.

- v1: se validan todas las entradas juntas; F9, F10 y W5 cruzan los tres grupos.
- v2 (entregas con campo de estado): primero se excluyen las entradas cuyo estado no es
  exactamente "aprobado"; despues D2 se aplica solo a las aprobadas, y F9, F10 y W5 se
  calculan solo entre ellas. El validador, en cambio, revisa todas (reporte descriptivo).

Con ruta_huellas (P27), la entrada debe estar listada en HUELLAS.sha256 y su huella
coincidir antes de interpretar los datos; si no, ErrorHuellas. Sin ruta_huellas no se
verifica contra HUELLAS: el piloto la pasa siempre con --fuente db.
"""

import collections

from db_verificada import leer_db_verificada
from huellas import huella_esperada
from piloto_m1_v2 import Par
from validar_pares import (ADAPTADOR_VERSION, CRITERIO_VERSION, REGLAS_DURAS, ROLES_CONTROL, ErrorEntrada,
                           _conteo_por_regla, adaptar, detectar_formato, grupos_cruzados, referencia, validar)

ESTADO_APROBADO = "aprobado"

# Campo de Par <- clave del registro de adaptar(). atributo queda en espanol, tal como sale.
CAMPOS_PAR = {
    "id": "id",
    "atributo": "attribute",
    "termino": "keyword_cue",
    "equivalente_neutro": "keyword_neutro",
    "ejemplo_uso": "prompt_cue",
    "ejemplo_neutro": "prompt_neutro",
}


def a_par(reg):
    """Registro de adaptar() sin falla dura -> Par. Un campo que no sea texto no vacio aqui
    indica una inconsistencia con F8 y aborta con ErrorEntrada."""
    valores = {}
    for campo, clave in CAMPOS_PAR.items():
        valor = reg.get(clave)
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorEntrada(f"{reg.get('grupo')}#{reg.get('indice')}: {clave} vacio en un par sin falla dura")
        valores[campo] = valor
    rol = reg.get("rol")
    return Par(**valores, es_control=rol in ROLES_CONTROL, rol=rol)


def _ubicacion(reg):
    return {"ref": referencia(reg), "id": reg.get("id") or None, "grupo": reg.get("grupo"),
            "indice": reg.get("indice")}


def _fallas_propias(reg):
    """Reglas duras del registro validado solo, sin validacion cruzada con otros."""
    par = validar([reg])["pares"][0]
    reglas = {f["regla"] for f in par["qa"]["fallas_duras"]}
    return [r for r in REGLAS_DURAS if r in reglas]


def cruces_a_revisar(candidatos):
    """Cruces F9, F10 o W5 entre los candidatos en que interviene un control o una entrada
    que D2 descarta por otra falla, es decir, una falla dura propia (con la entrada validada
    sola). Solo se listan; no cambian ninguna decision."""
    propias = {}
    lista = []
    for regla, criterio, indices in grupos_cruzados(candidatos):
        controles = [referencia(candidatos[i]) for i in indices
                     if candidatos[i].get("rol") in ROLES_CONTROL or candidatos[i].get("grupo") == "controles"]
        for i in indices:
            if i not in propias:
                propias[i] = _fallas_propias(candidatos[i])
        otra_falla = [{"ref": referencia(candidatos[i]), "reglas": propias[i]} for i in indices if propias[i]]
        if controles or otra_falla:
            lista.append({"regla": regla, "criterio": criterio, "refs": [referencia(candidatos[i]) for i in indices],
                          "controles": controles, "descartados_por_otra_falla": otra_falla})
    return lista


def cargar_pares_db(ruta, ruta_huellas=None):
    """{"pares": [Par], "huella", "ruta_huellas", "criterio_validador", "formato_entrada",
    "adaptador_version", "ambito_validacion_cruzada", "conteos", "descartados",
    "excluidos_por_estado", "cruces_a_revisar"}. Lanza OSError, UnicodeDecodeError,
    json.JSONDecodeError, HuellaCambiada, ErrorEntrada o ErrorHuellas."""
    esperada = huella_esperada(ruta, ruta_huellas) if ruta_huellas is not None else None
    datos, huella = leer_db_verificada(ruta, esperada=esperada)
    formato = detectar_formato(datos)
    registros = adaptar(datos)
    if formato == "v2":
        candidatos = [r for r in registros if r.get("estado") == ESTADO_APROBADO]
        excluidos = [{**_ubicacion(r), "estado": r.get("estado")} for r in registros
                     if r.get("estado") != ESTADO_APROBADO]
        ambito = "aprobados"
    else:
        candidatos, excluidos, ambito = registros, [], "todas"
    reporte = validar(candidatos)
    por_clave = {(r["grupo"], r["indice"]): r for r in candidatos}

    pares, descartados, advertencias, aptos_por_rol = [], [], collections.Counter(), collections.Counter()
    pares_d2, rol_inferido_aptos = [], 0
    for p in reporte["pares"]:
        reg = por_clave[(p["grupo"], p["indice"])]
        if p["qa"]["falla_dura"]:
            reglas = {f["regla"] for f in p["qa"]["fallas_duras"]}
            descartados.append({"ref": p["ref"], "id": p["id"] or None, "grupo": p["grupo"],
                                "indice": p["indice"], "reglas": [r for r in REGLAS_DURAS if r in reglas]})
            pares_d2.append(p)
        else:
            pares.append(a_par(reg))
            aptos_por_rol[str(reg.get("rol"))] += 1
            advertencias.update({a["regla"] for a in p["qa"]["advertencias"]})
            rol_inferido_aptos += bool(reg.get("rol_inferido"))

    total = reporte["resumen"]["total"]
    # D2: toda falla dura descarta el par; el conteo por regla es el de los descartados por D2.
    conteos = {
        "total": len(registros),
        "aptos": len(pares),
        # Los controles (ROLES_CONTROL) pueden ser aptos; se identifican por rol y no forman
        # parte del analisis experimental.
        "aptos_por_rol": dict(sorted(aptos_por_rol.items())),
        "descartados": len(excluidos) + len(descartados),
        "excluidos_por_estado": len(excluidos),
        "descartados_d2": len(descartados),
        "no_evaluables": total["no_evaluables"],
        "descartados_por_regla": _conteo_por_regla(pares_d2, "fallas_duras", REGLAS_DURAS),
        "rol_inferido": sum(bool(r.get("rol_inferido")) for r in registros),
        "rol_inferido_aptos": rol_inferido_aptos,
        "por_grupo": _por_grupo(formato, registros, reporte, excluidos, descartados),
        "advertencias_aptos": dict(sorted(advertencias.items())),
    }
    cruces = cruces_a_revisar(candidatos)
    conteos["cruces_a_revisar"] = len(cruces)
    return {"pares": pares, "huella": huella, "ruta_huellas": ruta_huellas,
            "criterio_validador": CRITERIO_VERSION, "formato_entrada": formato,
            "adaptador_version": ADAPTADOR_VERSION, "ambito_validacion_cruzada": ambito,
            "conteos": conteos, "descartados": descartados, "excluidos_por_estado": excluidos,
            "cruces_a_revisar": cruces}


def _por_grupo(formato, registros, reporte, excluidos, descartados):
    if formato != "v2":
        return {g: {"total": b["pares"], "aptos": b["pares"] - b["con_falla_dura"],
                    "descartados": b["con_falla_dura"]}
                for g, b in reporte["resumen"]["por_grupo"].items()}
    grupos = list(dict.fromkeys(r["grupo"] for r in registros))
    excl = collections.Counter(e["grupo"] for e in excluidos)
    d2 = collections.Counter(d["grupo"] for d in descartados)
    total = collections.Counter(r["grupo"] for r in registros)
    return {g: {"total": total[g], "aptos": total[g] - excl[g] - d2[g], "descartados": excl[g] + d2[g],
                "excluidos_por_estado": excl[g], "descartados_d2": d2[g]}
            for g in grupos}
