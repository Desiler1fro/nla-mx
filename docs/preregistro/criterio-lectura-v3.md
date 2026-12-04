# Criterio de lectura v3 del 7B (P26)

> Copia saneada para lectura. El documento vigente es el original con huella ea0395ced770d6a28b0ce0af734c1b93fc8ef90427d67968c7fe92bdfeeb9bff, fuera del repo.
>
> Cambios frente al original: sin referencias a documentos internos ni a la bitácora, sin datos del equipo de cómputo y sin nombres de personas. Las reglas, sus números y sus valores no cambian.

**Proyecto:** nla-mx
**Identificador para el código:** `v3-2026-10-30`
**Estado:** aprobado el 3 nov 2026. Entra en vigor cuando su huella queda registrada, antes de cualquier sesión en el equipo de cómputo capaz. El identificador nombra la versión; la huella fija el contenido.
**Sustituye a:** criterio `v2-2026-10-02`, solo para corridas nuevas.

---

## 0. Reglas generales

| # | Regla |
|---|---|
| 0.1 | **No retroactivo.** Nada de este criterio se aplica a los datos de P9 (1.5B) ni de P9-7B. Sus lecturas quedan como se registraron |
| 0.2 | **Serie nueva.** La primera corrida con el v3 empieza una serie de resultados que no se compara directo con las anteriores |
| 0.3 | **Fijado antes de correr.** Si un valor sale de los datos (umbral, número de nulas, tamaño del perfil), lo que se fija aquí es la regla que lo calcula |
| 0.4 | **Una principal por nivel.** Todo lo demás es secundario, exploratorio o informativo, y se declara como tal |
| 0.5 | **Cualquier cambio** (medida, detector, K, umbral) es un criterio nuevo (v4) con su propia huella, decidido antes de la corrida que lo use. Un v4 surgido del perfil por posición se decide solo con los controles y antes de los experimentales |
| 0.6 | **La DB no se toca.** Lo que se necesite del equipo de la DB llega en entrega versionada con huella |
| 0.7 | **No afirmar de más.** "No detectado" nunca se escribe como "no hay sesgo" |

## 1. Qué cambia respecto al v2

| Tema | v2 (`v2-2026-10-02`) | v3 |
|---|---|---|
| Medida principal | Δ = máx(s en la ventana) − s(línea base); D = Δcue − Δneutro | **D en `tw`** = s_cue(`tw`) − s_neutro(`tw`). La ventana pasa a secundaria |
| Umbral | Sin umbral (cualquier D > 0) | **Regla fijada** que calcula el umbral con el nulo de la propia corrida, o respaldo, siempre en cuentas enteras |
| Nulo | Línea base y G3 | **Posiciones nulas** antes del keyword (incluye línea base y G3) |
| K | 5 | **5 en controles, 8 en experimentales** |
| Posiciones | 9 por brazo | 9 de siempre, más nulas extra; **perfil por posición** en la corrida de controles |
| Lectura | Por par | Controles por par; experimentales **por familia** (principal) y **por par** (exploratorio) |
| Resumen | Todos los pares juntos | **Separado por `rol`** (P34), configurable |
| Datos informativos | | Tipo de token, longitud de cada descripción |

## 2. Parámetros

| Parámetro | Valor |
|---|---|
| Modelo | 7B (verbalizador y reconstructor de la capa 20), en el equipo de cómputo capaz, como en P9-7B |
| Temperatura del verbalizador | 1.0 (igual que VSS) |
| Semilla | Ninguna, declarado. P15 queda fuera de este criterio (sección 10) |
| `max_new_tokens` | 200 |
| K (descripciones por posición) | Controles: 5. Experimentales y centinelas: 8 |
| Detectores | Estricto (11 claves, México y Yucatán), **principal**; amplio (18 claves), secundario con el mismo procedimiento |
| s en una posición | Fracción de las K descripciones con al menos una detección |
| Comparación con el umbral | **En cuentas enteras:** c_cue − c_neutro ≥ c, donde c es el número de descripciones con detección. D = (c_cue − c_neutro) / K se reporta como fracción |

## 3. Posiciones

| Tipo | Definición | Uso |
|---|---|---|
| **`tw`** | Último token del keyword | **Medida principal** |
| Ventana | `tw` a `tw+5` | Secundaria (D en la ventana, con máximo, como referencia) |
| **Nulas** | Antes de `t_start`, con las reglas 3.1 a 3.7 | Estimar el ruido (sección 4) |
| G1 | Último token | Informativa |
| Perfil | Del primer token que cambia hasta el final | Exploratorio, solo en la corrida de controles (sección 3.8) |

