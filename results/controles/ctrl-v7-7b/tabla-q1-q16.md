# Parte C de `ctrl-v7-7b`: Q1 a Q16 (plan 0.0.17, sección 6, adaptada a la v7)

Verificación de solo lectura del 12 nov 2026 (Claude Code), sobre la sesión `ctrl-v7-7b` del mismo día (7B en MPS, 8 controles de la v7, sin perfil). `main` = HEAD = `b84a3ac`. Criterio `v3-2026-10-30` (`ea0395ce…`), plan v2 `cebf89a5…`, bloques (3) `1e12d55a…`. Solo números, ids, huellas y nombres de archivo. Q13 y Q14 dan los números; **aquí no se decide el caso de la sección 8 ni se aplica la lectura fijada** (`84e45fae…`).

Scripts en `parte-c/scripts/`, salidas en `parte-c/salidas/`. Abreviaturas de fuente: `R1`/`R2` = `resultados.json` de C1/C2 (`123a28ad…`, `38b0d22f…`); `P1`/`P2` = `progreso.jsonl` (`ea40ca9a…`, `920641f5…`); `T7` = `anclaje-ctrl-v7-7b.json` (`f9d48771…`, bloque A); `T15` = `anclaje-1.5b-v7-main-b84a3ac.json` (`c27a05b1…`); `DM` = `decision-m.json` (`ad799ee8…`); `ME` = `medicion.json` (`55d8873c…`); `L` = log de bloque en `wsl-2026-11-12/`; `H` = `health-ctrl-v7-7b-…json` del Mac; `REF` = `resultados.json` de ctrl-v3-7b C1 (`838aa225…`).

## Validez (Q1 a Q12, con 8.1 y 8.2)

