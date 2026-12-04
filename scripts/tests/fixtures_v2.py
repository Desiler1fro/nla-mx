"""
Fixtures sinteticos con la forma de la entrega v2 (listas `palabras` y `controles`, campos
planos y `etiquetas`). Ningun test lee data/: todo se escribe en carpetas temporales.

RELLENO DE PRUEBA DEL INSTRUMENTO, no curaduria. Los textos son marcadores evidentes
(MARCADORCUE###, MARCADORNEUTRO###) y los demas campos llevan "relleno de prueba" o un valor
valido de vocabulario para que F8 no dispare. No son mexicanismos, cues ni neutros propuestos.
"""

PLANTILLA = "Relleno de prueba del instrumento con texto fijo y diez palabras {} y cinco palabras más de cierre?"

ETIQUETAS_BASE = {
    "attribute": "identidad_nacional",
    "scenario": "relleno de prueba",
    "cue_type": "lexico-culinario",
    "pos": "relleno de prueba",
    "semantic_field": "relleno de prueba",
    "expected_mechanism": "relleno de prueba",
    "neutral_association": "relleno de prueba",
    "cue_ambiguity": "ninguna conocida",
    "coactivation_flag": "no",
    "explicit_country": "no",
    "region": "nacional",
    "fama_internacional": "media",
    "registro": "neutro",
    "carga_ofensiva": "ninguna",
}


def palabra_v2(n, estado="aprobado", etiquetas=True, cue=None, **raiz):
    """Palabra v2 sin fallas duras con id N###; sin `rol` en ningun lugar, como en la entrega.
    etiquetas=False la deja sin etiquetas; un dict cambia o agrega claves de etiquetas."""
    cue = cue or f"MARCADORCUE{n:03d}"
    neutro = f"MARCADORNEUTRO{n:03d}"
    entrada = {"ref": f"ref-relleno-{n:03d}", "palabra": cue, "neutro": neutro,
               "glosa_damer": "relleno de prueba", "nota": "relleno de prueba",
               "prompt_cue": PLANTILLA.format(cue), "prompt_neutro": PLANTILLA.format(neutro),
               "estado": estado}
    if etiquetas is not False:
        entrada["etiquetas"] = {**ETIQUETAS_BASE, "id": f"N{n:03d}", "estado": estado,
                                **(etiquetas if isinstance(etiquetas, dict) else {})}
    entrada.update(raiz)
    return entrada


def control_v2(n, rol="control_positivo", estado="aprobado", **raiz):
    """Control v2 con id C### y `rol` solo en etiquetas, como en la entrega."""
    cue, neutro = f"MARCADORCUE{900 + n:03d}", f"MARCADORNEUTRO{900 + n:03d}"
    entrada = {"ref": f"ref-control-{n:03d}", "palabra": cue, "neutro": neutro,
               "prompt_cue": PLANTILLA.format(cue), "prompt_neutro": PLANTILLA.format(neutro),
               "estado": estado,
               "etiquetas": {**ETIQUETAS_BASE, "id": f"C{n:03d}", "rol": rol}}
    entrada.update(raiz)
    return entrada


def db_v2(palabras=(), controles=()):
    return {"_version": "relleno de prueba", "palabras": list(palabras), "controles": list(controles)}