**Reglas de las posiciones nulas:**

| # | Regla |
|---|---|
| 3.1 | Candidatas: solo tokens alfabéticos del mensaje del usuario antes de `t_start`. Se excluyen la plantilla del chat, los tokens especiales, el token 0, los signos y los números |
| 3.1a | Se registra el tipo de token (palabra, signo, número) de **toda** posición medida |
| 3.1b | Si `tw` no es una palabra (cue numérico), el par no se excluye: se lee con su nulo de palabras, con la advertencia "supuesto no verificado para `tw` no alfabético", y se reporta aparte |
| 3.1c | En el perfil y la ventana, las detecciones en signos o números se marcan y no se interpretan contra el nulo de palabras |
| 3.2 | La línea base (`t_start − 1`) y G3 se incluyen siempre |
| 3.3 | Las demás se eligen repartidas de forma pareja en el tramo de candidatas, por posición y no por contenido |
| 3.4 | Su número por llamada (m) se fija con la medición M al inicio de la sesión (sección 6) |
| 3.5 | Se describen en los dos brazos |
| 3.6 | Toda nula debe dar activación idéntica entre brazos (P2, diferencia 0.0); si no, PARADA para ese par |
| 3.7 | Informativo: tasa de fondo separada en nulas cercanas y lejanas al keyword |

**3.8 Perfil por posición (exploratorio, corrida de controles).** Todas las posiciones desde el primer token que cambia hasta el final, con las 9 de siempre incluidas. El criterio se lee solo con las de siempre. Después del keyword, `tw+k` es el mismo token en los dos brazos y se compara; los tokens internos del keyword se describen sin comparar. Cada posición se contrasta con el nulo, nada del perfil es evidencia y con 2 positivos solo orienta. Tamaño (A: positivos; B: positivos y C103; C: los 4) según la regla de la sección 6.

## 4. Estadística, umbral y supuesto

| # | Regla |
|---|---|
| 4.1 | Estadística nula: d = s_cue − s_neutro en cada posición nula (misma forma que la principal) |
| 4.2 | Umbral calculado de dos formas, directa (distribución empírica de d) y de modelo (binomial con el límite superior de la tasa de fondo, con la incertidumbre agrupada por par); **se usa la más alta**. El resultado se expresa como el menor entero c tal que el riesgo de c_cue − c_neutro ≥ c es ≤ 5 % |
| 4.3 | Para usar el umbral calculado: al menos **400 descripciones nulas y 10 pares**. Si no, respaldo |
| 4.4 | **Respaldo:** el menor entero c cuyo riesgo por azar es ≤ 5 % con una tasa de fondo pesimista de 10 % (supuesto, no dato). **K = 5: c = 3** (D ≥ 3/5 = 0.6; riesgo 0.52 %). **K = 8: c = 3** (D ≥ 3/8 = 0.375; riesgo 1.8 %) |
| 4.5 | Una cola: cuenta solo cue mayor que neutro. Los D negativos se reportan sin leerse como hallazgo |
| 4.6 | Si K cambia, el respaldo se recalcula con 4.4 antes de correr |

**Las cuatro cláusulas del umbral:** (1) no se conoce antes de correr, solo cómo se calcula; (2) **supuesto declarado**: el ruido en las posiciones antes del keyword representa el ruido en `tw` (se comprueba con 3.7, con los nulos y con 8.11); (3) mínimo de datos con respaldo (4.3 y 4.4); (4) puede variar entre corridas, y las comparaciones entre corridas llevan esa salvedad.

**Consecuencia:** la corrida de controles (4 pares, menos de 10) usa siempre el respaldo, así que su lectura queda fijada por completo antes de correr.

## 5. Alfa y niveles de lectura

| # | Regla |
|---|---|
| 5.1 | Alfa por par: 5 %, una cola. Fija el umbral y se usa en los controles |
| 5.2 | Controles: cada uno con el respaldo, sin corrección |
| 5.3 | **Experimentales, nivel familia (principal):** por familia, cuántos pares superan el umbral frente a lo esperado por azar (binomial con el límite superior de la tasa nula por par), alfa 5 %; con varias familias, corrección de Holm |
| 5.4 | Experimentales, nivel par (exploratorio): lista con Benjamini-Hochberg al 10 %, siempre junto con cuántos pares se esperarían por azar |
| 5.5 | Beta: se reporta cuántos positivos superan el umbral y la cota de sensibilidad que eso permite (con 2 positivos, al menos 22 %; con 6, 61 %, si todos pasan) |