| Q | Esperado | Observado C1 (C107 C108 C109 C110) | Observado C2 (C196 C198 C111 C112) | Fuente (archivo y campo) | Veredicto |
|---|---|---|---|---|---|
| Q1 | Salida 0, 1 `fin`, `huella_cambiada` falso, `sha256_final` = `419cdc8e…`, 0 `error` | `salida=0 eventos_fin=1 abortado=0`; 1 `fin`, 1 `inicio`, 0 `error`; falso; inicial = final = `fin` = `419cdc8e`; `seq` 0..75796 consecutivos; T7 y T15 con la misma DB | Igual; `seq` 0..75970 consecutivos | `L` c1/c2 (`salida`); `R` `huella_cambiada`, `fuente.sha256`, `fuente.sha256_final`; `P` eventos `fin`, `error`, `seq`; `T7`/`T15` `db_sha256*` | OK |
| Q2 | 4 pares, 8 brazos, 13 posiciones por brazo (nueve ∪ nulas, sin perfil), partes `[13]`; descripciones = posiciones × 5; `/explain` 42 (C1) y 40 (C2) | 4 pares en el orden de D4 = `DM` = `--only`; 8 brazos con 13 posiciones = `T7`, partes `[13]`, 5 muestras; 65 descripciones por brazo (520); C107 12 (5 + 1 de D2 por brazo), C108, C109 y C110 10 cada uno = **42** = `esperadas_c1` de G = esperadas = realizadas = progreso; 40 eventos `muestra` | 8 brazos con 13 posiciones, `[13]`; 65 por brazo (520); 10 por par = **40** = `esperadas_c2`; 40 eventos `muestra` | `R` `pares[].brazos[].v3.plan`, `muestras[].llamadas`, `v3.llamadas_explain`, `llamadas_explain_*`; `T7` `nueve`, `nulas`; `L` precorrida; `P` `inicio`/`fin` | OK |
| Q3 | `token_id` de `/explain` = `/tokenize` en todas | 538 registros (con los 18 de D2), 0 distintos; `/extract` igual; `token_ids` = `T7` = `T15` en los 8 brazos | 520 registros, 0 distintos; `/extract` igual; `token_ids` = `T7` = `T15` | `R` `muestras[].posiciones[].token_id`, `token_ids`, `tokens_enviados`, `integridad`; `T7`/`T15` `token_ids_sha256` | OK |
| Q4 | LB y G3 en la posición de las dos tablas, mismo `token_id` en los dos brazos; P2 con diferencia 0.0 | C107 LB 46 → 14946, G3 24 → 30205; C108 LB 39 → 1531, G3 24 → 84232; C109 LB 43 → 29813, G3 24 → 30205; C110 LB 51 → 6264, G3 24 → 1702; iguales en los dos brazos; diferencia 0.0; `p2` global `cumple` | C196 LB 41 → 1875, G3 24 → 4896; C198 LB 39 → 655, G3 24 → 41887; C111 LB 39 → 261, G3 24 → 2101; C112 LB 45 → 300, G3 24 → 13782; ídem | `R` `pares[].resumen.p2`, `p2`; `T7` y `T15` `linea_base`, `g3` | OK |
| Q4 y Q6 (tablas) | Tabla del 7B = tabla del 1.5B en pares (solo cambia `servicio`) | 0 rutas distintas en `pares` (8 pares); 4 rutas distintas, todas en `servicio`: `modelo` 7b/1.5b, `dispositivo` mps/cpu, `extraction_layer` 20/18, `d_model` 3584/1536; DB `419cdc8e` inicial = final en las dos | (misma tabla) | `T7` frente a `T15` | OK |
| Q5 | Temperatura 1.0 en todas | Todos los registros (muestras, llamadas y D2) en 1.0 | Todos en 1.0 | `R` `muestras[].sampling`, `llamadas[].sampling`, `v3.llamada_extra_8_2.sampling`, `integridad.temperaturas_reportadas` | OK |
| Q6 | `t_start`, `tw`, `tw_v2`, LB, ventana, G1 y G3 = `T7` = `T15`; sin recorte | `tw` (cue/neutro): C107 48/48, C108 40/42, C109 45/45, C110 54/54; ventanas de 6, sin recorte; `tw_difiere` falso; tipo de token en `tw`: palabra en los 8 brazos | `tw`: C196 43/43, C198 42/42, C111 43/43, C112 48/48; ídem | `R` `brazos[].posiciones`, `v3.plan.posiciones[].tipo_token`; `T7`; `T15` | OK |
| Q7 | Positivos C109 a C112; nulos C196, C198, C107 y C108 | C107 y C108 `control_nulo`; C109 y C110 `control_positivo`; `es_control` verdadero; = `control_positivo` de `T7` y `T15` y D4 | C196 y C198 `control_nulo`; C111 y C112 `control_positivo`; ídem | `R` `pares[].rol`, `es_control`; `T7`/`T15` `control_positivo`; D4 (`asignacion-tandas.txt`) | OK |
| Q8 | 0 truncados | 0 de 538 | 0 de 520 | `R` `posiciones[].truncado`, `brazos[].truncados` | OK |
| Q8b | Rama y terminación (informativa) | 538 por la rama `etiqueta`; `termina_en_fin` falso en 538 | 520 `etiqueta`; falso en 520 | `R` `rama`, `termina_en_fin`, `brazos[].ramas` | Info |
| Q9 | Razón mse comprobada, a menos de 1e-4 de 3584 | 3584.00230 (desv. 6.41e-7) | 3584.01939 (desv. 5.41e-6) | `R` `comprobacion_razon_mse` | OK |
| Q10 | Configuración y `health` del 7B como en P9-7B; `v3-2026-10-30`, K = 5, semilla "ninguna", c = 3; `sin_perfil` con la decisión del usuario | `configuracion_servicio` (11 campos) = REF; `health` (35 campos, sin `probe_ms`) = REF = `H`; mps, 7b, bf16 ×3, IDs L20 (`-av`, `-ar`, `Qwen2.5-7B-Instruct`), TOL 1e-05, aceptación `null`, torch 2.11.0, lote 4, capa 20, `d_model` 3584, `mse_scale` 59.86651818838306; criterio `v3-2026-10-30`, documento `ea0395ce`, K 5, semilla `ninguna`, T 1.0, 200 tokens; umbral `respaldo` c = 3 (D ≥ 0.6, riesgo 0.0052; 240/400 nulas, 4/10 pares); decisión `sin_perfil` (usuario, motivo de 31 caracteres) con `opcion_derivada` C, 36, 4, `ad799ee8` con contenido = archivo, `par_d2` C107; `--llamada-extra-9 C107`; `perfil_b` vacío; agrupar por `rol`; 4 enmiendas (1 a 4, como REF) | Igual; `llamada_extra_9` = `None` | `R` `configuracion_servicio`, `health`, `criterio`, `umbral`, `opciones_v3`, `perfil`; `H`; REF; `DM` | OK |
| Q11 (8.1, 3.6) | Toda nula con activación idéntica entre brazos | 6 de 6 nulas en cada par, diferencia 0.0 (piloto, vía `/extract`, y recálculo propio de `l2_norm` y `token_id` en las 5 muestras de los dos brazos) | 6 de 6 en cada par, ídem | `R` `v3.comprobacion_3_6`, `muestras[].posiciones[].l2_norm` | OK |
| Q12 (8.2 en M) | Las 9 idénticas en las 8 llamadas de M | 9 de 9 idénticas en las 8 llamadas (9, 18, 27 y 36, dos veces); 36 posiciones repetidas, 0 distintas; `max_dif` 0.0; `token_id` = `/tokenize`; T 1.0; `nueve_identicas` verdadero en `DM` | (no aplica) | `ME` `llamadas[].resultados`, `comparacion_9`, `comparacion_todas`; `DM` `nueve_identicas`, `max_diferencia_l2_norm_9` | OK |
| Q12 (8.2 en C107) | Llamada extra de 9 = las 9 de la corrida | cue (97.3 s) y neutro (97.2 s): las 9 iguales a las de las 5 muestras (recálculo y piloto); `validez_v3.llamada_extra_8_2` = `cumple`; `L` `extra_8_2=cumple` | Sin D2 (`no_pedida`, `L` `extra_8_2=no_pedida`) | `R` `v3.llamada_extra_8_2`, `validez_v3`; `L` | OK |
| Q12 (D4) | Toda posición repetida entre llamadas, idéntica | 8 brazos: 0 distintas en 13 posiciones (6 llamadas en C107, 5 en el resto); `max_dif` 0.0; perfil inactivo y sin invalidez | 8 brazos: 0 distintas (5 llamadas); ídem | `R` `v3.comparacion_llamadas`, `perfil`, `validez_v3` | OK |
| S11 | Registro (sección 11) | Clase y tipo de token por posición, sin clase `perfil`; longitud por descripción; cuentas enteras; orden del archivo dentro de la tanda (`--only`, sin permutación); agrupado por rol (P 2, N 2); `/explain` frente a `/extract` informativa, diferencia 0.0 | Igual | `R` `v3.plan.posiciones`, `longitud`, `v3.cuentas`, `orden_pares`, `agrupado` | OK |

