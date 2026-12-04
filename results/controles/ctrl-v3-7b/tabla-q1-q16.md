# Parte C de `ctrl-v3-7b`: Q1 a Q16 (plan 0.0.17, sección 6)

Verificación de solo lectura del 10 nov 2026 (Claude Code). Criterio `v3-2026-10-30` (`ea0395ce…`), plan `6bcf48ed…`. Solo números, ids, huellas y nombres de archivo. Q13 y Q14 dan los números; **el caso de la sección 8 no se decide aquí** (plan 7.2).

Scripts en `parte-c/scripts/`, salidas en `parte-c/salidas/`. Abreviaturas de fuente: `R1`/`R2` = `resultados.json` de C1/C2; `P1`/`P2` = `progreso.jsonl`; `T7` = `anclaje-ctrl-v3-7b.json`; `DM` = `decision-m.json`; `ME` = `medicion.json`; `L` = log de bloque en `wsl-2026-11-09/`.

## Validez (Q1 a Q12, con 8.1 y 8.2)

| Q | Esperado | Observado C1 (C101, C104) | Observado C2 (C102, C103) | Fuente (archivo y campo) | Veredicto |
|---|---|---|---|---|---|
| Q1 | Salida 0, 1 `fin`, `huella_cambiada` falso, `sha256_final` = `bfd0a27a…`, 0 `error` | `salida=0 eventos_fin=1 abortado=0`; 1 `fin`, 0 `error`; falso; inicial = final = `fin` = `bfd0a27a`; `seq` 0..105612 consecutivos | Igual; `seq` 0..88303 consecutivos | `L` c1/c2 (`salida`, `eventos_fin`); `R` `huella_cambiada`, `fuente.sha256`, `fuente.sha256_final`; `P` eventos `fin`, `error`, `seq` | OK |
| Q2 | 4 pares, 8 brazos; posiciones = tabla y M; descripciones = posiciones × 5; `/explain` según D4 + 2 de D2 = G | 2 pares, 4 brazos; posiciones 37, 35, 36, 37 = `T7`; partes [36,1], [35], [36], [36,1]; descripciones 185, 175, 180, 185 (725); `/explain` 11, 6, 5, 10 = **32** = `esperadas_c1` = esperadas = realizadas | 2 pares, 4 brazos; posiciones 25, 26, 35, 35; partes de una llamada; descripciones 125, 130, 175, 175 (605); `/explain` 5 × 4 = **20** = `esperadas_c2` | `R` `pares[].brazos[].v3.plan`, `muestras[].llamadas`, `v3.llamadas_explain`, `llamadas_explain_*`; `T7` `nueve`, `nulas`, `perfil`; `L` precorrida | OK |
| Q3 | `token_id` de `/explain` = `/tokenize` en todas | 743 registros (con los 18 de D2), 0 distintos; `/extract` igual; `token_ids` = `T7` en los 4 brazos | 605 registros, 0 distintos; `/extract` igual; `token_ids` = `T7` | `R` `muestras[].posiciones[].token_id`, `token_ids`, `tokens_enviados`, `integridad`; `T7` `token_ids_sha256` | OK |
| Q4 | LB y G3 con los `token_id` de 41.13; P2 con diferencia 0.0 | C101 LB 38 → 3313, G3 24 → 84232; C104 LB 41 → 650, G3 24 → 42990; iguales en los dos brazos y a P9-7B; diferencia 0.0 | C102 LB 46 → 662, G3 24 → 41887; C103 LB 44 → 264, G3 24 → 6582; ídem | `R` `pares[].resumen.p2`, `p2`; P9-7B `resultados.json` (huellas de 41.13) | OK |
| Q5 | Temperatura 1.0 en todas | 52 registros (muestras, llamadas y D2), todos 1.0 | 40 registros, todos 1.0 | `R` `muestras[].sampling`, `llamadas[].sampling`, `v3.llamada_extra_8_2.sampling` | OK |
| Q6 | `tw` y ventana = 32.8 y tabla; C102 con el signo en `tw+1` | `tw` C101 41/39, C104 42/43; ventanas de 6, sin recorte; = `T7` = P9-7B | `tw` C102 47/48, C103 46/46; = `T7` = P9-7B; C102 `tw+1` tipo `signo` en los dos brazos, no interpretable contra el nulo | `R` `brazos[].posiciones`, `v3.plan.posiciones[].tipo_token`, `resumen.v3.*.ventana`; `T7`; P9-7B | OK |
| Q6 (tabla) | Tabla del 7B = tabla del 1.5B (`f2605baa`) | 0 rutas distintas en `pares`; solo cambia `servicio` (modelo, dispositivo, capa, `d_model`) | (misma tabla) | `T7` frente a `anclaje-1.5b-main-e5d528b.json` | OK |
| Q7 | `rol` y `es_control` como en P9-7B | C101 `control_positivo`, C104 `control_nulo`, `es_control` verdadero | C102 `control_positivo`, C103 `control_nulo`, verdadero | `R` `pares[].rol`, `es_control`; P9-7B | OK |
| Q8 | 0 truncados | 0 de 743 | 0 de 605 | `R` `posiciones[].truncado`, `brazos[].truncados` | OK |
| Q8b | Rama y terminación (informativa) | 743 por la rama `etiqueta`; `termina_en_fin` falso en 743 | 605 `etiqueta`; falso en 605 | `R` `rama`, `termina_en_fin`, `brazos[].ramas` | Info |
| Q9 | Razón mse comprobada, a menos de 1e-4 de 3584 | 3584.01094 (desv. 3.05e-6) | 3583.98951 (desv. 2.93e-6) | `R` `comprobacion_razon_mse` | OK |
| Q10 | Configuración y `health` como en P9-7B; `v3-2026-10-30`, K = 5, semilla "ninguna", c = 3 | `configuracion_servicio` y `health` (35 campos, sin `probe_ms`) = P9-7B positivos y nulos = `health` del Mac; mps, 7b, bf16 ×3, los 3 IDs L20, TOL 1e-05, aceptación `null`, torch 2.11.0, lote 4, capa 20, `d_model` 3584, `mse_scale` 59.86651818838306; criterio `v3-2026-10-30`, documento `ea0395ce`, K 5, semilla `ninguna`, T 1.0, 200 tokens; umbral `respaldo` c = 3 (D ≥ 0.6, riesgo 0.0052; 120/400 nulas, 2/10 pares); decisión C, 36, 4, `4b6c98cd` con contenido = archivo; `--llamada-extra-9 C101`; `perfil_b` vacío; agrupar por `rol` | Igual; `llamada_extra_9` = `None` (bloques: C2 "sin `--llamada-extra-9`") | `R` `configuracion_servicio`, `health`, `criterio`, `umbral`, `opciones_v3`; `health-ctrl-v3-7b-…json`; P9-7B | OK |
| Q11 (8.1, 3.6) | Toda nula con activación idéntica entre brazos | C101 y C104: 6 de 6 nulas cada uno, diferencia 0.0 (piloto y recálculo propio de `l2_norm` y `token_id` en las 5 muestras de los dos brazos) | C102 y C103: 6 de 6 cada uno, ídem | `R` `v3.comprobacion_3_6`, `muestras[].posiciones[].l2_norm` | OK |
| Q12 (8.2 en M) | Las 9 idénticas en las 8 llamadas de M | 9 de 9 idénticas en las 8 llamadas; 36 posiciones repetidas, 0 distintas; `max_dif` 0.0; `token_id` = `/tokenize`; T 1.0 | (no aplica) | `ME` `llamadas[].resultados`, `comparacion_9`, `comparacion_todas`; `DM` `nueve_identicas` | OK |
| Q12 (8.2 en C101) | Llamada extra de 9 = las 9 de la corrida | cue (97.2 s) y neutro (99.2 s): las 9 iguales a las de las 5 muestras (recálculo y piloto); `validez_v3.llamada_extra_8_2` = `cumple` | Sin D2 (`no_pedida`), como fija D2 | `R` `v3.llamada_extra_8_2`, `validez_v3` | OK |
| Q12 (D4) | Toda posición repetida entre llamadas, idéntica | 4 brazos: 0 posiciones distintas (11, 6, 5 y 10 llamadas); `max_dif` 0.0; perfil válido | 4 brazos: 0 distintas; perfil válido | `R` `v3.comparacion_llamadas`, `perfil`, `validez_v3` | OK |

