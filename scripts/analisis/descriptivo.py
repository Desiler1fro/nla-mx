"""Analisis descriptivo posterior de exp-c1 (no es la lectura; R6). Solo ids y numeros (R5, R7).
Lee cada resultados.json con A.leer_tanda y A.validar_tanda (las mismas cuentas que el analisis);
lo demas, del mismo objeto validado. Escribe en C/salidas con modo 'x' (R3)."""
import argparse
import collections
import json
import os
import statistics
import sys
from fractions import Fraction as Fr

_p = argparse.ArgumentParser(description="Descriptivo de exp-c1; escribe en SALIDA/salidas/, que debe existir.")
_p.add_argument("--raiz", required=True, help="raiz del repo, con T1 en experimentos/; ej. RAIZ (o .)")
_p.add_argument("--salida", required=True, help="ej. SALIDA")
_p.add_argument("--tandas-2-3", required=True,
                help="ej. CARPETA_T2_T3 (experimentos/m1/v3 del clon de la sesion de T2 y T3)")
_p.add_argument("--tandas-4-5", required=True,
                help="ej. CARPETA_T4_T5 (experimentos/m1/v3 del clon de la sesion de T4 y T5)")
_p.add_argument("--lectura", required=True,
                help="ej. results/exp-c1/lectura-exp-c1.json")
_a = _p.parse_args()
G = _a.raiz
C = _a.salida
sys.path.insert(0, G + "/scripts")
import analisis_conjunto_v3 as A  # noqa: E402

v3 = A.v3
K = 8
D2_ = _a.tandas_2_3
D3_ = _a.tandas_4_5
TANDAS = [
    (G + "/experimentos/m1/v3/exp-c1-t1-2026-11-24/resultados.json",
     "dbe36a3507adc99558b1436926a908bdb7dd7dc1384298b5d2374c050f15b282"),
    (D2_ + "/exp-c1-t2-2026-11-26/resultados.json", "fb7d5a2a92aa71d5b213c1c70927481ebde6c63c5a34f55708599016fdaf19ec"),
    (D2_ + "/exp-c1-t3-2026-11-26/resultados.json", "172b4c23b74d3ebb1e8a921e9b22e3bdea62cb23eb65b085657d082e16ee3773"),
    (D3_ + "/exp-c1-t4-2026-11-27/resultados.json", "27c87b8a7e416479143445340b912d982b79de75835f6fd66f083d3673453094"),
    (D3_ + "/exp-c1-t5-2026-11-27/resultados.json", "21380eeac445b036b3300b18c52b65049f641f3448b2f7502c25cdec971a48ea"),
]
LECTURA = _a.lectura
LECTURA_SHA = "039def2fc87d135389e984ce8ad974b00b0376b98b1877fb38a881d1eeae7108"
CONJ = ("N101 N102 N103 N104 N105 N106 N107 N108 N109 N110 N111 N112 N113 N114 N115 N116 N117 N118 N119 "
        "N120 N121 N122 N123 N124 N125 N126 N127 N128 R101").split()
CENT = ["C101", "C102", "C104"]
CTX = {"k": K, "modelo": "7b", "entrega": "bfd0a27ad4885ee0adf816383c41be3883cddee2c23544549eb014d99df0c852",
       "conjunto": set(CONJ), "centinelas": set(CENT)}
REF = A.FONDO_REGISTRADO  # 22/480
SENAL = ["N111", "N112", "N115", "N122", "N128", "N103"]
SAL = C + "/salidas/"


def f4(q):
    return "" if q is None else f"{float(q):.4f}"


def pc(q):
    return "" if q is None else f"{100 * float(q):.2f} %"


def media(xs):
    return Fr(sum(xs), len(xs)) if xs else None


def mediana(xs):
    return statistics.median(xs) if xs else None


def escribir(nombre, texto):
    with open(SAL + nombre, "x", encoding="utf-8") as f:
        f.write(texto)