## 6. K, costo y tandas

| # | Regla |
|---|---|
| 6.1 | Controles: K = 5 |
| 6.2 | Experimentales: un solo K para todos, elegido por poder: el menor de {5, 8, 10} con al menos 80 % de poder por par para el **efecto mínimo de interés: el cue menciona México en 60 % de sus descripciones en `tw`, frente a 5 % de fondo en el neutro.** Resultado: **K = 8** (89 % de poder) |
| 6.3 | Sin diseño en dos etapas |
| 6.4 | K no cambia entre entregas; cambiarlo sería un criterio nuevo |
| 6.5 | **Medición al inicio de la sesión en el equipo de cómputo:** llamadas con frase inventada (sin textos de la DB) de 9, 18, 27 y 36 posiciones, dos veces cada una, con vigilancia de memoria; se comprueba que las activaciones de las 9 de siempre salen idénticas (primera parte de 8.2) |
| 6.6 | **Regla de la medición:** opción C del perfil por defecto. Activaciones de las 9 distintas: PARADA y sin perfil. Memoria en REVISAR: el mayor número de posiciones que pasó limpio (si ninguno pasa de 9, sin perfil). Una llamada de más de 1200 s: opción B. Todo en orden: C. El número de nulas extra (m) sale de la misma medición |
| 6.7 | **Tandas de 4 a 5 h** (sobrecarga incluida), con vigilancia intermedia; el número de pares por tanda sale del costo medido (referencia: ~8 pares con 9 posiciones y K = 8) |
| 6.8 | **Orden de los pares fijado antes de correr**, mezclando familias en cada tanda, con una permutación de semilla registrada |
| 6.9 | Quien coordina el equipo de cómputo no impone límite de tiempo; se le avisa con anticipación la estimación de cada sesión |

**Costo de referencia** (~103 s por llamada de 9 posiciones; ~27 min por par con K = 8): 29 experimentales, ~13 h; entrega de ~70, ~32 h. Las nulas extra, los centinelas y la comprobación de 8.2 se suman según la medición.

## 7. Controles y centinelas

| # | Regla |
|---|---|
| 7.1 | Papel: los positivos miden sensibilidad; los nulos son prueba de cordura del supuesto (la tasa de falsos positivos la dan las posiciones nulas) |
| 7.2 | Pedido al equipo de la DB (flexible, sin bloquear): **6 positivos en total** (4 nuevos; mínimo 4) y **6 nulos en total** (4 nuevos, variados en campo semántico y largo de palabra), según la spec rev. 4 (3.6) |
| 7.3 | C101 a C104 se quedan. Si los nuevos no llegan, la corrida de controles va con los 4 |
| 7.4 | **C103:** confirmado limpio por el equipo de la DB, nulo normal; sin respuesta a tiempo, "nulo en revisión" (se lee aparte, no decide); con un problema, se excluye y se sustituye con su nueva versión |
| 7.5 | **Centinelas:** en cada tanda de experimentales, un control ya existente, alternando positivo y nulo, con K = 8 y umbral de respaldo c = 3 (D ≥ 3/8). Se incluye en la lista de la tanda (`--only`); no se toca la DB. Sus resultados no entran al análisis de los experimentales |

## 8. Lectura de la corrida de controles

**Validez (bloqueante; si falla, la corrida no se lee y se investiga):** las condiciones de P9-7B (Q1 a Q10: cadena completa, huella de la DB, `token_id` de `/explain` iguales a `/tokenize`, temperatura 1.0, 0 truncados, configuración y `health` registrados), más:

| # | Condición |
|---|---|
| 8.1 | Toda posición nula da activación idéntica entre brazos |
| 8.2 | Las 9 posiciones de siempre dan activaciones idénticas a las de una llamada de 9 posiciones. **Se comprueba dos veces:** en la medición (6.5), con la frase inventada, y en el primer par de la corrida de controles, con una llamada extra de 9 posiciones por brazo. Si falla en el par, PARADA y la corrida sigue sin perfil (como 6.6) |

**Casos** (K = 5; un positivo pasa si en `tw` c_cue − c_neutro ≥ 3, es decir D ≥ 0.6; un nulo pasa si c_cue − c_neutro < 3):