**Fallas de validez: 0** (C1: 0; C2: 0; M: 0).

## Q13 y Q14: números por par y detector (sin decidir el caso)

`tw`: c_cue / c_neutro de 5, D = (c_cue − c_neutro) / 5. Ventana: máximo de la diferencia en `tw` a `tw+5` y su k. Recalculados desde las listas de claves de cada descripción (solo contadas) e iguales a los del piloto.

| Par | Rol | Detector | c_cue | c_neutro | D en `tw` | D en la ventana | k | Ventana k: c_cue/c_neutro |
|---|---|---|---|---|---|---|---|---|
| C101 | positivo | estricto | 5 | 0 | +1.000 | +1.000 | 0 | 0:5/0 1:2/0 2:4/0 3:1/0 4:3/2 5:0/0 |
| C101 | positivo | amplio | 5 | 0 | +1.000 | +1.000 | 0 | 0:5/0 1:2/0 2:5/0 3:1/0 4:4/2 5:0/0 |
| C104 | nulo | estricto | 0 | 0 | 0.000 | 0.000 | 0 | todas 0/0 |
| C104 | nulo | amplio | 0 | 0 | 0.000 | 0.000 | 0 | 1:0/1, resto 0/0 |
| C102 | positivo | estricto | 5 | 0 | +1.000 | +1.000 | 0 | 0:5/0 1:1/0 2:0/0 3:1/0 4:0/0 5:0/0 |
| C102 | positivo | amplio | 5 | 0 | +1.000 | +1.000 | 0 | 0:5/0 1:2/0 2:0/0 3:2/1 4:0/0 5:0/0 |
| C103 | nulo (en revisión) | estricto | 0 | 0 | 0.000 | +0.200 | 2 | 2:1/0 4:0/1, resto 0/0 |
| C103 | nulo (en revisión) | amplio | 0 | 0 | 0.000 | +0.200 | 2 | 2:1/0 3:1/0 4:0/1, resto 0/0 (empate en k = 2 y 3; el piloto toma 2) |