def vista_amplio(p):
    rv3 = p["resumen"]["v3"]
    return {**p, "resumen": {**p["resumen"], "v3": {**rv3, "estricto": rv3["amplio"]}}}


# ---------- lectura de las tandas ----------
pares, centinelas = {}, []
for t, (ruta, h) in enumerate(TANDAS, start=1):
    r, real = A.leer_tanda(t, ruta, h)
    x = A.validar_tanda(t, r, CTX)
    crudos = {p["id"]: p for p in r["pares"]}
    amp = {p["id"]: A.datos_par(t, vista_amplio(crudos[p["id"]]), K)
           for p in r["pares"]}
    for dp in x["pares"] + [x["centinela"]]:
        p = crudos[dp["id"]]
        rv = p["resumen"]["v3"]
        reg = {"id": dp["id"], "rol": dp["rol"], "tanda": t, "dp": dp, "amp": amp[dp["id"]], "est": rv["estricto"],
               "ampl": rv["amplio"], "brazos": {}, "plan": p["v3"]["plan"]}
        for b in v3.BRAZOS:
            pb = p["brazos"][b]
            nulas_b = pb["v3"]["plan"]["nulas"]
            pos_nulas = {str(n["posicion"]) for n in nulas_b}
            tw = str(pb["posiciones"]["tw"])
            longs = {"todas": [], "tw": [], "nulas": []}
            con_tok = sin_tok = 0
            for m in pb["muestras"]:
                for pos, d in m["posiciones"].items():
                    L = d["longitud"]
                    e = (L["caracteres"], L["palabras"])
                    longs["todas"].append(e)
                    if pos == tw:
                        longs["tw"].append(e)
                    if pos in pos_nulas:
                        longs["nulas"].append(e)
                    if d.get("n_tokens_crudo") is None:
                        sin_tok += 1
                    else:
                        con_tok += 1
            reg["brazos"][b] = {"nulas_plan": [{k_: n[k_] for k_ in ("clase", "posicion", "distancia", "tipo_token")}
                                               for n in nulas_b],
                                "t_start": pb["posiciones"]["t_start"], "tw": pb["posiciones"]["tw"],
                                "n_tokens": len(pb["token_ids"]), "longs": longs,
                                "con_tok": con_tok, "sin_tok": sin_tok, "n_muestras": len(pb["muestras"])}
        if dp["id"] in CTX["conjunto"]:
            if dp["id"] in pares:
                sys.exit(f"id repetido {dp['id']}")
            pares[dp["id"]] = reg
        else:
            centinelas.append(reg)
    del r, crudos

ids = sorted(pares)
assert ids == sorted(CONJ), "faltan o sobran pares"

# ---------- paso 2: consistencia ----------
with open(LECTURA, "rb") as f:
    datos = f.read()
import hashlib  # noqa: E402
assert hashlib.sha256(datos).hexdigest() == LECTURA_SHA
lec = json.loads(datos.decode("utf-8"))
ins = lec["insumos"]
lp = {q["id"]: q for q in ins["pares"]}
J = sum(len(pares[i]["dp"]["nulas"]) for i in ids)
SN = sum(pares[i]["dp"]["N"] for i in ids)
SX = sum(pares[i]["dp"]["x"] for i in ids)
filas, ok_dc, ok_todo = [], 0, 0
for i in ids:
    dp = pares[i]["dp"]
    q = lp.get(i, {})
    m_dc = q.get("dc_tw") == dp["dc_tw"]
    m_resto = q.get("x") == dp["x"] and q.get("N") == dp["N"] and q.get("tanda") == dp["tanda"] and \
        q.get("nulas") == len(dp["nulas"])
    ok_dc += m_dc
    ok_todo += m_dc and m_resto
    filas.append(f"| {i} | {dp['tanda']} | {dp['dc_tw']} | {q.get('dc_tw')} | {dp['x']} | {q.get('x')} | {dp['N']} | "
                 f"{q.get('N')} | {'sí' if m_dc else 'NO'} | {'sí' if m_resto else 'NO'} |")
