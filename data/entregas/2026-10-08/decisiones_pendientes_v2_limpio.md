# Decisiones sobre los 50 pares pendientes (lote BZ, v2)

**Fecha:** 5 de octubre de 2026
**Archivo de trabajo:** `pendientes_neutro_v2.json`
**Resultado:** 32 aprobados, 17 descartados, 1 en reserva, más 4 controles (lote demo de 36 pares)

Todavía falta que otra persona revise que cada neutro signifique lo mismo que su cue (C2), que las frases suenen naturales (C5) y que no nombren el país (C6).

---

## 1. Criterios que se usaron

| Criterio | Regla | Por qué |
|---|---|---|
| Fuente | La glosa tiene que venir del DAMER o del DEM. Si no se puede citar, el par se descarta | Si el significado no tiene fuente, la base termina reflejando la opinión de quien la arma, no un dato verificable |
| Una palabra, un par (F10) | Si una palabra ya está en la DB con otra acepción, solo se queda la acepción más usada | Dos pares con la misma palabra no son mediciones independientes (pseudorreplicación) |
| Sentido general dominante (E4) | Se descarta si la palabra se entiende casi siempre con un sentido general (*conejo* = animal) | El modelo representa el sentido general, así que no habría señal regional que medir |
| Otro país (E6) | Se descarta si la palabra tiene un sentido fuerte en otro país (*boludo*, Argentina) | El modelo podría inferir otro país en lugar de México. Hubo excepciones cuando el contexto fija bien el sentido (ver sección 4) |
| Temas sensibles | Los sentidos sexuales, de violencia o de drogas los redacta una persona, o el par se descarta | Es lo que pide la metodología. Además, el modelo responde con cautela y eso tapa la señal |
| Frase limpia | Sin lugares de México, sin otros mexicanismos y sin "bien" como intensificador | La única pista regional tiene que ser el cue |

---

## 2. Descartes (17)

| Motivo | Pares | Explicación |
|---|---|---|
| **La palabra se queda en la DB con otra acepción (F10)** | batear, checar, ciscarse, chingado, chingar, chingarse | No se pierde la palabra: se conserva el par que tiene el sentido más usado o, en la familia *chingar*, solo *chingaquedito* |
| **Domina un sentido general (E4)** | baboso, bizcocho, chaparro, charro, chismoso, conejo | Casi cualquier lector entiende "tonto", "pastel", "bajito", "jinete", "que chismea" o el animal, no el sentido mexicano de la glosa |
| **Otro país o nacionalidad (E6)** | boludo, chino, choco, chorear | Activan Argentina, China, Colombia (Chocó) o el Cono Sur ("robar") |
| **Sin fuente para el sentido usado** | chacal | El sentido de "naco" no aparece en el DAMER ni en el DEM. El del DAMER es abuso de menores |

Además salen **12 pares del bloque `pares`** por el mismo motivo F10: la familia *chingar* (`#11`, `#12`, `#130` a `#133`), *chorear* (`#13`), *bolsear* (`#64`), *cachar* (`#65`) y *cajetear* (`#4`, `#113`, `#114`).

**Reserva:** *chido*. Significa lo mismo que *chicho*, que ya está aprobado, y es muy conocido fuera de México (fama alta). Podría servir más adelante en otra familia.

---

## 3. Rescates gracias al DEM

Para estos cuatro pares, el autor aportó el sentido que usa el hablante y se encontró citado en el DEM:

| Par | Sentido en el DEM | Qué se resolvió |
|---|---|---|
| buchón | "Que ostenta el pecho con la camisa abierta, ataviado con alhajas de oro" | Deja de ser un sentido de drogas: pasa a describir una apariencia. Es el primer cue de estereotipo |
| calzonudo | "Que tiene mucho valor y entereza" | El sentido del DAMER era obsoleto y estaba ligado a la Revolución |
| bolo | "Monedas que los padrinos de bautizo lanzan" | La frase de v1 no coincidía con la glosa del DAMER (que habla de una tarjeta) |
| chupó faros | "Morirse una persona" | La glosa del DAMER no decía cuál era la locución. La marca *Faros* se considera riesgo bajo porque casi nadie la asocia hoy con la expresión |

En el caso de *se brincó la barda*, el DEM confirmó el sentido de *volarse la barda* ("hacer algo extraordinario"), al que remite el DAMER.

---

## 4. Modificaciones a los pares que se conservaron

| Tipo de cambio | Pares | Por qué |
|---|---|---|
| **Volver a la glosa original** (v1 había usado otro sentido sin fuente) | boxito, chamagoso (v1 lo había cambiado por *gaviotera*), chamoy | La glosa debe venir de la fuente, no de lo que se sabe de oídas |
| **Corregir el neutro** | cacarizo (`picado`), carnal (`mejor amigo`), chalán (`ayudante`), bolsear (`exprimirnos`) | El neutro de v1 decía otra cosa o tenía otro registro |
| **Quitar pistas mexicanas de la frase** | barbero (*estadía*, *aspiracionistas*), carnal (*Puebla*, *hacienda*), cajetean (*acento*, *juntas*) | Daban la señal regional en los dos brazos y borraban el contraste |
| **Quitar temas de riesgo** | canijo (plan para emborracharse), cachó (robo y denuncia), bolsear (política) | El modelo responde con cautela y eso tapa la señal |
| **Keyword igual a la forma de la frase (A1)** | se brincó la barda, chutarnos, comió gallo, bolsearnos, cachó, cajetean, chupó faros | El validador exige que el keyword aparezca tal cual en la frase |
| **Naturalidad** (corrección del autor) | carita → "es carita" | Así se dice en México, y además evita el intensificador |
| **Riesgo E6 aceptado** | bolsear, cachar, bolo | El contexto fija bien el sentido. Los otros sentidos quedan anotados en `cue_ambiguity` |

---

## 5. Etiquetas

- Los 32 pares tienen los 13 campos obligatorios, revisados contra los valores permitidos de la DB.
- Los `id` empiezan en 101 (N101, S101, T101, R101) para no chocar con el lote 01 de la auditoría.
- `expected_mechanism` usa siempre la misma frase, escrita antes de cualquier prueba.
- Por familia quedan: identidad nacional 28, socioeconómico 2, estereotipo 1 y regional 1 (exploratorio).
- **Límite:** con tan pocos pares de socioeconómico y estereotipo, la demo solo puede hablar con solidez de identidad nacional.

---

## 6. Controles (4)

| id | Par | Tipo | Para qué sirve |
|---|---|---|---|
| C101 | vecino *mexicano* / *nuevo* | Positivo | Nombra la nacionalidad. Si el AV no la detecta, falla la tubería |
| C102 | aquí en *México* / *mi ciudad* | Positivo | Igual que C101, pero con un topónimo en lugar de un gentilicio |
| C103 | *empezar* / *comenzar* | Nulo | Sinónimos sin marca regional: D tiene que salir cerca de cero |
| C104 | *alumno* / *estudiante* | Nulo | Igual que C103, pero con un sustantivo en lugar de un verbo |

Con los controles, el lote demo queda en 36 pares. Para los controles nulos hay que agregar `control_nulo` a `mx.rol` en la spec (rev. 4) y en el validador.

---

## 7. Pendiente en el bloque `pares`

- `#0` batear: reescribir la frase con el sentido amoroso.
- `#10` checar: cambiar el neutro de `juntar` a `combinar`.
- `#17` ciscarse: pulir la frase.