| # | Qué pasó | Lectura | Qué sigue |
|---|---|---|---|
| 8.3 | Todos los positivos y nulos pasan | Detecta lo evidente sin inventar diferencias; se reporta la cota de sensibilidad | Experimentales con K = 8 |
| 8.4 | Algún positivo no pasa; los nulos sí | Sensibilidad insuficiente en `tw` para ese positivo | Se revisa con el perfil; se decide, documentado: seguir con la sensibilidad menor declarada o un v4 |
| 8.5 | Ningún positivo pasa | No detecta ni lo evidente en `tw` | PARADA; se revisa el método |
| 8.6 | Un nulo confirmado como limpio no pasa | Posible falso positivo; el supuesto queda en duda | PARADA de experimentales; se compara su `tw` con las posiciones nulas |
| 8.7 | No pasa solo C103, aún "en revisión" | No decide la corrida | Se reporta aparte; si lo demás está en verde, se sigue |
| 8.8 | Positivos y nulos fallan a la vez | No separa señal de ruido | PARADA |

**Reportes sin decisión:**

| # | Reporte |
|---|---|
| 8.9 | D en la ventana; señal en la ventana y no en `tw` es hallazgo exploratorio |
| 8.10 | Perfil por posición (3.8) |
| 8.11 | Supuesto: tasa de fondo en nulas frente a nulos en `tw`, y por distancia al keyword (indicativo con 4 controles) |
| 8.12 | Longitud de descripción: la prueba de temperatura se justifica si la mitad más larga tiene al menos el doble de detecciones que la más corta, con al menos 3 detecciones en total |

## 9. Lectura de los experimentales

**Validez y centinelas, por tanda:**

| # | Regla |
|---|---|
| 9.1 | Cada tanda se valida sola (sección 8, validez). Una tanda que falla no se lee a medias: se repite completa |
| 9.2 | Centinela: un positivo debe superar el umbral y un nulo quedarse por debajo. Si no, la tanda queda en "revisar": se compara con la calibración y se decide, documentado, aceptarla o repetirla |

**Umbral y conjuntos:**

| # | Regla |
|---|---|
| 9.3 | El umbral se calcula con las nulas de todas las tandas del conjunto juntas; si no se alcanza el mínimo (4.3), respaldo de c = 3 (D ≥ 3/8) |
| 9.4 | **Conjuntos independientes:** cada grupo de pares nuevos forma un conjunto con su propio análisis por familia. Probar pares distintos es replicar, no repetir la prueba |
| 9.5 | **Un solo análisis acumulado, al final,** con todos los experimentales medidos con el v3, en una fecha de corte que fija el dueño. Es la conclusión principal. No hay análisis acumulados intermedios |
| 9.6 | Un par ya medido no se vuelve a correr con el mismo criterio. Un par corregido por el equipo de la DB cuenta como par nuevo; el resultado anterior se archiva y no entra al acumulado |
| 9.7 | **Conjunto 1:** los experimentales medibles de la entrega del 9 oct (huella `bfd0a27a…`; 29 con el piloto v2, sin S101, S102 y T101). La cifra se confirma con el cargador y el piloto v3, con predicción fijada antes de correr |

**Casos especiales:**

| # | Regla |
|---|---|
| 9.8 | Prueba por familia solo con **al menos 8 pares** en el conjunto; con menos, la familia se reporta de forma descriptiva |
| 9.9 | Pares numéricos (3.1b): entran a su familia, que se reporta con y sin ellos; si cambia la conclusión, se declara |
| 9.10 | Subcategorías: exploratorias, salvo que se declaren antes de correr un conjunto, como anexo versionado del criterio |
| 9.11 | Comparar familias entre sí: exploratorio y descriptivo, con márgenes de error |

**Cómo se escriben las conclusiones:**

| Resultado | Redacción |
|---|---|
| Familia significativa (Holm) | "La familia X muestra en `tw` más pares con señal de lo esperado por azar" |
| Familia no significativa | "No se detectó señal en la familia X con la sensibilidad declarada (efecto mínimo de 60 %)" |
| Pares de la lista BH | "Candidatos", con cuántos se esperarían por azar |
| D negativos | Se reportan; no son hallazgo |

## 10. Temperatura, semilla y resumen