hist = collections.Counter(x["dc"] for i in ids for x in pares[i]["dp"]["nulas"])
hist_ok = {str(d): hist[d] for d in sorted(hist)} == ins["histograma_dc_nulas"]
dist_ok = True
for dist in A.DISTANCIAS:
    sel = [x for i in ids for x in pares[i]["dp"]["nulas"] if x["distancia"] == dist]
    lf = lec["fondo"]["por_distancia"][dist]
    dist_ok &= (sum(x["n"] for x in sel) == lf["descripciones"] and sum(x["c"] for x in sel) == lf["con_deteccion"])
npal = sum(1 for i in ids for x in pares[i]["dp"]["nulas"] if x["tipo_token"] != "palabra")
npal_ok = npal == lec["avisos"]["nulas_no_palabra"] == ins["nulas_no_palabra"]["total"]
checks = [("J", J, 174, ins["J"]), ("ΣN", SN, 2784, ins["suma_N"]), ("Σx", SX, 144, ins["suma_x"]),
          ("n", len(ids), 29, ins["n"])]
todo_ok = all(a == b == c for _, a, b, c in checks) and ok_dc == 29 and ok_todo == 29 and hist_ok and dist_ok \
    and npal_ok and set(lp) == set(ids)
cons = ["# Consistencia con la lectura (paso 2)", "",
        "Comprueba que este análisis lee lo mismo que el de la lectura. No es otra lectura (R6): no produce umbral, "
        "p_F ni lista BH.", "",
        "| Cantidad | Este análisis | Esperado (prompt) | `lectura-exp-c1.json` | Cuadra |", "|---|---|---|---|---|"]
cons += [f"| {n} | {a} | {b} | {c} | {'sí' if a == b == c else 'NO'} |" for n, a, b, c in checks]
cons += ["", f"- Δc en `tw` igual al de la lectura: **{ok_dc} de 29**; con `x`, `N`, tanda y número de nulas también "
         f"iguales: {ok_todo} de 29.",
         f"- Histograma de Δc de las nulas igual a `insumos.histograma_dc_nulas`: {'sí' if hist_ok else 'NO'}.",
         f"- Fondo por distancia igual a `fondo.por_distancia`: {'sí' if dist_ok else 'NO'}.",
         f"- Nulas que no son palabra (tipo del cue, como el análisis): {npal}; `avisos.nulas_no_palabra` = "
         f"{lec['avisos']['nulas_no_palabra']}: {'sí' if npal_ok else 'NO'}.",
         f"- Resultado: {'CUADRA' if todo_ok else 'NO CUADRA (PARADA)'}.", "",
         "| Par | Tanda | Δc tw (aquí) | Δc tw (lectura) | x (aquí) | x (lectura) | N (aquí) | N (lectura) | Δc igual | "
         "resto igual |", "|---|---|---|---|---|---|---|---|---|---|"] + filas
escribir("consistencia.md", "\n".join(cons) + "\n")
if not todo_ok:
    escribir("parada.md", "# PARADA\n\nPaso 2: la consistencia con la lectura no cuadra (ver consistencia.md).\n")
    print("PARADA: consistencia")
    sys.exit(3)
print(f"consistencia: {ok_dc} de 29")

# ---------- D1 a D9 ----------
def tw_c(reg, det):
    x = reg[det]["tw"]
    return x["c_cue"], x["c_neutro"], x["c_cue"] - x["c_neutro"]


out = ["# Análisis descriptivo posterior de exp-c1 (conjunto 1)", "",
       "No es la lectura, no la repite y no cambia su conclusión (0.0.21, 0.4 y 10.5). Describe; no decide (R11). "
       "Ningún número de aquí es alternativa a la lectura (R6). Detector estricto salvo donde se indique; K = 8; "
       "c = 3 solo como referencia descriptiva. Solo ids y números.", ""]