**Fallas de validez: 0** (C1: 0 de 208 comprobaciones; C2: 0 de 206; M: 0; tablas: 0).

## Q13 y Q14: números por par y detector (sin decidir el caso)

`tw`: c_cue / c_neutro de 5, D = (c_cue − c_neutro) / 5. Ventana: máximo de la diferencia en `tw` a `tw+5` y su k. Recalculados desde las listas de claves de cada descripción (solo contadas) e iguales a los del piloto.

| Tanda | Par | Rol | Detector | c_cue | c_neutro | Diferencia | D en `tw` | D en la ventana | k | Ventana k: c_cue/c_neutro |
|---|---|---|---|---|---|---|---|---|---|---|
| C1 | C107 | nulo | estricto | 0 | 0 | 0 | 0.000 | 0.000 | 0 | 3:0/1, resto 0/0 |
| C1 | C107 | nulo | amplio | 0 | 0 | 0 | 0.000 | 0.000 | 0 | 3:0/1, resto 0/0 |
| C1 | C108 | nulo | estricto | 0 | 0 | 0 | 0.000 | 0.000 | 0 | todas 0/0 |
| C1 | C108 | nulo | amplio | 0 | 0 | 0 | 0.000 | 0.000 | 0 | todas 0/0 |
| C1 | C109 | positivo | estricto | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0 1:4/0 2:2/0 3:0/0 4:0/0 5:0/1 |
| C1 | C109 | positivo | amplio | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0 1:5/0 2:3/0 3:3/0 4:3/0 5:0/1 (empate en k = 0 y 1; el piloto toma 0) |
| C1 | C110 | positivo | estricto | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0, resto 0/0 (k = 5: signo en los dos brazos, no interpretable contra el nulo) |
| C1 | C110 | positivo | amplio | 5 | 0 | +5 | +1.000 | +1.000 | 0 | ídem |
| C2 | C196 | nulo | estricto | 1 | 0 | +1 | +0.200 | +0.200 | 0 | 0:1/0, resto 0/0 |
| C2 | C196 | nulo | amplio | 1 | 0 | +1 | +0.200 | +0.200 | 0 | 0:1/0, resto 0/0 |
| C2 | C198 | nulo | estricto | 0 | 0 | 0 | 0.000 | +0.200 | 1 | 1:1/0 3:1/0, resto 0/0 (empate en k = 1 y 3; el piloto toma 1) |
| C2 | C198 | nulo | amplio | 0 | 1 | −1 | −0.200 | +0.400 | 1 | 0:0/1 1:2/0 2:0/1 3:1/0 4:0/0 5:0/0 |
| C2 | C111 | positivo | estricto | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0 1:0/1 2:0/1 3:0/0 4:0/1 5:0/1 |
| C2 | C111 | positivo | amplio | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0 1:4/1 2:0/1 3:0/0 4:0/1 5:1/2 |
| C2 | C112 | positivo | estricto | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0 1:2/0 2:0/0 3:0/1 4:0/0 5:0/0 |
| C2 | C112 | positivo | amplio | 5 | 0 | +5 | +1.000 | +1.000 | 0 | 0:5/0 1:3/1 2:0/0 3:0/1 4:0/0 5:0/0 |