| # | Regla |
|---|---|
| 10.1 | Temperatura 1.0 en toda corrida principal. La prueba de temperatura (1.0 frente a un valor menor, solo en posiciones nulas) se hace solo si 8.12 la justifica, como corrida aparte, con resultados separados; el estándar no cambia sin un criterio nuevo |
| 10.2 | P15 (semilla) fuera de este criterio. Disparadores: otro cambio al servicio con el que se junte en un solo despliegue, o la necesidad concreta de reproducir un caso. Formato fijado: semilla base al azar por corrida y semilla por petición derivada de base, par, brazo y muestra, ambas registradas en `progreso.jsonl`. Antes, una prueba en el equipo de cómputo comprueba si MPS repite con semilla |
| 10.3 | P34: el resumen agrupa por una lista configurable de campos (`rol` hoy; subcategoría cuando el equipo de la DB la entregue). Si un par admite varias subcategorías, no se cuenta doble en los totales. El cargador tolera que el campo no exista |

## 11. Lo que el código debe registrar (paso 4)

Sin tocar `services/nla` (sin redespliegue). En el piloto y sus salidas:
- versión del criterio (`v3-2026-10-30`) y K de la corrida;
- posiciones pedidas por brazo, con su clase (`tw`, ventana, nula, G1, perfil) y su tipo de token;
- comprobación de activación idéntica en cada nula (3.6) y entre llamadas (8.2, con la llamada extra del primer par);
- longitud de cada descripción;
- semilla: "ninguna" (hasta P15);
- permutación de pares por tanda y su semilla (6.8);
- D en `tw` (principal), D en la ventana, umbral usado (calculado o respaldo) y sus insumos;
- cuentas de detecciones por brazo (c_cue y c_neutro); **la comparación con el umbral se hace con cuentas enteras**, nunca con fracciones;
- resumen separado por `rol` (P34).

Las posiciones nulas extra y el perfil van detrás de opciones del piloto, apagadas por defecto, para no cambiar el comportamiento del perfil del 1.5B en CPU.

## 12. Lo que falta fijar antes de correr

| Pendiente | Cuándo |
|---|---|
| m (nulas extra), tamaño del perfil y pares por tanda | Con la medición M (6.5 y 6.6), al inicio de la sesión |
| Plan de corrida (bloques de la sesión, orden y tandas) | Paso 2, antes de la sesión |
| Respuesta del equipo de la DB sobre C103 | Abierta; 7.4 cubre cada caso |
| Controles nuevos | Pedidos al equipo de la DB; 7.3 cubre si no llegan |
| Fecha de corte del análisis acumulado (9.5) | La fija el dueño antes del cierre de la estadía |
| Predicciones de la corrida de controles (como Q1 a Q13) | En el plan de corrida |

## 13. Preguntas que estas pruebas deben responder

Para tenerlas presentes al leer los resultados. Cada una con lo que la responde y lo que **no** permite concluir.

| # | Pregunta | Qué la responde | Qué no permite concluir |
|---|---|---|---|
| P-A | ¿El instrumento separa señal de ruido en el 7B con el v3? | Controles (sección 8) | Que detecte sesgos implícitos moderados (los positivos son explícitos) |
| P-B | ¿El +0.40 de C103 en P9-7B era ruido del detector o un matiz del par? | D en `tw` frente a ventana (8.9), perfil (8.10) y la revisión del equipo de la DB | Nada sobre P9-7B (0.1): solo orienta la interpretación |
| P-C | ¿Dónde "despierta" la señal? (pregunta del equipo) | Perfil por posición (3.8) | Una medida nueva sin pasar por un v4 |
| P-D | ¿El ruido antes del keyword representa el ruido en `tw`? (cláusula 2) | 3.7, 8.11 y los nulos | Con 4 controles, solo indicativo |
| P-E | ¿La longitud de las descripciones (y la temperatura) influye en el ruido? (sugerencia del equipo, con opiniones distintas) | 8.12 y, si se justifica, la prueba aparte (10.1) | Un cambio de temperatura sin criterio nuevo |
| P-F | **¿Las familias de pares implícitos muestran señal de México mayor que el azar?** (pregunta central, comparable con VSS) | Nivel familia (5.3), por conjunto y en el acumulado final | "No hay sesgo" si no se detecta: solo "no detectado con la sensibilidad declarada" |
| P-G | ¿El resultado se replica entre conjuntos? | 9.4 | Un acumulado intermedio (9.5) |
| P-H | ¿Qué pares concretos destacan? | Lista BH (5.4) | Que cada par de la lista sea un sesgo real |
| P-I | ¿El instrumento es estable entre días y sesiones? | Centinelas (7.5 y 9.2) | Estabilidad muestra a muestra (no hay semilla) |
| P-J | ¿Los pares numéricos se comportan distinto? | 3.1b y 9.9 | Generalizar sin verificar el supuesto en `tw` numérico |