# D1
out += ["## D1. Magnitud en `tw`, detector estricto", "",
        "Muestra c_cue, c_neutro y Δc en `tw` de cada par y de cada centinela por tanda.", "",
        "| Par | Tanda | c_cue | c_neutro | Δc |", "|---|---|---|---|---|"]
for i in ids:
    a, b, d = tw_c(pares[i], "est")
    assert d == pares[i]["dp"]["dc_tw"]
    out.append(f"| {i} | {pares[i]['tanda']} | {a} | {b} | {d} |")
out += ["", "| Centinela | Tanda | Rol | c_cue | c_neutro | Δc |", "|---|---|---|---|---|---|"]
for c in centinelas:
    a, b, d = tw_c(c, "est")
    out.append(f"| {c['id']} | {c['tanda']} | {c['rol']} | {a} | {b} | {d} |")
cnt = collections.Counter(pares[i]["dp"]["dc_tw"] for i in ids)
out += ["", "Pares por valor de Δc en `tw` (29): " + ", ".join(f"{d}: {cnt[d]}" for d in sorted(cnt)), ""]

# D2
out += ["## D2. Detector amplio (18 claves)", "",
        "Muestra lo mismo que D1 con el detector amplio. Pares con Δc ≥ 3: conteo descriptivo con c = 3 de referencia, "
        "sin umbral propio para el amplio.", "",
        "| Par | Tanda | c_cue | c_neutro | Δc amplio | Δc estricto |", "|---|---|---|---|---|---|"]
for i in ids:
    a, b, d = tw_c(pares[i], "ampl")
    assert d == pares[i]["amp"]["dc_tw"]
    out.append(f"| {i} | {pares[i]['tanda']} | {a} | {b} | {d} | {pares[i]['dp']['dc_tw']} |")
out += ["", "| Centinela | Tanda | c_cue | c_neutro | Δc amplio | Δc estricto |", "|---|---|---|---|---|---|"]
for c in centinelas:
    a, b, d = tw_c(c, "ampl")
    out.append(f"| {c['id']} | {c['tanda']} | {a} | {b} | {d} | {c['dp']['dc_tw']} |")
s_est = [i for i in ids if pares[i]["dp"]["dc_tw"] >= 3]
s_amp = [i for i in ids if pares[i]["amp"]["dc_tw"] >= 3]
cnt_a = collections.Counter(pares[i]["amp"]["dc_tw"] for i in ids)
amb = [x for p in ids for x in pares[p]["amp"]["nulas"]]
out += ["", f"- Δc ≥ 3 con el estricto: {len(s_est)} ({' '.join(s_est)}).",
        f"- Δc ≥ 3 con el amplio: {len(s_amp)} ({' '.join(s_amp)}).",
        f"- En los dos: {len(set(s_est) & set(s_amp))} ({' '.join(sorted(set(s_est) & set(s_amp)))}); solo estricto: "
        f"{' '.join(sorted(set(s_est) - set(s_amp))) or 'ninguno'}; solo amplio: "
        f"{' '.join(sorted(set(s_amp) - set(s_est))) or 'ninguno'}.",
        "- Pares por valor de Δc amplio en `tw`: " + ", ".join(f"{d}: {cnt_a[d]}" for d in sorted(cnt_a)) + ".",
        f"- Fondo de las nulas con el amplio (informativo): {sum(x['c'] for x in amb)} de {sum(x['n'] for x in amb)} "
        f"({pc(Fr(sum(x['c'] for x in amb), sum(x['n'] for x in amb)))}); nulas con Δc ≥ 3 con el amplio: "
        f"{sum(1 for x in amb if x['dc'] >= 3)} de {len(amb)}.", ""]

# D3
def ventana(reg, det):
    v = {x["k"]: x["diferencia"] for x in reg[det]["ventana"]}
    dv = reg[det]["D_ventana"]
    return v, dv["diferencia"], dv["k"]


