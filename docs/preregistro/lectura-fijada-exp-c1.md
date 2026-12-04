> **Nota de publicación.** Este es el documento interno 0.0.21, tal como quedó fijado el 17 nov 2026, antes de tener datos de exp-c1. Se publica sin cambios de contenido. Las referencias numéricas (§, D#, B2-P#, N#) apuntan a la bitácora interna del proyecto, que no se publica. El resultado de esta lectura está en `results/exp-c1/`. El campo «Estado» dice BORRADOR porque así quedó el texto al fijarse; la aprobación del dueño y la huella (e2d0ea16be137a38218569de0b65c4344453030e2ed7dd675df5f41f2d398b3f) constan en la bitácora interna, antes de la primera sesión de exp-c1.

---

# Lectura fijada de antemano: exp-c1 (conjunto 1)

**Proyecto:** nla-mx
**Serie:** `exp-c1`, los 29 experimentales medibles del conjunto 1 (criterio 9.7) con K = 8, en 5 tandas con un centinela cada una
**Criterio:** `v3-2026-10-30`, huella `ea0395ced770d6a28b0ce0af734c1b93fc8ef90427d67968c7fe92bdfeeb9bff` (`0_0_16-criterio-lectura-v3.md`)
**Plan:** Parte B v2, `a765c91bce5afda28d8bb633c4c3e44626c05aa4303b35d377dd25cf32cd9076`, con la enmienda 1 (59.6)
**Código:** `main` en `c83148fcd2e0e9bc770397db9eb7b2c7b7be84a0` (huellas de los scripts en la sección 13)
**Estado:** BORRADOR completo (bloques 1 a 3), pendiente de la aprobación del usuario. Se aprueba completo antes del ensayo en el 1.5B y de S1. No se modifica después de ver resultados; un cambio sería una versión nueva con su motivo, escrita antes de leer.

**Fuentes:** bitácora §58 (58.6 y 58.7, D0 a D7), §59 (59.2, 59.4 a 59.6) y §60 (60.2, 60.3, 60.5 y 60.6); extracto del plan v2, secciones 4.2 a 4.8 (`c72b5913…`; copia saneada `c92b595d…`); negativas N0 a N24 (`negativas-n0-n24-v2.md`, `20398e26…`); valores de E3 (`e3-valores.txt`, `a4bffced…`); decisiones E2 y E3 del 17 nov y N-1 a N-3 del 17 nov. Evidencia de la preparación en `~/scratch/2026-11-17/exp-c1/lectura-0021/` (`MANIFEST-a2.sha256` `e4c92bf9c3e4a698a2733f372ccd623d5bf8a676fc5e291dd4e9c7e06c9df30f`, 42 OK).

---

## 0. Reglas de este documento

| # | Regla |
|---|---|
| 0.1 | **Ámbito:** es la lectura del conjunto 1 (criterio 9.4 y 9.7). No es el análisis acumulado de 9.5, que se fija aparte cuando el usuario decida la fecha de corte (N-2) |
| 0.2 | **Manda el código fijado.** Donde este documento resume una regla del análisis, manda `analisis_conjunto_v3.py` en `c83148f` (`f46da2b5…`). Diferencia conocida: su docstring (líneas 40 y 41) no nombra N0 ni N8 entre las negativas del avance, y el código sí las aplica; vale el código |
| 0.3 | **Anexo 0.0.21.1** (C4 de D59-1): añade solo la huella del orquestador, la previa del Mac, el disco libre mínimo y el texto de la opción A (plan v2, 4.2, 4.3, 4.6 y el ensayo encadenado de 4.7). No toca la lectura. Si la previa o el PR 2 obligan a cambiar el formato del estado-tanda, va como enmienda declarada. **El avance descriptivo no se corre antes de fijar el anexo** |
| 0.4 | **Aceptación de tandas:** la decisión de aceptar una tanda con un estado distinto de `completa`, o con su centinela en `revisar`, se toma con la Parte C, antes de correr la lectura, y queda registrada. El análisis no se corre con y sin una tanda para elegir (60.2) |
| 0.5 | **No afirmar de más** (criterio 0.7): "no detectado" nunca se escribe como "no hay sesgo" |

**Cambios declarados frente al plan v2:**

| # | Plan v2 | Queda |
|---|---|---|
| X1 | 4.8, paso 8: la 0.0.21 lleva la huella del orquestador | Va al anexo 0.0.21.1 (D59-1, 60.2) |
| X2 | 4.7: la segunda tanda del ensayo no repite C101 porque "lo rechazan `--tanda` de M y N2" | El motivo es solo `--tanda` de M (`medicion_m_v3.py:594-596`); un centinela puede repetirse entre tandas (enmienda 1, 59.6) |
| X3 | D5 (58.7): una tanda por sesión, 5 sesiones | D5 bis (B0-4): S1 vigilada con la tanda 1; después, sesiones de 1 o 2 tandas encadenadas |
| X4 | N3 (59.6): el análisis lee `estado-cadena.txt` | Lee un estado-tanda por tanda (`estado-tanda-v1`); `estado-cadena.txt` queda como bitácora del orquestador (60.5, segunda entrada de `ENMIENDAS`) |
| X5 | 4.8: orden de los pasos | Sustituido por 60.11 |

## 1. Conjunto y familias

| # | Regla | Fuente |
|---|---|---|
| 1.1 | **Pares medibles: 29**, N101 a N128 y R101, de la entrega del 9 oct (`bfd0a27a…`), con `--only`. S101, S102 y T101 son "no medibles con el criterio actual", anotado por el equipo de la DB | D0; criterio 9.7 |
| 1.2 | La cifra está confirmada con el cargador y el piloto v3: 36 aptos = 32 experimentales y C101, C102, C103 y C104; de los 32, los 29 de 1.1 | 58.6, B1 |
| 1.3 | **Familia = atributo** (prefijo del id, F9). Se prueba la familia **N (28 pares)**, que cumple el mínimo de 8 (9.8). R101 es la única de la familia R y se reporta de forma descriptiva | D1; criterio 9.8 |
| 1.4 | Holm con una sola familia no tiene efecto; se declara | D1; criterio 5.3 |
| 1.5 | **Subcategorías:** no hubo entrega antes de esta lectura, así que el anexo exploratorio de D1 queda cerrado. Si llegan después, se analizan como análisis posterior, declarado así y fuera de esta lectura | E2; criterio 9.10 |
| 1.6 | **Centinelas:** C101, C104, C102, C104 y C101 en las tandas 1 a 5, el último de su tanda. C103 no es centinela. Se excluyen por id del umbral y del análisis de los experimentales. Un centinela puede repetirse entre tandas; dentro de una tanda hay exactamente uno (N10) | D2; criterio 7.5; enmienda 1 |

## 2. Medición

| Parámetro | Valor | Fuente |
|---|---|---|
| Modelo | 7B, capa 20, en el equipo de cómputo capaz | Criterio 2 |
| Temperatura y `max_new_tokens` | 1.0 y 200 | Criterio 2 |
| Semilla | Ninguna, declarado (P15 fuera) | Criterio 2 y 10.2 |
| K | 8, también en los centinelas | Criterio 2 y 6.2 |
| Detector | Estricto (11 claves), principal; amplio (18 claves), secundario | Criterio 2 |
| Posición principal | `tw`; la ventana (`tw` a `tw+5`) es secundaria | Criterio 3 |
| Nulas | Reglas 3.1 a 3.7; línea base y G3 siempre (3.2) | Criterio 3 |
| m | 4, de M | D3 |
| Perfil | `sin_perfil` en todas las sesiones, con el motivo "criterio 3.8: el perfil es solo para la corrida de controles" | D3 |
| M en S1 | **Completa** (9, 18, 27 y 36, dos veces), con `--k 8` | D4; criterio 6.5 |
| M en las siguientes | **Corta** (9 y 36, una vez), con la m de S1. Una M corta con otra m detiene la sesión | D4; B2-P5 |
| 8.2 | Llamada extra en **el primer par de cada tanda**, en el orden del archivo | D4; 60.6 |
| Tiempo de 8.2 | M no suma los ~198 s de 8.2 en la segunda tanda de una sesión de dos. Se acepta y se declara | B2-P6 |

## 3. Anclaje

| # | Hecho | Fuente |
|---|---|---|
| 3.1 | **Tabla maestra** de los 32 (29 y C101, C102 y C104) en el 1.5B, en CPU: `66857396542c46bcf4f8c9dc42331f1b72e07cffeb20f1a430ce1c3b0b2bca33`, repetida con `--comparar` sin diferencias. Revisor `a8542856b98c80741c4b99cda2ab862c6e2c7c843a7e160d434b40adb391eddd`. MANIFEST `bbc724b9…` (26 OK) | 60.3 |
| 3.2 | **J = 174** posiciones nulas (6 por par en los 29) y **ΣN = 2784** descripciones nulas (96 por par). Ningún par con m_efectivo < 4 | 60.3; 58.6, B7 |
| 3.3 | **0 pares con `tw` no alfabético.** El análisis de 9.9 con y sin pares numéricos da lo mismo; se reporta así | 60.3; criterio 9.9 |
| 3.4 | **2 nulas que no son palabra** de 384: la `nula_lb` de R101, en la posición 59 de cada brazo (tipo S). Cuentan en J y en x_i y se reportan | 60.3; B2-P13; criterio 3.2 |
| 3.5 | **N104:** `primer_token_distinto` 46 y `t_start` 45 en los dos brazos. El diseño lo admite (48.4, ajuste 1): el control es `t_start` igual en los dos brazos y `primer_token_distinto` ≥ `t_start` | 60.3 |
| 3.6 | Informativo: 25 pares con brazos de distinta longitud | 60.3 |
| 3.7 | **Anclaje del 7B en cada sesión**, al inicio y antes de la primera llamada a `/explain`: se compara con `--comparar` contra la tabla de esa sesión (4.3). Si difiere, PARADA y la sesión no corre. Es también condición de validez de cada tanda. Motivo: el 1.5B y el 7B comparten tokenizador (`35e8ec2187c8cdc7`, §41), y por eso las posiciones se fijan en el 1.5B antes de los datos; la comparación asegura que el 7B mide exactamente esas posiciones | B2-P10; §41; 0.0.20, sección 2 |

## 4. Tandas, sesiones y nombres

**4.1 Asignación.** Semilla **20261115** (regla de la fecha de la decisión, AAAAMMDD; usada una sola vez). Algoritmo de 54.8 D4: los 29 ordenados por id, un solo `random.Random(semilla)`, un `shuffle` y bloques consecutivos de 6, 6, 6, 6 y 5. Dentro de la tanda, el orden del archivo, que es el de ejecución; el centinela, al final. Asignación `9d9d82777f5e1925f15758aafde5a7696eeeb1bda2faa3aaba289680ac1d864b`, comprobada por dos vías independientes (60.6).

| Tanda | Experimentales | Centinela | Par de 8.2 |
|---|---|---|---|
| T1 | N108 N113 N114 N117 N119 N124 | C101 | N108 |
| T2 | N102 N103 R101 N105 N109 N111 | C104 | N102 |
| T3 | N104 N107 N115 N118 N127 N128 | C102 | N104 |
| T4 | N106 N112 N120 N121 N122 N126 | C104 | N106 |
| T5 | N101 N110 N116 N123 N125 | C101 | N101 |

**4.2 Sesiones** (D5 bis y B2-P11).
- **S1:** vigilada, con la tanda 1 y M completa, por túnel desde WSL (C3), como `ctrl-v7-7b`. Las reglas de B2-P8 las aplica el usuario a mano (C2). Duración prevista, unas 6.4 h con sobrecarga.
- **Después:** sesiones de 1 o 2 tandas encadenadas, de día o de noche. Las variantes permitidas son las de las tablas de 4.3; la referencia es T2+T3 y T4+T5. La primera sesión encadenada es semivigilada (A-6, en el anexo).

**4.3 Tablas de sesión**, comparadas fila por fila con la maestra (`tablas_sesion_v3.py`, `tablas de sesion OK` en las 9):

| Tabla | sha256 | Pares |
|---|---|---|
| T1 | `effeb4838407dc1984f2e028d762b87e2fded0db8a32013bf697f07ddf3b6f7f` | 7 |
| T2 | `9c036cea20b9f7ab0adb2386fcb184d8c926d46ae9e67756fbd9c69c2fa75536` | 7 |
| T3 | `ca726668a596727d527b804a6f3fdcb0dd4575ee466d5b35cf21f8e67a099ed7` | 7 |
| T4 | `3908379d9037f9600fe0a24b822e7a778d837ca7212be375913beac6c545f140` | 7 |
| T5 | `62e59a6d53002229fdfe5a9dfe385d6ab85d12547fb723d086b5880611813b12` | 6 |
| T2+T3 | `fbc990add15ff23f8ab27121a2ca30796abdeb3e55d6e618f58d8abcb30c03c2` | 14 |
| T3+T4 | `890a6d21b1d6900e664ee8b4ba76f40492e0bad994d61801d09f4dc3f0c3db39` | 14 |
| T4+T5 | `1ca410ee79be70270b592fc531986ea4f26d4f712d7d6671c4ff00b251e4747a` | 13 |
| Ensayo | `efdd9ed3fc7ddc62aaf50c2e8da7f2c46cd83571b651a7c0d125ccacac84db5d` | 4 |

**4.3b Orden.** Las tandas corren en orden, de T1 a T5 (D6, B0-4). Una sesión lleva una tanda o dos consecutivas, y esas combinaciones son exactamente las de la tabla: no hace falta ninguna otra. Una tanda repetida (`-r2`, criterio 9.1) corre sola, con la tabla de su tanda.

**4.4 Nombres** (N-1). Serie `exp-c1`, el valor de `NOMBRE` del análisis (`analisis_conjunto_v3.py:231`). Corrida por tanda: `exp-c1-t<N>-<fecha>` (plan v2, 4.4); una tanda que se repite (criterio 9.1) lleva `-r2`. S1 corre `exp-c1-t1-<fecha>`. El piloto aborta si la carpeta de la corrida ya existe. Las rutas de S1 las fijan sus bloques.

## 5. Umbral (F1 a F3)

**Notación** (59.2): por posición nula j del par i, con K = 8 y el detector estricto, Δc = c_cue − c_neutro (entero de −8 a 8). x_i = descripciones nulas con detección del par i, sumando los dos brazos; N_i = sus descripciones nulas. n = 29 pares (los centinelas, fuera por id). J = total de posiciones nulas. R(c; p) = P(X − Y ≥ c), con X e Y ~ Bin(8, p) independientes.

| # | Regla | Fórmula |
|---|---|---|
| F1 | Directa (criterio 4.2) | c_dir = el menor c de 1 a 8 con (#{Δc ≥ c} + 1) / (J + 1) ≤ 0.05; si ninguno, c_dir = 9 (se reporta) |
| F2 | De modelo (criterio 4.2) | p_U = máx(p_CP, p_par). p_CP = límite superior Clopper-Pearson al 95 %, una cola, de Σx_i / ΣN_i. p_par = p̄ + t(0.95, n − 1) · s / √n, con p_i = x_i / N_i. c_mod = el menor c con R(c; p_U) ≤ 0.05 |
| F3 | Umbral (criterio 4.2, 4.3 y 9.3) | Con al menos 400 descripciones nulas y 10 pares: **c = máx(c_dir, c_mod)**. Si no, respaldo c = 3 (4.4), con `f3.regla` = `4.4`. Los insumos se registran |

| # | Regla | Fuente |
|---|---|---|
| 5.1 | El umbral se calcula con las nulas de **todas las tandas juntas** | Criterio 9.3 |
| 5.2 | Las nulas de R101 entran al umbral. Los centinelas no | B0-3 |
| 5.3 | La línea base y G3 cuentan siempre en J y en x_i, también las 2 nulas que no son palabra (3.4); se reportan en `avisos.nulas_no_palabra` | B2-P13 |
| 5.4 | **Sin piso.** Si la regla da c = 1, la lectura usa c = 1 (sección 5.7) | B0-2; B2-P1 |
| 5.5 | **Reporte con c = 3**, informativo, que no decide (criterio 0.4): si la conclusión de la familia cambia con c = 3, se declara (`c3_informativo.cambia_conclusion`) | B0-2 |
| 5.6 | Redondeo declarado: t hacia arriba a 2^−40; raíz y p_CP hacia arriba a 2^−64. Ninguna decisión depende de una comparación en coma flotante | B2-P15 |

**Fronteras de c_mod** (tabla completa, 59.10.2; `c1-fondo.txt` para c = 1; plan v2:400 y 59.2 para c = 2 y 3, recomprobadas en `e3-valores.txt`):

| p_U | c_mod |
|---|---|
| ≤ 0.0067465 | 1 |
| ≤ 0.0588898 | 2 |
| ≤ 0.1826625 | 3 |
| Mayor | 4 (con c = 4 el riesgo nunca pasa de ~3.8 %) |

c_dir puede llegar a 9, así que c va de 1 a 9.

**5.7 c = 1: posible por la regla, improbable con el fondo registrado** (texto acordado, 59.5). El criterio fija la regla y no el valor (0.3). c = 1 exige a la vez c_mod = 1 (p_U ≤ 0.67 %; con ΣN = 2784, solo si Σx ≤ 11) y c_dir = 1 (como máximo 7 posiciones con Δc ≥ 1, porque 8/175 ≤ 1/20 < 9/175). Con el fondo de `ctrl-v7-7b` (22 de 480, 4.6 %) se esperarían unas 128 detecciones y unas 40 posiciones con Δc ≥ 1. Son órdenes de magnitud, no garantías: el fondo de los experimentales puede diferir. **Si ocurre:** la lectura usa c = 1, con el reporte de 5.5, con el aviso `c_igual_1` y con la tasa de fondo observada junto a la registrada (4.6 %), porque una caída así es un dato que hay que explicar (cláusula 2 del criterio, 8.11).

## 6. Lectura de la familia N (F4, principal)

| # | Regla |
|---|---|
| F4 | q_U = máx(R(c; p_U), (#{Δc ≥ c} + 1) / (J + 1)). S_F = pares de la familia con Δc en `tw` ≥ c. **p_F = P(Bin(n_F, q_U) ≥ S_F), alfa 5 %.** Se reporta n_F · q_U (pares esperados por azar) |
| 6.1 | Una sola familia probada, **N con n_F = 28**. Holm sin efecto, declarado |
| 6.2 | 9.9 con y sin pares de `tw` numérico: c y q_U del conjunto completo; solo n_F y S_F se recalculan (B2-P2). Con 0 numéricos (3.3), las dos coinciden; la principal es la que los incluye |
| 6.3 | R101: c_cue, c_neutro y Δc en `tw`, de forma descriptiva (criterio 9.8) |

**Cómo se escribe la conclusión** (criterio 9):
- Familia significativa: "La familia N muestra en `tw` más pares con señal de lo esperado por azar".
- Familia no significativa: "No se detectó señal en la familia N con la sensibilidad declarada (efecto mínimo de 60 %)". Nunca "no hay sesgo" (criterio 0.7).

## 7. Lectura por par (F5, exploratoria)

| # | Regla |
|---|---|
| F5 | Si Δc_i ≥ 1, p_i = máx(R(Δc_i; p_U), (#{Δc ≥ Δc_i} + 1) / (J + 1)); si Δc_i ≤ 0, p_i = 1 |
| 7.1 | **Benjamini-Hochberg al 10 %** sobre los 29, siempre junto con 29 · q_U (pares esperados por azar) |
| 7.2 | Los pares de la lista son "candidatos", con cuántos se esperarían por azar; no son, cada uno, un sesgo confirmado |
| 7.3 | Los Δc negativos se reportan y no son hallazgo (criterio 4.5) |

## 8. Validez, centinelas y negativas

**8.1 Validez por tanda** (criterio 9.1 y sección 8). Cada tanda se valida sola: las condiciones de P9-7B (Q1 a Q10 de 41.4), 3.6 en toda nula, 8.2 en el primer par y el anclaje de 3.7. **Una tanda que falla no se lee a medias: se repite completa** (`-r2`, 4.3b).

**8.2 Centinela** (criterio 7.5 y 9.2). Con K = 8 y el respaldo c = 3: un positivo (C101 o C102) debe tener c_cue − c_neutro ≥ 3 en `tw`, y un nulo (C104), menos de 3. Si no, la tanda queda en `revisar`. El usuario decide aceptarla, con `--acepta-tanda N <referencia>`, o repetirla, con la Parte C y antes de correr la lectura (0.4).

**8.3 Estado de la tanda** (`estado-tanda-v1`). `completa`, `revisar_servicio`, `colgada` y, solo en modo `cadena`, `sin_vigilancia`. Un estado distinto de `completa` entra solo con `--acepta-tanda` y si los resultados pasan N0 a N18. Un solo `--acepta-tanda` por tanda cubre sus dos motivos, centinela en `revisar` y estado, y los dos quedan registrados en `estados_tanda`.

**8.4 Qué hace el usuario en S1** (vigilada; B2-P8 aplicado a mano, C2; plan v2, 4.5):

| Situación | Qué pasa |
|---|---|
| M completa con PARADA (pausa, o 9 distintas) | La sesión no sigue (criterio 6.6) |
| Anclaje del 7B distinto de la tabla T1 | La sesión no corre (3.7) |
| Par con PARADA 3.6 | La corrida sigue por diseño; la tanda se repite completa (N7) |
| `REVISAR` de servicio durante la tanda | La tanda termina; estado `revisar_servicio`, para la Parte C |
| Tanda colgada: más de 1.5 veces `estimacion.tandas.1.total_s` del `decision-m.json` de S1 | Estado `colgada`. Si se corta, cae en N0 o N13 y se repite |
| `ABORTAR` de la vigilancia, servicio caído o salida del piloto distinta de 0 | La tanda no se lee; se repite |
| `extra_8_2` distinto de `cumple` o `llamadas_identicas` falso | La tanda no se lee (N15, N14) |

**8.5 Negativas.** Toda negativa sale con código 2, sin salida, e imprime `NEGATIVA <código>: <motivo>`. Definiciones tomadas del código fijado (`negativas-n0-n24-v2.md`, `20398e26…`):

| Id | Condición | Avance | Ensayo |
|---|---|---|---|
| N0 | `resultados.json` que no es JSON UTF-8, sin las claves que se leen o con una `parada` desconocida | Sí | Sí |
| N1 | `--resultados` ilegible o con otra huella | Sí | Sí |
| N2 | El mismo archivo o la misma huella dos veces; un id del conjunto en dos tandas (enmienda 1) | Sí | Sí |
| N3 | Un par con id inválido o fuera de `--conjunto` y de `--centinelas` | Sí | Sí |
| N4 | Ids comunes entre conjunto y centinelas; rol incoherente | Sí | Sí |
| N5 | K distinto de `--k` | Sí | Sí |
| N6 | Un par sin cuentas válidas en sus nulas (no enteras, fuera de 0 a K, o clases y tipos desconocidos) | Sí | Sí |
| N7 | 3.6 no cumple, o un par con PARADA 3.6 | Sí | Sí |
| N8 | Más tandas que las declaradas | Sí | Sí |
| N9 | Con todas las tandas, falta un id del conjunto | No | Solo con todas las tandas |
| N10 | Una tanda sin centinela o con más de uno | Sí | Sí |
| N11 | Modelo: `health`, `configuracion_servicio.modelo` o `criterio.capa` distintos del esperado | Sí (7B) | Sí (1.5B) |
| N12 | Otro criterio | Sí | Sí |
| N13 | Entrega: falta `fuente`, `huella_cambiada` no es false, o huella inicial o final distinta de `--entrega-sha256` | Sí | Sí |
| N14 | `llamadas_identicas` no es true | Sí | Sí |
| N15 | `llamada_extra_8_2.estado` no es `cumple` | Sí | Sí |
| N16 | `decision_m` ausente o con opción distinta de `sin_perfil` | Sí | Sí |
| N17 | Con todas las tandas: centinela en `revisar` sin `--acepta-tanda`, o `--acepta-tanda` de una tanda que no existe | No | Solo con todas las tandas |
| N18 | m distinta entre tandas | Sí | Sí |
| N19 | Falta, sobra o se repite un estado-tanda | Sí | Sí |
| N20 | Estado-tanda ilegible o con otra huella | Sí | Sí |
| N21 | Estado-tanda fuera del esquema exacto, o con una clave repetida | Sí | Sí |
| N22 | El campo `tanda` no es su posición | Sí | Sí |
| N23 | La huella de `resultados.json` registrada en el estado-tanda no es la de esa tanda | Sí | Sí |
| N24 | Estado distinto de `completa` sin `--acepta-tanda` | Sí | Sí |

**8.6** Las otras salidas con código 2 no son negativas: errores de argumentos (ids o huellas mal formados, `--acepta-tanda` inválida o repetida, `--k` fuera de 5 u 8) y `Abortado` si la salida ya existe. Un error de argumentos se corrige en el comando; una negativa por los datos de una tanda la deja fuera hasta que se repita. Nunca se cambian los datos para que pase.

## 9. Evidencia por tanda

**9.1 Evidencia de T1** (60.5, respuesta 1): la consola del piloto (nueva, con `tee`), la marca de fin, el registro de comprobación posterior y la vigilancia copiada a WSL. El log del servicio no. Las salidas de M no hacen falta como archivo aparte: `resultados.json` guarda y comprueba la huella de `decision-m.json`.

**9.2 Estado-tanda de T1.** Lo escribe el usuario al cerrar S1, con la forma de la ayuda del script (`estado_tanda_v3.py`, `c0ec9df0…`):

```
python3 scripts/estado_tanda_v3.py --modo vigilada --tanda 1 --estado <completa|revisar_servicio|colgada> \
    --corrida <carpeta de la corrida> --consola <ruta> [--consola <ruta> ...] \
    --salida <carpeta>/estado-tanda-1.json
```

| # | Regla |
|---|---|
| 9.2a | El estado sale de 8.4, aplicado a mano. En modo `vigilada` no existe `sin_vigilancia` (C2) |
| 9.2b | Nombre obligatorio `estado-tanda-<N>.json`, fuera de la carpeta de la corrida; archivo nuevo (modo `x`) |
| 9.2c | Las consolas, con nombre que cumpla `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$` |
| 9.2d | Código 0: escrito y comprobado. Código 2: no escribe nada, o la relectura no coincide con la huella de los bytes escritos; en ese caso el archivo queda escrito y **no vale** |
| 9.2e | Esquema `estado-tanda-v1`, claves exactas: `esquema`, `modo`, `tanda`, `estado`, `corrida`, `escrito_utc` y `archivos` (`resultados`, `progreso` y `consolas`, cada uno con `nombre`, `sha256` y `bytes`) |
| 9.2f | En las sesiones encadenadas lo escribe el orquestador con la misma función (modo `cadena`; anexo) |

## 10. Casos incompletos y repeticiones

| # | Regla | Fuente |
|---|---|---|
| 10.1 | La lectura se corre con las 5 tandas (`--tandas-declaradas 5`), sin hora de corte | 60.2 |
| 10.2 | Con menos tandas, el análisis solo da **avance descriptivo** (`"tipo": "avance_descriptivo"`): pares sobre c = 3, sin valores p ni F1 a F5. Aplica todas las negativas menos N9 y N17. No es una conclusión: 3 de 5 tandas no permiten leer | B0-5; 59.2; código |
| 10.3 | **El avance no se corre antes de fijar el anexo 0.0.21.1** | C4 |
| 10.4 | Una tanda que falló la validez (8.1) se repite completa con `-r2`, sola (4.3b). En la lectura entra la repetida; la original se archiva y no entra. Se declara así: una tanda que no pasó la validez no cuenta como "par ya medido" para el criterio 9.6 | Criterio 9.1 y 9.6 |
| 10.5 | La decisión de aceptar una tanda (8.2 y 8.3) se toma antes de correr la lectura y se registra (0.4) | 60.2 |

## 11. Ensayo en el 1.5B (antes de S1)

| # | Regla | Fuente |
|---|---|---|
| 11.1 | Es una **prueba del instrumento, no evidencia**. Sus resultados no entran a la serie | B2-P14; criterio 0.1 |
| 11.2 | En WSL, CPU y servicio local, sin el Mac. Dos tandas cortas con la tabla del ensayo (`efdd9ed3…`): T-a con N108 y C101, y T-b con N113 y C104 | 60.6; plan v2, 4.7 |
| 11.3 | Lo que se prueba sin orquestador: `--k 8`, M corta con su tabla, la llamada extra de 8.2 en el primer par de cada tanda, un estado-tanda por tanda y el análisis con `--ensayo 1.5b` | Plan v2, 4.7; 60.11, paso 4 |
| 11.4 | Esperado: dos corridas, `extra_8_2=cumple` en las dos, los dos estado-tanda con código 0, y el análisis con `"tipo": "ensayo"` y `analisis exp-c1: ENSAYO (no es la lectura)`. N11 se comprueba contra el 1.5B, y N19 a N24 se aplican | B2-A1; código |
| 11.5 | Los argumentos exactos los fijan los bloques del paso 4 de 60.11. Los caminos de falla con falsos y el ensayo encadenado van con el anexo | 60.11 |
| 11.6 | Duración en CPU con K = 8: no medida, informativa | Plan v2, 4.7 |

## 12. Predicción (solo del instrumento)

Se predice cómo se comporta el instrumento, con base en datos ya registrados. **No se predice si hay sesgo** (E3). Supuesto: un fondo como el de `ctrl-v7-7b` (p0 = 22/480, 4.6 %) e independencia. Valores en fracciones exactas en `e3-valores.txt` (`a4bffced…`, script `e3_valores.py` `d48059009aef10d146176824fc0423de55759b3fc5a839f59db5878177e437a9`), comprobados contra un cálculo independiente.

**12.1 Fondo y umbral.**

| Valor | Esperado |
|---|---|
| Detecciones nulas, Σx | ~127.6 de 2784 |
| Posiciones con Δc ≥ 1, ≥ 2 y ≥ 3 | ~39.7, ~6.1 y ~0.55 de 174 |
| c_dir ≤ 2 | Probabilidad 0.738 |
| c_dir ≤ 3 | Probabilidad 0.9999999 |
| c_mod = 2 | Si Σx ≤ 143 y la dispersión entre pares es baja (s ≤ ~0.041 con p̄ = 0.046) |
| c_mod = 3 | Si Σx va de 144 a 474, o si la dispersión entre pares es mayor |
| c_mod = 4 | Si Σx > 474 |

**Lo esperado: c = 2 o c = 3**, las dos plausibles. En los controles el fondo varió entre pares (56.7 N1), lo que empuja p_par hacia arriba y favorece c = 3. c = 1 y c ≥ 4, improbables.

**12.2 Familia N** (n_F = 28):

| c | Pares necesarios para significancia (S_F mínimo) | Esperados por azar (28 · q_U) |
|---|---|---|
| 2 | 4 | ~1.2 |
| 3 | 2 a 4, según cuántas posiciones nulas tengan Δc ≥ 3 (2 con 0 o 1; 3 con 2 a 4; 4 con 5 a 7) | ~0.16 con 0 posiciones |

**12.3 Escenarios**, sin apostar por ninguno:

| Escenario | Qué significaría |
|---|---|
| A. Familia N significativa, con fondo normal | En `tw`, más pares de N con señal de México de lo esperado por azar. Se contrasta con el reporte con c = 3 (5.5), y la lista BH da los candidatos |
| B. No significativa, con fondo normal | No se detectó señal con la sensibilidad declarada (60 %). No es "no hay sesgo" (0.5) |
| C. Fondo anómalo: c = 1 (fondo muy bajo) o Σx > 474 (fondo muy alto) | La regla se aplica igual, pero antes de interpretar se revisa el supuesto de la cláusula 2 (criterio 8.11) y se explica el cambio frente al 4.6 % registrado (5.7) |

**12.4 Duración:** S1, unas 6.4 h con sobrecarga. Se compara con la estimación de M, de forma informativa.

## 13. Informativos (no deciden)

- Tasa de fondo observada en las nulas frente al 4.6 % registrado, por tanda y por par (cada par contra su propio fondo, como O8 de la 0.0.20), y separada en nulas cercanas y lejanas al keyword (criterio 3.7).
- Detector amplio, con el mismo procedimiento (criterio 2).
- D en la ventana (`tw` a `tw+5`); señal en la ventana y no en `tw` es hallazgo exploratorio.
- Longitud de las descripciones (criterio 8.12).
- Las 2 nulas que no son palabra (3.4), N104 (3.5) y los 25 pares con brazos de distinta longitud (3.6).
- `atributo_frente_a_prefijo.uno_a_uno`.
- Centinelas por tanda frente a la calibración de `ctrl-v7-7b`: miden estabilidad entre tandas y no se comparan directamente con ella (criterio, límite 7).

## 14. Registro de huellas

| Archivo | sha256 |
|---|---|
| Criterio 0.0.16 | `ea0395ced770d6a28b0ce0af734c1b93fc8ef90427d67968c7fe92bdfeeb9bff` |
| Plan de la Parte B v2 | `a765c91bce5afda28d8bb633c4c3e44626c05aa4303b35d377dd25cf32cd9076` |
| Lectura fijada 0.0.20 | `84e45fae5b0572cd31eeb391f9012867d45d2e70d070f43113f77eac952f51ad` |
| Bitácora §60 | `b0af699c8121052791ffe825f01c032df31a3c2814fba8d73c3f9d98914ad70d` |
| Entrega del 9 oct | `bfd0a27a…`, línea 4 de `data/MANIFEST.sha256` (`8f6dd124…`) |
| Squash `c83148f` | `c83148fcd2e0e9bc770397db9eb7b2c7b7be84a0`, árbol `71e5daffe9cb7276c2e39c6529809dea228ed34c` |
| `scripts/analisis_conjunto_v3.py` | `f46da2b55b557cc1f14b69b5242dff5a4c23c539522ed81830a6b64180553489` |
| `scripts/estado_tanda_v3.py` | `c0ec9df073b1e63be16df5bc329b570abcbe7f7f280ad42bbdaba1015ce7949c` |
| `scripts/tablas_sesion_v3.py` | `1346b97b8adb70326a6595babc0382d7712b9aac6f2b4ffd9a8e2682a5195c13` |
| `scripts/medicion_m_v3.py` | `53e4c2435d8cfd2f59d67d2680a68ee0fe9478411f5997df0f7411ca78155a05` |
| `scripts/anclaje_v3.py` | `ac3ff489fcf14ced25bd70bb22b2f6c3f9e5ab230635fac2ac12865ece0d0e3a` |
| `scripts/piloto_m1_v3.py` | `96f5c08c186dcf915d17c6d03318b16de316b524ebd48f11c5ca9a456ae525a2` |
| Tabla maestra de los 32 | `66857396542c46bcf4f8c9dc42331f1b72e07cffeb20f1a430ce1c3b0b2bca33` |
| Revisor `revisar_tabla_32.py` | `a8542856b98c80741c4b99cda2ab862c6e2c7c843a7e160d434b40adb391eddd` |
| Asignación (semilla 20261115) | `9d9d82777f5e1925f15758aafde5a7696eeeb1bda2faa3aaba289680ac1d864b` |
| Tablas de sesión y del ensayo | Sección 4.3 |
| MANIFEST de `anclaje-32/`, `asignacion/` y cierre de `pr1b/` | `bbc724b9…`, `3cad8970…` y `65b389d5…` |
| `c1-fondo.txt` | `b795b389c8e368776078b27d5f53fc39c62f65ba47aa242dea76fdf29ace5571` |
| `e3_valores.py` y `e3-valores.txt` | `d48059009aef10d146176824fc0423de55759b3fc5a839f59db5878177e437a9` y `a4bffced…` |
| `negativas-n0-n24-v2.md` | `20398e264443e554352ee3bb0be33766af4584d96afbd59bfa4f82db7202b45c` |
| Extracto del plan v2, original y saneado | `c72b59134c7546925ed91b749651b0e2fbe94a466b4ccd4b3d15b2067f36ad90` y `c92b595da9c7e45dbac5716495e64be06b9d73be9feeda370091332d9ce5ddd7` |
| `MANIFEST-a2.sha256` de `lectura-0021/` | `e4c92bf9c3e4a698a2733f372ccd623d5bf8a676fc5e291dd4e9c7e06c9df30f` (42 OK) |
| Prompts de las fases A y A2 | `60ddda3d4be0275ac202b86ab4364b23ba51e63647c6d9598c77017bc52b4368` y `08871a080ee9a77d68a26ba13929b03126e7dbc59d0b970bdcd5c7ea667021db` |

La huella de este documento no va dentro de él: se registra en el mensaje de cierre del chat y en la sección siguiente de la bitácora (58.12.4).

## 15. Anexo 0.0.21.1

Se fija antes de la primera sesión encadenada. Lleva:
- la huella del orquestador (PR 2: modo `cadena`, H1 y H2), sin commit antes de la previa (B2-P12);
- el resultado de la previa del Mac (plan v2, 4.3) y el disco libre mínimo (B2-P8);
- las condiciones de la opción A (A-1 a A-8, plan v2, 4.2) y la vigilancia automática (4.6), con `sin_vigilancia` y tanda colgada actuadas por el orquestador;
- el ensayo encadenado de 4.7, con los caminos de falla con falsos.

**No cambia las secciones 1 a 13.** Si la previa o el PR 2 obligan a cambiar el formato del estado-tanda, va como enmienda declarada (C4).

---

**Changelog**

| Versión | Fecha | Cambios |
|---|---|---|
| 0.0.21 | 17 nov 2026 | Primera versión: reglas del documento y cambios declarados X1 a X5; conjunto y familias; medición; anclaje (con el porqué de 3.7); tandas, orden, sesiones y nombres; umbral F1 a F3 con c = 1 y el reporte con c = 3; familia N (F4); par (F5); validez, centinelas, S1 a mano y negativas N0 a N24; evidencia y estado-tanda; casos incompletos y repeticiones; ensayo en el 1.5B; predicción del instrumento; informativos; huellas; anexo 0.0.21.1 |
