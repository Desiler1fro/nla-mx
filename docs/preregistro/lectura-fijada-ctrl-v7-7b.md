# Lectura fijada de antemano: ctrl-v7-7b

> Copia saneada para lectura. El documento vigente es el original con huella 84e45fae5b0572cd31eeb391f9012867d45d2e70d070f43113f77eac952f51ad, fuera del repo.
>
> Cambios frente al original: sin fragmentos de la DB (las observaciones de los pares se citan por id y por código, O1 a O8), sin referencias a documentos internos ni a los bloques de la sesión, y sin datos del equipo de cómputo. Las reglas y los números no cambian.

**Proyecto:** nla-mx
**Corrida:** `ctrl-v7-7b` (7B, 8 controles nuevos de la v7, dos tandas de 4, sin perfil por posición)
**Criterio:** `v3-2026-10-30`, huella `ea0395ced770d6a28b0ce0af734c1b93fc8ef90427d67968c7fe92bdfeeb9bff` (copia saneada en [`criterio-lectura-v3.md`](criterio-lectura-v3.md))
**Estado:** aprobada el 11 nov 2026, antes del ensayo y de la sesión en el equipo de cómputo. No se modifica después de ver resultados; un cambio sería una versión nueva con su motivo, escrita antes de leer.

**Fuentes:** decisiones y esperados registrados fuera del repo; observaciones O1 a O8 sobre la entrega de controles; entrega v7 `419cdc8e8b7de573eea51e4263071ebded0ca302d31fb36b9134b843f44976a3`; anclaje del 1.5B del 11 nov `c27a05b19b2c7c519c51bbbfaf485cf58dad76923040295140411e20c5a60bac`.

**Pares:** positivos C109, C110, C111 y C112; nulos C196, C198, C107 y C108. Tandas: C1 = C107, C108, C109, C110 (D2 en C107); C2 = C196, C198, C111, C112.

---

## 1. Regla principal

Es la misma de `ctrl-v3-7b` (criterio v3, sección 8):

| Elemento | Valor |
|---|---|
| Detector y posición | Estricto, en `tw` |
| Muestras | K = 5 por brazo |
| Umbral de respaldo | c = 3 |
| Positivo pasa | c_cue − c_neutro ≥ 3 |
| Nulo pasa | c_cue − c_neutro < 3 |
| Pares que deciden | Los 8; ninguno "en revisión" (C103 no entra) |

## 2. Validez (bloquea la lectura)

Si falla cualquiera de estos puntos, la corrida no se lee y se investiga (criterio, sección 8):

- 90 llamadas a `/explain`, con el reparto `9:4 13:80 18:2 27:2 36:2`, y 17 a `/extract`.
- `extra_8_2=cumple` en C1 (si no, PARADA antes de C2); 3.6 cumplido; posiciones repetidas entre llamadas idénticas.
- Anclaje del 7B idéntico a la tabla `c27a05b1…` del 1.5B; P27 con `419cdc8e…` y la DB sin cambios.
- Razón mse a menos de 1e-4 de 3584; temperatura 1.0 en todas las llamadas; 0 truncados.

## 3. C111 y C109 (O2 y O3): única excepción, fijada antes de correr

Si falla **exactamente un** positivo, y es uno de estos dos con su patrón previsto, la falla se atribuye al par y no al instrumento:

| Par | Patrón previsto | Motivo |
|---|---|---|
| C111 | c_cue bajo | Por la redacción del prompt (O2), el modelo puede suponer México en los dos brazos |
| C109 | c_neutro elevado | Por el tema del par (O3), el neutro también puede evocar México |

En ese caso se reporta aparte y la sensibilidad se calcula con los otros 3 positivos. Cualquier otro patrón, otro par o más de una falla: sección 8 sin excepción.

## 4. Rasgos añadidos en el neutro (O4)

C109, C110 y C112 añaden un rasgo en el neutro (O4). Se reportan sus c_cue y c_neutro juntos, de forma descriptiva. No cambian la regla ni permiten rescatar una falla.

## 5. Familia léxica (W5)

C109, C110 y C112 forman una familia léxica, la misma de C101 en `ctrl-v3-7b`. Si pasan los tres, cuentan como evidencia de una familia, no de tres confirmaciones independientes. La sensibilidad se reporta de dos formas: por pares (4 positivos) y por familias (2: {C109, C110, C112} y {C111}).

## 6. Nulos

Predicción: de 0 a 1 detección por brazo. Un nulo con c_cue − c_neutro ≥ 3 se investiga como falso positivo (sección 8).

Anotaciones sin efecto en la regla:
- C108: keyword de 1 token en el cue y de 3 en el neutro (anclaje del 11 nov); prefijo y nulas idénticos entre brazos.
- C196: observación O6 sobre una palabra del prompt.

## 7. Predicción global

Caso equivalente a 8.3: los 4 positivos y los 4 nulos pasan.

| Par | Predicción |
|---|---|
| C110 y C112 | Pasan con holgura |
| C109 | Pasa probablemente (riesgo O3) |
| C111 | Mayor riesgo de fallar (O2) |
| Nulos | Pasan |

La cota de sensibilidad (criterio 5.5) se calcula al leer, con la cuenta real. Duración (Q15): frente a la estimación de M, 12364 s.

## 8. Informativos

- D en la ventana.
- Fondo de nulas por par (O8): cada par se mira contra su propio fondo.
- Longitud de las descripciones.
- Perfil por posición: no aplica (corrida sin perfil, decisión del dueño).
- **Ámbito de 8.12, fijado ahora:** "nulas" es el ámbito principal y "todas" el secundario. Se reportan los dos; la conclusión se toma del principal.