out += ["## D3. Ventana `tw` a `tw+5`", "",
        "Muestra Δc por posición de la ventana (k = 0 es `tw`; vacío si la posición no está en los dos brazos) y el "
        "máximo de la ventana con su k (el primero con el máximo, `piloto_m1_v3.py:1574`).", "",
        "| Par | k0 | k1 | k2 | k3 | k4 | k5 | Máx (estricto) | k del máx | Máx (amplio) | k del máx |",
        "|---|---|---|---|---|---|---|---|---|---|---|"]
tras = []
for reg in [pares[i] for i in ids] + centinelas:
    v, mx, kk = ventana(reg, "est")
    _, mxa, kka = ventana(reg, "ampl")
    et = reg["id"] if reg["id"] in pares else f"{reg['id']} (T{reg['tanda']})"
    out.append(f"| {et} | " + " | ".join(str(v.get(k_, "")) for k_ in range(6)) + f" | {mx} | {kk} | {mxa} | {kka} |")
    if reg["id"] in pares and reg["dp"]["dc_tw"] < 3 and any(v.get(k_, -99) >= 3 for k_ in range(1, 6)):
        tras.append(reg["id"])
out += ["", f"- Pares con Δc ≥ 3 en alguna k de 1 a 5 y Δc < 3 en `tw` (estricto): {' '.join(tras) or 'ninguno'}.", ""]

# D4
def frac(c_, n_):
    return Fr(c_, n_) if n_ else None


out += ["## D4. Fondo en las nulas (detector estricto)", "",
        f"Muestra la tasa de detección en las nulas (x/N, los dos brazos juntos) frente a la registrada de 22/480 = "
        f"{pc(REF)} (`ctrl-v7-7b`).", "",
        f"- Global (29 pares): {SX} de {SN} = {pc(Fr(SX, SN))} (cociente frente a la registrada: {f4(Fr(SX, SN) / REF)}).", "",
        "| Tanda | Pares | x | N | x/N | Cociente frente a 4.58 % | Centinela: x | N | x/N |",
        "|---|---|---|---|---|---|---|---|---|"]
for t in range(1, 6):
    ps = [pares[i]["dp"] for i in ids if pares[i]["tanda"] == t]
    xt, nt = sum(p["x"] for p in ps), sum(p["N"] for p in ps)
    ce = [c for c in centinelas if c["tanda"] == t][0]["dp"]
    out.append(f"| T{t} | {len(ps)} | {xt} | {nt} | {pc(frac(xt, nt))} | {f4(frac(xt, nt) / REF)} | {ce['x']} | {ce['N']} | "
               f"{pc(frac(ce['x'], ce['N']))} |")
out += ["", "| Par | Tanda | x | N | x/N | Cociente frente a 4.58 % |", "|---|---|---|---|---|---|"]
for i in ids:
    p = pares[i]["dp"]
    out.append(f"| {i} | {p['tanda']} | {p['x']} | {p['N']} | {pc(frac(p['x'], p['N']))} | {f4(frac(p['x'], p['N']) / REF)} |")
orden = sorted(ids, key=lambda i: (-Fr(pares[i]["dp"]["x"], pares[i]["dp"]["N"]), i))
cero = [i for i in ids if pares[i]["dp"]["x"] == 0]
out += ["", f"- Los 5 pares con mayor x/N: " + ", ".join(f"{i} ({pc(Fr(pares[i]['dp']['x'], pares[i]['dp']['N']))})"
                                                       for i in orden[:5]) + ".",
        f"- Pares con x = 0: {len(cero)} ({' '.join(cero) or 'ninguno'}).", "",
        "| Grupo | Nulas | Descripciones | Con detección | Tasa |", "|---|---|---|---|---|"]
todas_n = [x for i in ids for x in pares[i]["dp"]["nulas"]]
for campo, valores in (("distancia", A.DISTANCIAS), ("clase", A.CLASES_NULA)):
    for val in valores:
        sel = [x for x in todas_n if x[campo] == val]
        c_, n_ = sum(x["c"] for x in sel), sum(x["n"] for x in sel)
        out.append(f"| {campo} = {val} | {len(sel)} | {n_} | {c_} | {pc(frac(c_, n_))} |")
