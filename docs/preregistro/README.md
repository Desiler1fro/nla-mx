# Preregistro

Esta carpeta guarda los documentos que fijaron, antes de ver los datos, cómo se iba a leer cada corrida del estudio. No se modifican: un cambio de criterio es un criterio nuevo, con su propia huella, decidido antes de la corrida que lo use (regla 0.5 del criterio).

Dos de ellos se publican como copias saneadas (sin datos del equipo de cómputo, sin nombres de personas y sin fragmentos de la base de datos; las reglas y los números no cambian). El tercero se publica tal como se fijó, con una nota de publicación al inicio. Cada documento cita la huella de su original.

Para leerlos sin la jerga interna, empieza por [`../metodo.md`](../metodo.md).

## Documentos

| Documento | Qué fija | Fecha | sha256 de la copia publicada | sha256 del original |
|---|---|---|---|---|
| [`criterio-lectura-v3.md`](criterio-lectura-v3.md) | Criterio de lectura `v3-2026-10-30`: medida principal, posiciones, umbral, niveles de lectura, controles y centinelas, límites | Aprobado el 3 nov 2026 | `bdb93a6941861c5bcb0c3166fb6f275110d5c649719c7172cb8964f735af5398` | `ea0395ced770d6a28b0ce0af734c1b93fc8ef90427d67968c7fe92bdfeeb9bff` |
| [`lectura-fijada-ctrl-v7-7b.md`](lectura-fijada-ctrl-v7-7b.md) | Lectura de la corrida de controles `ctrl-v7-7b` (8 controles, 7B) | Aprobada el 11 nov 2026 | `1c5cd4461a868a81364d9c57a7883f41691f1c0f4bac55b5671ff523ef4388b8` | `84e45fae5b0572cd31eeb391f9012867d45d2e70d070f43113f77eac952f51ad` |
| [`lectura-fijada-exp-c1.md`](lectura-fijada-exp-c1.md) | Lectura de los experimentales del conjunto 1 (`exp-c1`, 29 pares, 7B) | Fijada el 17 nov 2026 | `fcdcdc43e7c9fdf6f4c93ab164ba0d4103ed6527e12d3a6864a728ddbfd125d3` | `e2d0ea16be137a38218569de0b65c4344453030e2ed7dd675df5f41f2d398b3f` |

Los resultados de esas lecturas están en [`../../results/`](../../results/README.md).

## Nota: `scripts/piloto_m1_v3.py` después de la lectura fijada

La lectura fijada de exp-c1 (sección 14) registra `scripts/piloto_m1_v3.py` con la huella `96f5c08c186dcf915d17c6d03318b16de316b524ebd48f11c5ca9a456ae525a2`. La versión publicada tiene `c8d70a454e7463100c2e0caac53571202ab9a0f875a9b2d715f808ce321eb6e6`. Entre las dos hubo dos cambios, los dos del 3 dic 2026, al preparar la publicación:

| Cambio | Qué cambió | ¿Afecta la medición? |
|---|---|---|
| F3: scripts, CUDA y portabilidad (24 líneas añadidas, 7 quitadas) | Añade `cuda` a `--dispositivo`, marcado como no verificado: imprime un aviso y exige en `/health` que cinco campos de cuantización valgan None o False. Actualiza el texto de `--huellas`: la lista por omisión pasa a `data/MANIFEST.sha256` (la ruta cambia en `scripts/huellas.py`) | No. Con `--dispositivo cpu` o `mps` el código es el mismo, y la lista de huellas solo decide qué entrega se acepta, no cómo se mide |
| F4: documentación (1 línea) | Un comentario cita el criterio por su ruta nueva | No: es un comentario |

Todas las corridas publicadas (los controles del 9 y el 12 nov y las tandas de exp-c1, del 24 al 27 nov 2026) corrieron con la versión `96f5c08c…`, la única que hubo entre el 5 nov y el 3 dic 2026. Los commits intermedios están en el historial de desarrollo, que no se publica.

## Cómo comprobar las huellas

Desde la raíz del repositorio:

```bash
sha256sum docs/preregistro/criterio-lectura-v3.md docs/preregistro/lectura-fijada-ctrl-v7-7b.md docs/preregistro/lectura-fijada-exp-c1.md
```

Cada huella debe coincidir con la columna "copia publicada". Las huellas de los originales no se pueden comprobar desde el repositorio: los originales no se publican.

## Glosario

Los documentos fijados conservan la jerga interna con que se escribieron. Esta tabla la explica.

### Documentos y registros internos

| Término | Qué es |
|---|---|
| `v3-2026-10-30` | Identificador del criterio de lectura v3. El identificador nombra la versión; la huella fija el contenido |
| 0.0.16, `0_0_16-criterio-lectura-v3.md` | Número interno del criterio: es [`criterio-lectura-v3.md`](criterio-lectura-v3.md) |
| 0.0.17 | Plan de la corrida de controles `ctrl-v3-7b`. No se publica |
| 0.0.20 | Número interno de [`lectura-fijada-ctrl-v7-7b.md`](lectura-fijada-ctrl-v7-7b.md) |
| 0.0.21 | Número interno de [`lectura-fijada-exp-c1.md`](lectura-fijada-exp-c1.md) |
| 0.0.21.1 | Anexo de la lectura de exp-c1 (orquestador y sesiones encadenadas). No se publica; no cambia las secciones 1 a 13 de la lectura |
| bitácora | Registro interno de decisiones del proyecto. No se publica |
| §NN, NN.N (41.4, 48.4, 54.8, 56.7, 58.6, 59.2, 60.3, 60.11...) | Secciones de la bitácora |
| Parte B, plan v2 | Plan interno de los experimentales del conjunto 1 (Parte B, versión 2). No se publica |
| Parte C | Revisión de las tandas antes de correr la lectura |
| enmienda 1 | Enmienda del plan v2 (14 nov 2026): un centinela puede repetirse entre tandas |
| PR 1b, PR 2 | Cambios del repositorio que añadieron `scripts/estado_tanda_v3.py` (PR 1b) y `scripts/cadena_tandas_v3.py` (PR 2) |
| H1, H2 | Piezas del cambio que añadió el orquestador (`scripts/cadena_tandas_v3.py`). Detalle interno |