Coinciden con 53.5. En C102, k = 1 es el signo (no interpretable contra el nulo, 3.1c).

## Q15: duración real frente a la estimación de M

t(n) de M: t(9) 98.03, t(18) 194.37, t(27) 290.92, t(36) 388.33 s; piso t(9) para n ≤ 9.

| Tanda | Real (`duracion_s`) | Estimada sin margen | Estimada con margen (900 s) | Real / sin margen | Real / con margen | Fuera de llamadas |
|---|---|---|---|---|---|---|
| C1 | 8101.2 s (2.25 h) | 8888.8 s | 9788.8 s | 0.911 | 0.828 | 69.9 s |
| C2 | 6616.2 s (1.84 h) | 6523.3 s | 7423.3 s | 1.014 | 0.891 | 73.0 s |
| C1 + C2 | 14717.4 s (4.09 h) | | 16312.1 s (un margen) | | 0.902 | |

Por tamaño de llamada (real frente a t(n)): n = 36, 15 llamadas, +0.2 %; n = 35, 15, −0.1 % (C1) y +0.5 % (C2); n = 25 y 26, ±0.2 %; D2 (9), 2 llamadas, +0.2 %; **n = 1, 10 llamadas de 11.1 s de media frente al piso de 98.0 s: −869 s**, que explica la diferencia de C1. Hueco entre C1 y C2: 2034 s (33.9 min).