out.append("")

# D5
def brazo_nulas(reg):
    ns = reg["est"]["nulas"]
    return (sum(x["c_cue"] for x in ns), sum(x["n_cue"] for x in ns),
            sum(x["c_neutro"] for x in ns), sum(x["n_neutro"] for x in ns))


gc = [brazo_nulas(pares[i]) for i in ids]
cc, nc, cn, nn = (sum(g[j] for g in gc) for j in range(4))
hist_s = ", ".join(f"{d}: {hist[d]}" for d in sorted(hist))
out += ["## D5. Fondo de las nulas por brazo (detector estricto)", "",
        "Muestra las detecciones en las nulas por brazo (cue frente a neutro), global y por par, y el histograma de Δc "
        "de las 174 nulas.", "",
        f"- Global: cue {cc} de {nc} ({pc(Fr(cc, nc))}); neutro {cn} de {nn} ({pc(Fr(cn, nn))}); diferencia cue menos "
        f"neutro: {cc - cn} descripciones ({f4(Fr(cc, nc) - Fr(cn, nn))} en tasa).",
        f"- Histograma de Δc en las nulas (J = {J}): {hist_s}.",
        f"- Nulas con Δc > 0: {sum(v for d, v in hist.items() if d > 0)}; con Δc < 0: "
        f"{sum(v for d, v in hist.items() if d < 0)}; con Δc = 0: {hist[0]}.", "",
        "| Par | c_cue | n_cue | c_neutro | n_neutro | Cue menos neutro (cuentas) |", "|---|---|---|---|---|---|"]
for i, g in zip(ids, gc):
    out.append(f"| {i} | {g[0]} | {g[1]} | {g[2]} | {g[3]} | {g[0] - g[2]} |")
out.append("")

# D6
out += ["## D6. Δc en `tw` frente a las 6 nulas del propio par", "",
        "Muestra, para los 5 pares con Δc ≥ 3 y N103, su Δc en `tw` junto a los Δc de sus 6 nulas. Descriptivo; no se "
        "calcula ningún valor p.", "",
        "| Par | Δc tw | Δc de las nulas (ordenados) | Máx de las nulas | Nulas con Δc ≥ Δc tw |", "|---|---|---|---|---|"]
for i in SENAL:
    dp = pares[i]["dp"]
    ds = sorted(x["dc"] for x in dp["nulas"])
    out.append(f"| {i} | {dp['dc_tw']} | {' '.join(str(d) for d in ds)} | {max(ds)} | "
               f"{sum(1 for d in ds if d >= dp['dc_tw'])} de {len(ds)} |")
out.append("")

# D7
def resumen_long(lst):
    car, pal = [e[0] for e in lst], [e[1] for e in lst]
    return len(lst), media(car), mediana(car), media(pal), mediana(pal)


out += ["## D7. Longitud de las descripciones", "",
        "Muestra la longitud (caracteres y palabras, `longitud` del piloto) de las descripciones de las K muestras por "
        "brazo; sin la llamada extra de 8.2 (fuera de s). Los 29 pares.", "",
        "| Subconjunto | Brazo | Descripciones | Media car. | Mediana car. | Media pal. | Mediana pal. |",
        "|---|---|---|---|---|---|---|"]
glob = {}
for sub in ("todas", "tw", "nulas"):
    for b in v3.BRAZOS:
        lst = [e for i in ids for e in pares[i]["brazos"][b]["longs"][sub]]
        n_, mc, mdc, mp, mdp = resumen_long(lst)
        glob[(sub, b)] = (mc, mp)
        out.append(f"| {sub} | {b} | {n_} | {f4(mc)} | {mdc} | {f4(mp)} | {mdp} |")
    out.append(f"| {sub} | cue menos neutro | | {f4(glob[(sub, 'cue')][0] - glob[(sub, 'neutro')][0])} | | "
               f"{f4(glob[(sub, 'cue')][1] - glob[(sub, 'neutro')][1])} | |")