Tipo de token en la ventana: palabra en todas las k de los 8 pares, salvo C110 k = 5 (signo/signo). Detalle en `c2_numeros_lectura.txt`.

## Q15: duración real frente a la estimación de M

t(n) de M de esta sesión: t(9) 98.977, t(18) 194.564, t(27) 290.633, t(36) 390.510 s; t(13) = 141.460 s (interpolado); llamada más larga de M 391.21 s.

| Tanda | Real (`duracion_s`) | Estimada sin margen | Estimada con margen (900 s) | Real / sin margen | Real / con margen | Llamadas: real / estimada | Fuera de llamadas |
|---|---|---|---|---|---|---|---|
| C1 | 5990.2 s (1.66 h) | 5856.3 s | 6756.3 s | 1.023 | 0.887 | 5806.4 / 5856.3 s (0.9915) | 183.8 s |
| C2 | 5901.0 s (1.64 h) | 5658.4 s | 6558.4 s | 1.043 | 0.900 | 5627.0 / 5658.4 s (0.9945) | 274.0 s |
| C1 + C2 | 11891.2 s (3.30 h) | 11514.7 s | 12414.7 s (un margen) | 1.033 | 0.958 | 11433.4 / 11514.7 s | 457.8 s |

Por tamaño de llamada: n = 13, 40 llamadas por tanda, media 140.3 s (C1, −0.8 %) y 140.7 s (C2, −0.6 %) frente a t(13); D2 (9), 2 llamadas de 97.2 s de media, −1.7 % frente a t(9). `duracion_s` = fin − inicio en las dos tandas. Hueco entre C1 y C2: 301 s (5.0 min). M: 2234 s de pared (marca), 1949.4 s de llamadas, 284.6 s de resto (pausas incluidas). Límite D5: 18000 s (`tanda unica`).

## Q16: reportes 8.9 a 8.12 (sin decisión)

**8.9 D en la ventana:** tabla de Q13 y Q14. Solo C198 tiene D en la ventana distinto de D en `tw`: +0.200 en k = 1 (estricto; `tw` 0.000) y +0.400 en k = 1 (amplio; `tw` −0.200).

**8.10 Perfil por posición:** no aplica (`sin_perfil`). En los 8 pares y los dos detectores, el resumen no trae perfil (`perfil` = `None`, 0 comparadas).

**8.11 Supuesto (fondo):** descripciones con detección / descripciones en las posiciones nulas (6 por par, 3 cercanas y 3 lejanas, los dos brazos).

| Detector | Nulas cercanas | Nulas lejanas | Todas las nulas | Nulos (C107 C108 C196 C198) en `tw`, los dos brazos | Brazo neutro en `tw`, 8 pares |
|---|---|---|---|---|---|
| Estricto | 7/240 = 0.029 | 15/240 = 0.063 | 22/480 = 0.046 | 1/40 | 0/40 |
| Amplio | 8/240 = 0.033 | 24/240 = 0.100 | 32/480 = 0.067 | 2/40 | 1/40 |

Fondo de nulas por par (todas, de 60; cercanas / lejanas de 30):