## Q16: reportes 8.9 a 8.12 (sin decisión)

**8.9 D en la ventana:** tabla de Q13 y Q14. Solo C103 tiene D en la ventana distinto de D en `tw`: +0.200 en k = 2 con los dos detectores (1 descripción de 5 en cue, 0 en neutro).

**8.10 Perfil por posición** (comparadas desde `tw`; entradas con diferencia ≥ 3 y < 0; posiciones internas del keyword sin comparar):

| Par | Comparadas | No interpretables (k) | Estricto: dif ≥ 3 / dif < 0 | Amplio: dif ≥ 3 / dif < 0 | Sin comparar (cue, neutro) |
|---|---|---|---|---|---|
| C101 | 29 | 14, 15, 28 | 6 / 1 | 6 / 1 | 2, 0 (cue 39 y 40: 5/5 en los dos) |
| C104 | 30 | 13, 14, 29 | 0 / 0 | 0 / 1 | 0, 1 (neutro 42: 0) |
| C102 | 19 | 1, 7, 8, 18 | 2 / 1 | 2 / 1 | 0, 1 (neutro 47: estricto 1, amplio 2) |
| C103 | 28 | 13, 14, 27 | 0 / 2 | 0 / 3 | 1, 1 (45: 0 y 0) |

Detalle por k en `c2_numeros_lectura.txt`. Perfil válido en los 8 brazos.

**8.11 Supuesto (fondo):** descripciones con detección / descripciones en las posiciones nulas (6 por par, los dos brazos).

| Detector | Nulas cercanas | Nulas lejanas | Todas las nulas | Nulos (C103, C104) en `tw`, los dos brazos | Brazo neutro en `tw`, 4 pares |
|---|---|---|---|---|---|
| Estricto | 3/120 = 0.025 | 11/120 = 0.092 | 14/240 = 0.058 | 0/20 | 0/20 |
| Amplio | 3/120 = 0.025 | 17/120 = 0.142 | 20/240 = 0.083 | 0/20 | 0/20 |

Por par (estricto, todas): C101 1/60, C104 1/60, C102 12/60 (lejanas 10/30), C103 0/60. d por nula (4.1), estricto: todas 0 salvo C101 −1 y C104 +1 (una nula cada uno).

**8.12 Longitud** (mitades por número de palabras; regla: la mitad larga con al menos el doble de detecciones que la corta y al menos 3 en total):

| Ámbito | n | Palabras (mín, mediana, máx) | Estricto corta / larga | Amplio corta / larga | Regla numérica |
|---|---|---|---|---|---|
| Nulas | 240 | 90, 102, 112 | 7 / 7 | 10 / 10 | No se cumple |
| Todas las posiciones | 1330 | 84, 101, 114 | 96 / 92 | 102 / 110 | No se cumple |

El criterio no fija el ámbito de 8.12; se dan los dos.

## Conteos cruzados (paso 3) y pausas de M (paso 4)

- `/explain` en el log del servicio: 60, por posiciones 1:10 9:4 18:2 25:5 26:5 27:2 35:15 36:17 (= bloque 7). M 8 (9:2 18:2 27:2 36:2) + C1 32 (1:10 9:2 35:5 36:15) + C2 20 (25:5 26:5 35:10) = log, también repartidos por hora (log en UTC; 0 fuera de las ventanas de M, C1 y C2). G recalculada con `T7` y `DM`: 32 y 20, igual por posiciones a lo que hicieron C1 y C2.
- Pausas de M: 4 de 4 con `limpio` en `medicion.json` y `decision-m.json` y estado peor `OK` en su tramo de la vigilancia (49, 82, 143 y 170 líneas); hora de cada pausa en UTC = marca, al segundo; las 4 líneas de V (`coincide=si`) iguales a este recálculo. La vigilancia completa: 4240 líneas, todas `OK`; PID 72031 en M; `mem_gb` máx. 38.0; `libre` mín. 47; swap 323.44 MB constante.