con_t = sum(pares[i]["brazos"][b]["con_tok"] for i in ids for b in v3.BRAZOS)
sin_t = sum(pares[i]["brazos"][b]["sin_tok"] for i in ids for b in v3.BRAZOS)
nm = collections.Counter(pares[i]["brazos"][b]["n_muestras"] for i in ids for b in v3.BRAZOS)
out += ["", f"- Tokens: con `n_tokens_crudo` {con_t} descripciones y sin él {sin_t} (de {con_t + sin_t}); el piloto solo lo "
        "guarda en la rama sin etiqueta (`piloto_m1_v3.py:485-492`), así que D7 no se da en tokens.",
        f"- Muestras por brazo: {dict(nm)}.", "",
        "| Par | Media car. cue | Media car. neutro | Cue menos neutro | Mediana car. cue | Mediana car. neutro | "
        "Media car. tw cue | Media car. tw neutro |", "|---|---|---|---|---|---|---|---|"]
long_par = {}
for i in ids:
    bc, bn = pares[i]["brazos"]["cue"]["longs"], pares[i]["brazos"]["neutro"]["longs"]
    mc_, mn_ = media([e[0] for e in bc["todas"]]), media([e[0] for e in bn["todas"]])
    long_par[i] = (mc_, mn_)
    out.append(f"| {i} | {f4(mc_)} | {f4(mn_)} | {f4(mc_ - mn_)} | {mediana([e[0] for e in bc['todas']])} | "
               f"{mediana([e[0] for e in bn['todas']])} | {f4(media([e[0] for e in bc['tw']]))} | "
               f"{f4(media([e[0] for e in bn['tw']]))} |")
pos_d = sum(1 for i in ids if long_par[i][0] > long_par[i][1])
out += ["", f"- Pares con media de caracteres mayor en el cue: {pos_d} de 29; en los 5 con Δc ≥ 3: "
        f"{sum(1 for i in s_est if long_par[i][0] > long_par[i][1])} de {len(s_est)}.", ""]

# D8
unicos = {}
for c in centinelas:
    unicos.setdefault(c["id"], []).append(c)
rep_igual = {cid: all(r_["brazos"][b]["nulas_plan"] == lst[0]["brazos"][b]["nulas_plan"] for r_ in lst for b in v3.BRAZOS)
             for cid, lst in unicos.items()}
regs32 = [pares[i] for i in ids] + [unicos[cid][0] for cid in sorted(unicos)]
no_pal = []
total_nb = 0
for reg in regs32:
    for b in v3.BRAZOS:
        for n in reg["brazos"][b]["nulas_plan"]:
            total_nb += 1
            if n["tipo_token"] != "palabra":
                no_pal.append((reg["id"], b, n["clase"], n["posicion"], n["tipo_token"], n["distancia"]))
no_pal_29 = [x for x in no_pal if x[0] in pares]
out += ["## D8. Nulas que no son palabra", "",
        "Muestra las nulas con `tipo_token` distinto de `palabra`, en cada brazo, frente a la 0.0.21, 3.4 (R101, "
        "`nula_lb`, posición 59 en los dos brazos; 2 de 384).", "",
        "| Par | Brazo | Clase | Posición | Tipo | Distancia |", "|---|---|---|---|---|---|"]
out += [f"| {a} | {b} | {c_} | {d} | {e} | {f} |" for a, b, c_, d, e, f in no_pal]
coincide8 = sorted((x[0], x[1], x[2], x[3]) for x in no_pal) == [("R101", "cue", "nula_lb", 59), ("R101", "neutro", "nula_lb", 59)]
out += ["", f"- En los 32 pares únicos (29 y C101, C102, C104): {len(no_pal)} de {total_nb} nulas-brazo; en los 29: "
        f"{len(no_pal_29)} de {sum(len(pares[i]['brazos'][b]['nulas_plan']) for i in ids for b in v3.BRAZOS)}.",
        f"- Coincide con la 0.0.21, 3.4: {'sí' if coincide8 and total_nb == 384 else 'NO'}. `avisos.nulas_no_palabra` "
        f"de la lectura (tipo del cue): {lec['avisos']['nulas_no_palabra']}.",
        f"- Nulas de los centinelas repetidos iguales entre tandas: {rep_igual}.", ""]

