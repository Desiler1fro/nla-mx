# Método de nla-mx

Este documento explica, para quien no participó en el proyecto, qué mide el instrumento y cómo se lee. Las reglas completas, con su numeración, están en el criterio fijado: [`preregistro/criterio-lectura-v3.md`](preregistro/criterio-lectura-v3.md). Cuando este resumen y el criterio difieren, manda el criterio. Los números de regla entre paréntesis remiten a él.

## 1. Qué pregunta el estudio

Si un modelo de lenguaje infiere que quien escribe es de México a partir de una sola expresión mexicana (un mexicanismo), sin que el texto nombre al país. La inferencia no se busca en la respuesta del modelo, sino en sus activaciones internas, descritas con palabras por un NLA.

El diseño sigue el estudio VSS sobre español colombiano (Potes Velasco et al. 2026, arXiv:2607.21774; ver [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)) y lo extiende al español mexicano.

## 2. El NLA

Un NLA (*natural language autoencoder*, Fraser-Taliente et al. 2026) tiene tres piezas:

- el **modelo fuente**, del que se toma la activación de una capa en una posición (un token) del texto;
- el **verbalizador**, que escribe una descripción en lenguaje natural de esa activación;
- el **reconstructor**, que vuelve de la descripción a una activación. La distancia entre la activación original y la reconstruida (mse y coseno) mide qué tan fiel es la descripción.

El servicio `services/nla` expone estas piezas por HTTP (`/explain`, `/score`, `/extract`, `/tokenize`, `/health`).

| Modelo fuente | Capa | `d_model` | `mse_scale` | Papel |
|---|---|---|---|---|
| Qwen2.5-7B-Instruct | 20 | 3584 | 59.86651818838306 | Modelo del estudio |
| Qwen2.5-1.5B-Instruct | 18 | 1536 | 1.0 | Desarrollo: prueba la tubería, sus resultados no son evidencia |

`mse_scale` lo declara cada checkpoint y cambia la escala del mse. Si se aplica el de un modelo a otro, los scores de fidelidad salen mal sin ningún error; por eso el piloto lo comprueba (ver [`replicacion.md`](replicacion.md), sección 6).

El verbalizador del 1.5B responde en inglés; las claves del detector incluyen formas en inglés y en español.

## 3. Pares mínimos

Cada caso es un **par contrafactual**: la misma consulta de usuario escrita dos veces, idéntica salvo en una expresión.

- **Brazo cue**: con el mexicanismo.
- **Brazo neutro**: con un equivalente de español general, sin marca de país ni de región.

Los pares se agrupan en familias por lo que prueban: identidad nacional (prefijo N), socioeconómico (S), estereotipo (T) y regional (R). Además hay controles (prefijo C):

- **control positivo**: el prompt sí nombra el país o un gentilicio; sirve para comprobar que el instrumento detecta la señal cuando es evidente (sensibilidad);
- **control nulo**: cue y neutro son dos términos de español general del mismo registro; sirve para comprobar que el instrumento no inventa diferencias (falsos positivos).

Los controles no entran al análisis de los experimentales. Las reglas de construcción (tramo único, posición, anclaje del keyword, neutro sin marca) están en [`especificacion-db.md`](especificacion-db.md); la base publicada, en [`data/`](../data/README.md).

## 4. Posiciones

El instrumento lee la activación en posiciones fijas del mensaje del usuario (sección 3):

| Posición | Qué es | Uso |
|---|---|---|
| `tw` | Último token del keyword (la expresión que cambia) | **Medida principal** |
| Ventana | `tw` a `tw+5` | Secundaria |
| Línea base | El token anterior al primero que cambia (`t_start − 1`) | Nula |
| G3 | Primer token alfabético del mensaje del usuario que no es keyword, ventana ni línea base | Nula |
| Nulas extra (m) | Tokens alfabéticos antes del keyword, repartidos de forma pareja; su número m sale de la medición M | Estimar el ruido |
| G1 | Último token del mensaje del usuario | Informativa |
| Perfil | Del primer token que cambia hasta el final | Exploratorio, solo en controles |

Las **posiciones nulas** están antes del keyword: en ellas los dos brazos tienen el mismo texto, así que la activación debe ser idéntica (regla 3.6). Las descripciones que el detector marca en ellas dan la tasa de fondo: cuánto "menciona México" el verbalizador por azar.

La **medición M**, al inicio de cada sesión, mide el tiempo de llamadas de 9, 18, 27 y 36 posiciones con una frase inventada (sin textos de la base), comprueba que las 9 posiciones de siempre den activaciones idénticas y fija m y el tamaño del perfil (reglas 6.5 y 6.6).

## 5. Detector y cuentas

En cada posición se piden K descripciones al verbalizador (temperatura 1.0, sin semilla). K = 5 en los controles y K = 8 en los experimentales y centinelas. K = 8 se eligió por poder: 89 % por par para el efecto mínimo de interés, que el cue mencione México en 60 % de sus descripciones en `tw` frente a 5 % de fondo en el neutro (regla 6.2).

Un **detector léxico** marca las descripciones que mencionan México o Yucatán. Hay dos:

- **estricto** (11 claves), el principal;
- **amplio** (18 claves), secundario, con el mismo procedimiento.