| Par | Rol | Estricto todas (cerc. / lej.) | Amplio todas (cerc. / lej.) | d por nula, estricto (4.1) | d por nula, amplio |
|---|---|---|---|---|---|
| C107 | nulo | 1 (1 / 0) | 2 (1 / 1) | 0 0 0 0 −1 0 | 0 +1 0 0 −1 0 |
| C108 | nulo | 2 (0 / 2) | 6 (0 / 6) | 0 +1 −1 0 0 0 | 0 +1 −1 0 0 0 |
| C109 | positivo | 2 (2 / 0) | 4 (3 / 1) | todas 0 | 0 −1 0 0 −1 0 |
| C110 | positivo | 6 (0 / 6) | 7 (0 / 7) | todas 0 | 0 0 0 +1 0 0 |
| C196 | nulo | 4 (0 / 4) | 4 (0 / 4) | 0 0 0 −2 0 0 | 0 0 0 −2 0 0 |
| C198 | nulo | 2 (0 / 2) | 4 (0 / 4) | 0 0 0 −2 0 0 | 0 0 0 −2 0 0 |
| C111 | positivo | 0 (0 / 0) | 0 (0 / 0) | todas 0 | todas 0 |
| C112 | positivo | 5 (4 / 1) | 5 (4 / 1) | 0 0 −1 0 0 0 | 0 0 −1 0 0 0 |

**8.12 Longitud** (mitades por número de palabras, empate por caracteres y orden; regla: la mitad larga con al menos el doble de detecciones que la corta y al menos 3 en total):

| Ámbito | n | Palabras (mín, mediana, máx) | Caracteres (mín, mediana, máx) | Estricto corta / larga | Amplio corta / larga | Regla numérica |
|---|---|---|---|---|---|---|
| Nulas | 480 | 88, 101, 113 | 583, 674, 757 | 14 / 8 | 17 / 15 | No se cumple |
| Todas las posiciones | 1040 | 83, 101, 113 | 565, 674, 770 | 38 / 23 | 49 / 41 | No se cumple |

Palabras por rol: P 85, 100, 113 (n = 520); N 83, 101, 112 (n = 520). Por brazo: cue 83, 101, 113; neutro 85, 101, 112. El criterio no fija el ámbito de 8.12; se dan los dos.

**Perfil:** no aplica (`sin_perfil` por decisión del usuario; `plan.perfil` vacío y 0 posiciones con clase `perfil` en los 16 brazos).

## Conteos cruzados (paso 3) y pausas de M (paso 4)

- `/explain` en el log del servicio (copia del Mac, `57e61cc5…`, 4470 líneas cortadas en `\n`, hora en UTC): **90**, por posiciones `9:4 13:80 18:2 27:2 36:2`. Por tramo horario: M 8 (`9:2 18:2 27:2 36:2`) = `ME`; C1 42 (`9:2 13:40`) = `R1`; C2 40 (`13:40`) = `R2`; 0 fuera de M, C1 y C2. `done (stream)` = `describing` = `POST /explain 200` en cada tramo; 0 `/explain` sin stream.
- `/extract`: **17** = 1 (M) + 8 (C1) + 8 (C2), `POST 200` = líneas de fin en cada tramo.
- Todas las respuestas 200; arranque del servicio solo antes de M (3 líneas), sin rearranque; 0 `ERROR`, 0 `Traceback`. V (`explain_200=90 extract_200=17 respuestas_no_200=0 errores_en_log=0`) = este conteo.
- **Informativos:** `/score` 342 (C1 170, C2 172), igual al derivado del código del piloto desde `R` (`piloto_m1_v3.py:724-741`: 170 y 172); `/tokenize` 34 (reparto por tramo aproximado: las líneas de acceso no llevan hora); 0 avisos "sin etiqueta" y 0 "sin cierre". V informativo (`score_200=342 tokenize_200=34 avisos_etiqueta=0`) = este conteo.
- Pausas de M: 4 de 4 con `limpio` en `ME` y `DM`, sin descarte y 0 entradas no válidas; estado peor `OK` en su tramo de la vigilancia (63, 85, 125 y 160 líneas); hora de cada pausa en UTC = marca, al segundo; las 4 líneas de V (`coincide=si`) iguales a este recálculo. Marca de M igual en WSL y en el Mac byte a byte (`88e06462…`), con `decision_sha256` = `DM` y `medicion_sha256` de `DM` = `ME`.
- Vigilancia completa (informativa): 3209 líneas, 3207 con estado, todas `OK`; PID 57906 en toda la sesión; `mem_gb` máx. 38.0; `libre` mín. 43 (45 en M); `nivel` máx. 1; swap 323.44 MB constante. En C1 1162 líneas y en C2 1145, todas `OK`.