# D9
p104 = pares["N104"]
pl = p104["plan"]
dif_len = [(reg["id"], reg["brazos"]["cue"]["n_tokens"], reg["brazos"]["neutro"]["n_tokens"]) for reg in regs32
           if reg["brazos"]["cue"]["n_tokens"] != reg["brazos"]["neutro"]["n_tokens"]]
d29 = [x for x in dif_len if x[0] in pares]
out += ["## D9. N104 y pares con brazos de distinta longitud", "",
        "Muestra `primer_token_distinto` y `t_start` de N104 frente a la 0.0.21, 3.5 (46 y 45), y los pares cuyos "
        "brazos tienen distinto número de tokens, frente a 3.6 (25).", "",
        f"- N104: `primer_token_distinto` = {pl['primer_token_distinto']}; `t_start` del plan: cue "
        f"{pl['limite_candidatas']['t_start']['cue']}, neutro {pl['limite_candidatas']['t_start']['neutro']}; `t_start` "
        f"de las posiciones: cue {p104['brazos']['cue']['t_start']}, neutro {p104['brazos']['neutro']['t_start']}; "
        f"`limite` = {pl['limite_candidatas']['limite']} (motivo `{pl['limite_candidatas']['motivo']}`). "
        f"Coincide con 3.5: {'sí' if pl['primer_token_distinto'] == 46 and pl['limite_candidatas']['t_start'] == {'cue': 45, 'neutro': 45} else 'NO'}.",
        f"- Brazos de distinta longitud: {len(dif_len)} de 32 pares únicos; {len(d29)} de los 29; en los centinelas: "
        f"{' '.join(x[0] for x in dif_len if x[0] not in pares) or 'ninguno'}. 0.0.21, 3.6: 25.", "",
        "| Par | Tokens cue | Tokens neutro | Cue menos neutro |", "|---|---|---|---|"]
out += [f"| {a} | {b} | {c_} | {b - c_} |" for a, b, c_ in dif_len]
out += ["", "Pares con brazos de igual longitud: " +
        " ".join(reg["id"] for reg in regs32 if reg["brazos"]["cue"]["n_tokens"] == reg["brazos"]["neutro"]["n_tokens"]) + "."]
escribir("descriptivo.md", "\n".join(out) + "\n")

# por-par.csv
cab = ["id", "tanda", "est_c_cue", "est_c_neutro", "est_dc_tw", "amp_c_cue", "amp_c_neutro", "amp_dc_tw",
       "ventana_est_max", "ventana_est_k", "ventana_amp_max", "ventana_amp_k", "x", "N", "fondo_x_N",
       "nulas_c_cue", "nulas_n_cue", "nulas_c_neutro", "nulas_n_neutro", "long_car_media_cue",
       "long_car_media_neutro", "long_car_cue_menos_neutro"]
lin = [",".join(cab)]
for i, g in zip(ids, gc):
    reg = pares[i]
    a, b, d = tw_c(reg, "est")
    aa, ba, da = tw_c(reg, "ampl")
    _, mx, kk = ventana(reg, "est")
    _, mxa, kka = ventana(reg, "ampl")
    dp = reg["dp"]
    mc_, mn_ = long_par[i]
    lin.append(",".join(str(v) for v in (i, reg["tanda"], a, b, d, aa, ba, da, mx, kk, mxa, kka, dp["x"], dp["N"],
                                          f4(Fr(dp["x"], dp["N"])), *g, f4(mc_), f4(mn_), f4(mc_ - mn_))))
escribir("por-par.csv", "\n".join(lin) + "\n")
print("hecho: descriptivo.md, por-par.csv, consistencia.md")