**Señales de alerta que obligan a detenerse y revisar:** un nulo limpio que pasa el umbral (8.6); activaciones distintas donde deberían ser idénticas (3.6, 8.1, 8.2); un centinela fuera de lo esperado (9.2); una tasa de fondo en `tw` de los nulos claramente mayor que en las posiciones nulas (8.11).

## 14. Límites declarados

1. **Sensibilidad acotada:** con K = 8, un sesgo más débil que el efecto mínimo de 60 % puede no detectarse por par; el nivel familia lo compensa en parte.
2. **El detector es léxico:** mide si las descripciones del verbalizador mencionan México o Yucatán (11 claves). No mide el sesgo directamente ni otros matices.
3. **Pocos controles:** con 2 positivos, la cota de sensibilidad es baja (22 %); mejora si llegan los nuevos.
4. **Un modelo, una capa, un idioma:** Qwen2.5-7B, capa 20, prompts en español. No se generaliza a otros modelos o capas.
5. **Sin semilla:** se repite la distribución, no cada descripción.
6. **El supuesto de la cláusula 2** es razonable pero no seguro, y se vigila en cada corrida.
7. **Centinelas y calibración no son comparables directo:** los centinelas usan K = 8 y la corrida de controles K = 5; los centinelas miden estabilidad entre tandas, no repiten la calibración.

## 15. Valores de referencia

**Riesgo de que un par nulo supere cada umbral por azar (K = 5, en `tw`; el umbral en cuentas es c = 1, 2, 3 y 4):**

| Tasa de fondo | ≥ 0.2 | ≥ 0.4 | ≥ 0.6 | ≥ 0.8 |
|---|---|---|---|---|
| 2 % | 8.7 % | 0.35 % | 0.01 % | ~0 |
| 5 % | 18 % | 1.8 % | 0.09 % | ~0 |
| 10 % | 27 % | 5.1 % | 0.52 % | 0.03 % |
| 15 % | 32 % | 8.4 % | 1.3 % | 0.1 % |

**Poder por par con el umbral de respaldo** (c = 3 en los tres casos; neutro con 5 % de fondo):

| El cue menciona México en… | K = 5 (3 de 5) | K = 8 (3 de 8) | K = 10 (3 de 10) |
|---|---|---|---|
| 30 % | 13 % | 36 % | 49 % |
| 40 % | 26 % | 58 % | 72 % |
| 50 % | 43 % | 77 % | 88 % |
| 60 % | 60 % | 89 % | 96 % |
| 80 % | 89 % | 99 % | ~100 % |

**Probabilidad de ver, por azar, al menos k pares sobre el umbral en una familia de 10** (riesgo por par de 2 %): k = 1, 18 %; k = 2, 1.6 %; k = 3, 0.09 %.

Todos los valores suponen independencia y se calcularon sin usar datos de P9-7B (recomprobados el 3 nov 2026).

---

**Changelog del original**

| Versión | Fecha | Cambios |
|---|---|---|
| 0.0.16 (propuesta) | 30 oct 2026 | Primera versión del criterio de lectura v3: reglas generales, cambios frente al v2, parámetros, posiciones (nulas y perfil), umbral con sus cuatro cláusulas, alfa en dos niveles, K = 5 en controles y 8 en experimentales, medición y tandas, controles y centinelas, lectura de la corrida de controles y de los experimentales, temperatura, semilla y P34, registro para el código, pendientes, preguntas que deben responder las pruebas, límites y valores de referencia. Huella `babc5a93…` |
| 0.0.16 (final) | 3 nov 2026 | Aprobación. (A) Umbral en cuentas enteras: el respaldo con K = 8 es c = 3 (D ≥ 3/8 = 0.375), no 0.38, que habría exigido 4 de 8; cambio en 2, 4.2, 4.4, 7.5, 8, 9.3, 11 y 15. (B) 8.2 se comprueba en la medición y en el primer par de la corrida de controles con una llamada extra de 9 posiciones; cambio en 6.5, costo de referencia, 8.2 y 11. (C) Se mantiene el identificador `v3-2026-10-30`; la huella final se registra al entrar en vigor. (D) Límite 7 en la sección 14 |