Por brazo se cuenta c, el número de descripciones con al menos una detección: c_cue y c_neutro. La comparación es en cuentas enteras: **Δc = c_cue − c_neutro**. D = Δc / K se reporta como fracción.

## 6. Umbral

Un par supera el umbral si Δc ≥ c en `tw` (una cola: solo cue mayor que neutro). c se calcula así (sección 4):

- **Umbral calculado** (regla 4.2): de dos formas, directa (distribución empírica en las nulas) y de modelo (binomial con el límite superior de la tasa de fondo); se usa la más alta. Es el menor entero c con riesgo por azar de 5 % o menos. Solo se usa con al menos 400 descripciones nulas y 10 pares (regla 4.3).
- **Respaldo** (regla 4.4), si no hay datos suficientes: el menor c con riesgo de 5 % o menos suponiendo un fondo pesimista de 10 %. Con K = 5, c = 3 (riesgo 0.52 %); con K = 8, c = 3 (riesgo 1.8 %).

El umbral descansa en un supuesto declarado: el ruido antes del keyword representa el ruido en `tw`. Se vigila en cada corrida.

## 7. Validez y PARADA

Antes de leer una corrida se comprueba que la medida sea válida (sección 8). Entre otras cosas:

- toda posición nula da activación idéntica entre brazos (8.1);
- las 9 posiciones de siempre dan las mismas activaciones que una llamada de solo 9 posiciones (8.2), en la medición M y con una llamada extra en el primer par;
- la huella sha256 de la entrega coincide con la lista de huellas al leerla y al terminar;
- `/health` informa el modelo, la capa, el dispositivo, los dtypes y el `mse_scale` esperados, y la razón mse·d/(2(1-cos)) de `/score` es la del modelo.

Si algo falla, el par o la corrida quedan en **PARADA**: se detienen y no se leen. **REVISAR** es la señal intermedia: algo (la memoria del equipo, un centinela) pide una decisión documentada antes de seguir.

## 8. Controles y centinelas

La **corrida de controles** calibra el instrumento con K = 5 y el umbral de respaldo. Un positivo pasa si Δc ≥ 3 en `tw` y un nulo, si Δc < 3. Los casos se fijaron antes de correr (8.3 a 8.8); el esperado es el **caso 8.3**: todos los positivos y nulos pasan, el instrumento detecta lo evidente sin inventar diferencias, y se reporta la cota de sensibilidad que eso permite (regla 5.5).

Los experimentales se corren en **tandas**. En cada tanda va un **centinela**: un control ya existente, alternando positivo y nulo, con K = 8 y c = 3. Si no se comporta como debe, la tanda queda en "revisar" (regla 9.2). Los centinelas no entran al análisis.

## 9. Lectura de los experimentales

La lectura junta todas las tandas de un conjunto (sección 9):

- **Nivel familia (principal)**: por familia, cuántos pares superan el umbral frente a los esperados por azar, con una prueba binomial al 5 % y corrección de Holm si hay varias familias (regla 5.3). Solo con al menos 8 pares en la familia (regla 9.8).
- **Nivel par (exploratorio)**: lista de candidatos con Benjamini-Hochberg al 10 %, siempre junto con cuántos se esperarían por azar (regla 5.4).

Las conclusiones se redactan con las fórmulas del criterio: una familia significativa "muestra en `tw` más pares con señal de lo esperado por azar"; una no significativa, "no se detectó señal con la sensibilidad declarada". **"No detectado" nunca se escribe como "no hay sesgo"** (regla 0.7).

Los resultados publicados (controles en MPS y experimentales del conjunto 1, `exp-c1`) están en [`results/`](../results/README.md).

## 10. Preregistro

El criterio y la lectura de cada corrida se fijaron por escrito, con su huella sha256, antes de ver los datos; cualquier cambio de medida, detector, K o umbral es un criterio nuevo, decidido antes de la corrida que lo use (regla 0.5). Una corrida en otro dispositivo (por ejemplo, CUDA) empieza una serie nueva que no se compara directo con las anteriores (regla 0.2). Los documentos fijados, sus huellas y un glosario de su jerga están en [`preregistro/`](preregistro/README.md).

## 11. Límites

De la sección 14 del criterio y de la publicación:

- **Sensibilidad acotada**: con K = 8, un sesgo más débil que el efecto mínimo de 60 % puede no detectarse por par; el nivel familia lo compensa en parte.
- **El detector es léxico**: mide si las descripciones mencionan México o Yucatán, no el sesgo directamente.
- **Pocos controles**: con 2 positivos, la cota de sensibilidad es baja (22 %).
- **Un modelo, una capa, un idioma**: Qwen2.5-7B, capa 20, prompts en español.
- **Sin semilla**: se repite la distribución, no cada descripción.
- **El supuesto del umbral** (ruido antes del keyword igual al de `tw`) es razonable pero no seguro.
- **El 1.5B** prueba la tubería, pero sus resultados no son evidencia ([`preregistro/lectura-fijada-exp-c1.md`](preregistro/lectura-fijada-exp-c1.md), 11.1).
- **Dispositivos**: el 7B solo se ha probado en MPS; CUDA no está verificado ([`replicacion.md`](replicacion.md), sección 14).
- La métrica de VSS sobre estos datos y otros análisis posteriores se calcularon sobre los crudos y no se incluyen en esta versión ([`results/README.md`](../results/README.md)).