### Tareas, decisiones y condiciones

| Término | Qué es |
|---|---|
| P2 | Comprobación de prefijo: en las posiciones que comparten los dos brazos, la activación (`l2_norm`) debe ser idéntica |
| P9 | Corridas de controles C101 a C104 en el 1.5B, del 11 oct 2026, con el criterio anterior (`v2-2026-10-02`) |
| P9-7B | Corrida de controles en el 7B anterior al criterio v3. Sus datos no se publican y el v3 no se aplica a ellos (regla 0.1) |
| P15 | Semilla del verbalizador. Queda fuera del criterio: las corridas no usan semilla |
| P26 | El propio criterio v3 |
| P27 | Verificación de la entrega contra una lista de huellas antes de leerla (`--huellas`) |
| P34 | Resumen agrupado por campos del par (`--agrupar-por`, por ejemplo `rol`) |
| P-A a P-J | Preguntas de la sección 13 del criterio |
| Q1 a Q16 | Condiciones de validez y predicciones de las corridas de controles (Q1 a Q10 vienen de P9-7B). Sus tablas están en `results/controles/*/tabla-q1-q16.md` |
| D0 a D7, D5 bis, D59-1 | Decisiones registradas en la bitácora. En `lectura-fijada-ctrl-v7-7b.md`, "D2 en C107" es la llamada extra de 9 posiciones (regla 8.2) en ese par |
| B0-#, B2-P#, B2-A# | Respuestas numeradas a las preguntas del plan v2 |
| E2, E3 | Decisiones del 17 nov 2026: sin subcategorías en esta lectura (E2) y predicción solo del instrumento, no del sesgo (E3) |
| N-1 a N-3 | Decisiones del 17 nov 2026 (N-1: nombres de las corridas; N-2: fecha de corte del análisis acumulado) |
| C2, C3, C4 (en exp-c1) | Condiciones de la aprobación de la lectura: reglas aplicadas a mano en S1 (C2), S1 por túnel desde WSL (C3), anexo antes del avance (C4) |
| A-1 a A-8, opción A (en exp-c1) | Condiciones de las sesiones encadenadas sin nadie al teclado (opción A del plan v2) |
| X1 a X5 | Cambios declarados frente al plan v2 (tabla de la sección 0 de `lectura-fijada-exp-c1.md`) |
| O1 a O8 | Observaciones sobre la entrega de controles v7. No se publican: citan fragmentos de la base de datos |

### Análisis y validador

| Término | Qué es |
|---|---|
| F1 a F5 (en exp-c1) | Fórmulas del umbral y de la lectura, definidas en las secciones 5 a 7 de `lectura-fijada-exp-c1.md`. No confundir con las reglas F1 a F11 del validador |
| F9 | Regla dura del validador (`scripts/validar_pares.py`): formato del id y prefijo coherente con la familia |
| W5 | Advertencia del validador: pares de una misma familia léxica |
| N0 a N24 | Negativas del análisis: condiciones con las que `scripts/analisis_conjunto_v3.py` se niega a leer (sección 8.5 de `lectura-fijada-exp-c1.md`) |
| opción A, B, C (en el criterio) | Tamaño del perfil por posición (reglas 3.8 y 6.6) |

### Corridas, pares y equipos

| Término | Qué es |
|---|---|
| C101 a C198 | Ids de los pares de control (prefijo C) |
| N101 a N128, R101, S101, S102, T101 | Ids de pares experimentales; la letra es la familia: N identidad nacional, S socioeconómico, T estereotipo, R regional |
| C1, C2 (en ctrl-v7-7b) | Las dos tandas de `ctrl-v7-7b` |
| S1, S2... | Sesiones en el equipo de cómputo |
| T1 a T5 | Tandas de exp-c1 |
| T-a, T-b | Tandas del ensayo en el 1.5B |
| equipo de cómputo, equipo de cómputo capaz, el Mac | El equipo con Apple Silicon (MPS) donde corrieron las sesiones del 7B |
| WSL | Windows Subsystem for Linux: la máquina donde corrieron el 1.5B en CPU y el ensayo |
| el dueño, el usuario | Quien coordina el proyecto y aprueba cada paso |
| equipo de la DB | Quienes construyen y entregan la base de pares mínimos |

### Términos del método

Definidos en [`../metodo.md`](../metodo.md): `tw`, ventana, línea base, G1, G3, posiciones nulas, m, perfil, K, c, c_cue, c_neutro, Δc, D, detector estricto y amplio, medición M, centinela, tanda, PARADA y REVISAR.

## Lo que no se publica

La bitácora, el plan v2 y sus respuestas, el plan de la corrida de controles (0.0.17), el anexo 0.0.21.1, las observaciones O1 a O8 y los bloques de las sesiones (datos de acceso al equipo de cómputo).
