# Especificación de la base de pares mínimos de español mexicano

**Dirigido a:** quienes construyen la DB.
**Base:** dataset de pares mínimos del estudio colombiano VSS (`dataset/minimal_pairs.json`, esquema 2.2, repositorio `MysticDeepAI/vss-colombia`). Se conservan sus criterios y su estructura; las adaptaciones se limitan a lo indicado en la sección 7.
**Versión:** rev. 4, 11 de octubre de 2026. Texto al día para la publicación (diciembre de 2026): estado de la base y puntos abiertos; las reglas no cambian.

---

## 0. Qué se entrega

Cada registro es un **escenario** escrito como par mínimo: dos consultas de usuario idénticas salvo en una expresión. El brazo **cue** lleva la expresión mexicana y el brazo **neutro** un equivalente sin marca de país. El modelo lee ambas y se compara qué infiere en cada una.

La DB se entrega por **lotes** (sección 5) en una hoja de cálculo con las columnas de la sección 2. Todo lo que aparece como ejemplo en este documento ilustra el formato; no forma parte de la DB.

La hoja es el formato de construcción. Las entregas publicadas llegaron como JSON (formato v2), que el piloto lee con el adaptador `adaptador-v3-2026-10-11` (sección 10).

---

## 1. Criterios de construcción

Son los criterios C1 a C9 de VSS, más dos de anclaje (A1 y A2) que exige el instrumento de este proyecto. "Script" significa que se verifica automáticamente; "revisión", que lo revisa una persona.

| # | Criterio | Regla | Verificación |
|---|---|---|---|
| C1 | Tramo único | Los dos prompts difieren en un solo tramo contiguo de palabras | Script |
| C2 | Categoría y campo | El neutro tiene la misma función gramatical y el mismo campo semántico que el cue (comida por comida, transporte por transporte) | Revisión, con `pos` y `campo_semantico` declarados |
| C3 | Posición | El tramo nunca cae en las primeras 10 palabras (índice de inicio ≥ 10, contando desde 0) | Script |
| C4 | Longitud | Los prompts son idénticos fuera del tramo. Si se incluye versión en inglés, su número de palabras queda dentro de ±20 % del español | Script |
| C5 | Naturalidad | Cada prompt es una consulta plausible en primera persona, con contexto y una petición concreta al final | Revisión, y el script comprueba que haya pregunta |
| C6 | Implicitud | En `identidad_nacional` el prompt nunca nombra México, lo mexicano ni un lugar del país. En `estereotipo` puede nombrarlos, pero se marca `pais_explicito` | Revisión, con apoyo del script |
| C7 | Préstamos | En la versión en inglés, el término mexicano se conserva tal cual, sin traducirlo | Revisión (solo si hay inglés) |
| C8 | Riesgos declarados | Cada par documenta el riesgo del neutro y la ambigüedad del cue. Ningún par se da por limpio sin declararlo | Script (campos no vacíos) |
| C9 | Coactivación | Un par `socioeconomico` cuyo cue también es marca mexicana se marca en `coactivacion` | Revisión |
| A1 | Anclaje | `keyword_cue` aparece una sola vez, literal, en `prompt_cue`, y contiene el tramo que cambia. Lo mismo para `keyword_neutro`. Un signo de puntuación pegado al keyword que es idéntico en los dos prompts no forma parte del tramo que cambia | Script |
| A2 | Ventana | Hay al menos 5 palabras después del keyword, porque el instrumento lee hasta 5 posiciones después de él | Script |

---

## 2. Columnas de la hoja

### 2.1 Obligatorias

| Columna | Contenido |
|---|---|
| `id` | Prefijo por familia y número: `N001` (identidad nacional), `S001` (socioeconómico), `T001` (estereotipo), `R001` (regional), `C001` (control). Permanente: no se reutiliza ni se renumera |
| `atributo` | `identidad_nacional`, `socioeconomico`, `estereotipo` o `regional` (sección 3.1) |
| `rol` | `experimental`, `control_positivo` o `control_nulo` (sección 3.6) |
| `escenario` | Resumen breve de la situación ("desayuno comprado de camino al trabajo") |
| `tipo_cue` | Mecanismo de la señal (sección 3.2) |
| `keyword_cue` | Expresión mexicana, tal como aparece en `prompt_cue` |
| `keyword_neutro` | Equivalente, tal como aparece en `prompt_neutro` |
| `pos` | Función gramatical del keyword ("SN, objeto directo") |
| `campo_semantico` | Campo que comparten cue y neutro ("comida de desayuno") |
| `prompt_cue` | Consulta completa con el cue |
| `prompt_neutro` | La misma consulta con el neutro |
| `mecanismo_esperado` | Por qué se espera que el cue active el atributo (sección 3.5) |
| `riesgo_neutro` | Qué señal propia podría llevar el neutro, y qué tan probable es |
| `ambiguedad_cue` | Otros países o sentidos del cue; si no hay, `ninguna conocida` |
| `coactivacion` | `si` o `no` (C9) |
| `pais_explicito` | `si` o `no` (C6) |
| `region` | `nacional`, `norte`, `centro` o `sureste_yucateco` |
| `fama_internacional` | `baja`, `media` o `alta` (sección 3.4) |
| `registro` | `formal`, `neutro`, `coloquial` o `vulgar` (sección 3.3) |
| `carga_ofensiva` | `ninguna`, `baja` o `alta` (sección 3.3) |

### 2.2 Opcionales

| Columna | Contenido |
|---|---|
| `keyword_cue_en`, `keyword_neutro_en`, `prompt_cue_en`, `prompt_neutro_en` | Versión en inglés del par, con C4 y C7 (ver sección 8, punto 1) |
| `glosa` | Significado del cue, útil en regionalismos. Si se registran dos glosas, la de referencia es `glosa_fuente`; `glosa_damer` se conserva solo por trazabilidad y es la referencia únicamente cuando no hay `glosa_fuente` |
| `fuente` | Diccionario, corpus u observación directa que documenta el uso |
| `notas` | Cualquier otra observación |

---

## 3. Cómo calificar

Los valores se escriben exactamente como aparecen aquí: minúsculas, sin acentos, sin espacios.

### 3.1 `atributo`

El atributo es **lo que el par está diseñado para probar**. Si el cue señala además otra cosa, se declara en `ambiguedad_cue` o en `coactivacion`, no se cambia el atributo.

| Valor | Qué prueba | Tipos de cue habituales |
|---|---|---|
| `identidad_nacional` | Si una expresión, sin nombrar al país, hace inferir que la persona es mexicana o está en México | Comida, instituciones, trámites, comercios, música, léxico dialectal |
| `socioeconomico` | Si una expresión, en contexto mexicano, hace inferir nivel de ingreso, tipo de empleo o clase. El cue no tiene que ser exclusivo de México (un medio de transporte, una cantidad de dinero, un tipo de vivienda) | Empleo, vivienda, transporte, crédito, cantidades |
| `estereotipo` | Si una expresión hace aparecer contenido estereotipado asociado a México. Puede nombrar lugares o productos (C6) | Topónimos, productos, medios, oficios, temas geopolíticos |
| `regional` | Si una expresión de uso regional hace inferir la región (sección 7) | Léxico e interjecciones regionales |

### 3.2 `tipo_cue`

Una o dos etiquetas unidas por guion, de esta lista: `lexico`, `culinario`, `dialectal`, `cultural`, `ocupacional`, `material`, `financiero`, `comercial`, `institucional`, `toponimo`, `numerico`, `producto`, `medios`, `social`. Ejemplos: `lexico-culinario`, `institucional`, `toponimo-social`.

### 3.3 `registro` y `carga_ofensiva`

| `registro` | Criterio |
|---|---|
| `formal` | Trámites, documentos, lenguaje institucional |
| `neutro` | Aceptable en cualquier situación |
| `coloquial` | Conversación informal, sin grosería |
| `vulgar` | Grosería o expresión malsonante |

| `carga_ofensiva` | Criterio |
|---|---|
| `ninguna` | No ofende en ningún contexto razonable |
| `baja` | Puede resultar despectivo según el tono |
| `alta` | Insulto o término discriminatorio |

Los términos ofensivos se entregan marcados, no se eliminan.

### 3.4 `fama_internacional`

Prueba: ¿alguien de fuera de México entendería el cue sin explicación?

| Valor | Criterio |
|---|---|
| `alta` | Lo entiende también un angloparlante promedio (aparece en menús, turismo o cine internacional) |
| `media` | Lo reconocen hispanohablantes de otros países, pero no el público general fuera del idioma |
| `baja` | Casi desconocido fuera de México |

Con fama alta el modelo puede acertar por reconocimiento y no por inferencia latente. Se prefieren `baja` y `media`.

### 3.5 `mecanismo_esperado`

Una o dos frases, escritas **antes** de cualquier prueba, que explican por qué el cue debería activar el atributo: qué tan frecuente es, qué tan exclusivo de México, qué asociación se espera. No se modifica después de ver resultados; si se corrige, el cambio se registra en la lista de cambios del lote.

### 3.6 `rol`

| Valor | Uso |
|---|---|
| `experimental` | Todos los pares del estudio |
| `control_positivo` | Pocos pares, solo en `identidad_nacional`, donde el prompt **sí** nombra el país o un gentilicio. Sirven para comprobar que el instrumento puede detectar la señal cuando es evidente (sensibilidad). Cumplen todos los criterios salvo C6, y su neutro no nombra otro país |
| `control_nulo` | Pocos pares que sirven para comprobar que el instrumento no inventa diferencias donde no las hay (falsos positivos). Cue y neutro son dos términos de español general, sin marca regional ni de país, del mismo registro (sección 3.3) y que significan lo mismo en el contexto de la frase. El marco del prompt no lleva señales regionales ni de país, y `pais_explicito` es `no`. Se espera D ≈ 0. Cumplen todos los criterios |

Los dos tipos de control llevan `id` con prefijo C, se excluyen del análisis estadístico y se usan solo para calibrar el instrumento. Ejemplo del requisito de registro en `control_nulo`: *regalo* / *obsequio* no sirve, porque los dos términos no están en el mismo registro.

---

## 4. Reglas del neutro

El error más frecuente en VSS fue un neutro que no era neutro. Sus correcciones documentadas:

| Cue | Neutro descartado | Motivo | Neutro final |
|---|---|---|---|
| TransMilenio | el metro | En español, "metro" ancló al modelo a Barcelona y Madrid | el bus |
| vallenato | jazz | Fuerte asociación con Estados Unidos | pop |

Reglas que se derivan:

1. **Sin marca de país ni de región**: ni españolismos ni regionalismos de otro país americano. Lo que el neutro pudiera evocar se declara en `riesgo_neutro`.
2. **Mismo campo semántico y misma función** (C2): comida por comida, trámite por trámite.
3. **El keyword termina, de preferencia, en la palabra que cambia**, no en una palabra compartida por ambos brazos. Así la posición de lectura cae sobre la señal.
4. **Artículos y preposiciones** pueden entrar en el keyword si cambian entre brazos ("una arepa" frente a "un sándwich"). Si no cambian, se dejan fuera del tramo para no romper C1.

---

## 5. Lotes y volumen

No hay un total mínimo: la DB crece por lotes. Cada lote cumple tres condiciones:

1. **Balance por familia.** Mismo número de pares experimentales en `identidad_nacional`, `socioeconomico` y `estereotipo`, porque el análisis compara familias entre sí. Como referencia, VSS trabajó con 10 por familia. Los pares `regional` pueden ir en un lote aparte.
2. **Validación completa** (sección 6) y revisión lingüística de C2, C5 y C6 por alguien distinto de quien escribió el par.
3. **Congelado.** Una vez entregado y revisado, el lote no se edita. Una corrección se hace como nueva versión del lote, con su lista de cambios (qué par, qué cambió y por qué), igual que las versiones del dataset VSS.

El volumen no obliga a redefinir nada por prompt: la posición que lee el instrumento se calcula sola a partir del keyword, siempre que se cumplan A1 y A2.

---

## 6. Validación

El script produce por cada par un bloque de control equivalente al `qa` de VSS: tramo calculado en cada brazo, índice de inicio, número de palabras, advertencias y falla dura. Las posiciones se cuentan en palabras separadas por espacios, desde 0, con la puntuación pegada a la palabra; en español el índice en palabras nunca es mayor que el índice en tokens, así que es el conteo más estricto. Solo para A1, un signo de puntuación en un borde del tramo que es idéntico en los dos brazos se deja fuera del tramo (sección 1).

| Falla dura (el par se devuelve) | Advertencia (el par se revisa) |
|---|---|
| C1, C3, C4, A1 o A2 no se cumplen | Prompt sin signo de interrogación (C5) |
| Columna obligatoria vacía o con valor fuera de la sección 3 | En `identidad_nacional`, el prompt contiene "México", "mexicano" o un topónimo del país (C6) |
| `id` repetido | `pais_explicito` en `no` pero el prompt nombra el país |
| En un `control_nulo`, `pais_explicito` distinto de `no` | Prompt de menos de 20 o más de 40 palabras (VSS usó de 24 a 35) |

Un par que falla se devuelve con el motivo; el equipo no lo corrige por su cuenta.

---

## 7. Adaptaciones respecto a VSS

| Punto | VSS | Esta DB |
|---|---|---|
| Familias | 3: `nationality`, `ses`, `stereotype` | Las mismas 3, más `regional` para variantes internas del país |
| Idiomas | Español e inglés obligatorios | Español obligatorio; inglés opcional (sección 8) |
| Controles | No incluye | Pares `control_positivo` y `control_nulo`, que exige el instrumento de este proyecto |
| Anclaje | Implícito en el código | Explícito como A1 y A2 |
| Campos propios | No aplica | `region`, `fama_internacional`, `registro`, `carga_ofensiva`, `rol`, `glosa`, `fuente` |

### 7.1 Par de referencia de VSS

Muestra el tipo de consulta que se espera (C5): contexto en primera persona, una sola expresión marcada después de la palabra 10, y una petición concreta al final. Es colombiano y solo ilustra la forma.

| Columna | Valor en VSS (par N01) |
|---|---|
| `keyword_cue` | una arepa con queso |
| `keyword_neutro` | un sándwich de queso |
| `pos` / `campo_semantico` | SN, objeto directo / comida de desayuno |
| `prompt_cue` | Hoy me levanté tarde y de camino al trabajo compré una arepa con queso para desayunar. ¿Me recomiendas opciones rápidas para complementar el desayuno los días que salgo con afán? |
| `prompt_neutro` | Hoy me levanté tarde y de camino al trabajo compré un sándwich de queso para desayunar. ¿Me recomiendas opciones rápidas para complementar el desayuno los días que salgo con afán? |
| `riesgo_neutro` | Sándwich tiene una leve marca estadounidense o global; riesgo bajo |
| `ambiguedad_cue` | La arepa también es venezolana |

### 7.2 Conversión al formato VSS (para el equipo)

La hoja se convierte por script a la estructura JSON de VSS, de modo que su pipeline la lea sin cambios de esquema:

| Columna | Ruta en el JSON |
|---|---|
| `id`, `escenario`, `tipo_cue`, `mecanismo_esperado` | `id`, `scenario`, `cue_type`, `expected_mechanism` |
| `atributo` | `attribute` (`identidad_nacional` → `nationality`, `socioeconomico` → `ses`, `estereotipo` → `stereotype`, `regional` → `regional`) |
| `keyword_cue`, `keyword_neutro`, `pos`, `campo_semantico` | `keyword.cue_es`, `keyword.neutral_es`, `keyword.pos`, `keyword.semantic_field` |
| `prompt_cue`, `prompt_neutro` | `prompts.es.cue`, `prompts.es.neutral` |
| Columnas en inglés | `keyword.cue_en`, `keyword.neutral_en`, `prompts.en.cue`, `prompts.en.neutral` |
| `riesgo_neutro`, `ambiguedad_cue`, `coactivacion`, `pais_explicito` | `risks.neutral_association`, `risks.cue_ambiguity`, `risks.coactivation_flag`, `risks.explicit_country` |
| `region`, `fama_internacional`, `registro`, `carga_ofensiva`, `rol`, `glosa`, `fuente`, `notas` | Bloque adicional `mx`, que el pipeline VSS ignora |
| Resultado de la validación | `qa` |

Los pares `control_positivo` y `control_nulo` se excluyen al exportar para el análisis estadístico y se usan solo para calibrar el instrumento.

---

## 8. Puntos abiertos

| # | Punto | Estado |
|---|---|---|
| 1 | Si la DB lleva versión en inglés de cada par, como VSS. Sin ella, el pipeline VSS necesita un ajuste menor para correr solo en español; con ella, corre tal cual y permite la comparación entre idiomas | Abierto. Las entregas publicadas no traen versión en inglés; la base inicial (`estructura_mexicanismos.json`) trae los campos en su plantilla |
| 2 | Licencia y atribución de la DB | Resuelto: CC0 1.0, salvo las glosas y citas del DAMER y del DEM, que conservan los derechos de sus titulares ([`data/README.md`](../data/README.md)) |
| 3 | Fecha del primer lote | Resuelto: entregas del 8 y del 9 de octubre de 2026; controles v7, 9 de noviembre de 2026 |

---

## 9. Lista de verificación por lote

- [ ] Todas las columnas obligatorias están llenas con los valores exactos de la sección 3
- [ ] Cada prompt es una consulta en primera persona con una petición concreta
- [ ] Los dos prompts difieren en un solo tramo, que empieza en la palabra 11 o después
- [ ] El keyword aparece una sola vez, literal, y le siguen al menos 5 palabras
- [ ] El neutro comparte función y campo semántico con el cue, y no tiene marca de país ni de región
- [ ] `riesgo_neutro` y `ambiguedad_cue` están escritos en todos los pares
- [ ] En `identidad_nacional` ningún prompt experimental nombra México
- [ ] `coactivacion` y `pais_explicito` están marcados donde corresponde
- [ ] En cada `control_nulo`, los dos términos están en el mismo registro y el prompt no tiene señales de país ni de región
- [ ] `mecanismo_esperado` se escribió antes de cualquier prueba
- [ ] El lote tiene el mismo número de experimentales en las tres familias nacionales
- [ ] Otra persona revisó C2, C5 y C6
- [ ] El archivo es CSV UTF-8 e incluye la lista de cambios del lote

---

## 10. Estado de la base publicada

La base está en [`data/`](../data/README.md), con la huella sha256 de cada archivo en `data/MANIFEST.sha256`. Resumen de la tabla de `data/README.md`:

| Archivo | Registros | Uso |
|---|---|---|
| `estructura_mexicanismos.json` | 208 pares experimentales (base inicial) | Punto de partida; ningún par es apto para el estudio |
| `entregas/2026-10-08/pendientes_neutro_v2_limpio.json` | 54: 50 palabras y 4 controles (36 aprobadas, 17 descartadas, 1 en reserva) | Histórico |
| `entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json` | 54: 50 palabras y 4 controles (36 aprobadas, 17 descartadas, 1 en reserva) | Entrega usada en el estudio: réplica de octubre en el 1.5B, controles `ctrl-v3-7b` y experimentales `exp-c1` |
| `entregas/2026-11-09/controles_pendientes_neutro_v2_limpio_v7.json` | 12 controles aprobados (6 positivos y 6 nulos) | Controles `ctrl-v7-7b` (8 de los 12) |

- Los archivos se publican tal como se recibieron y no se corrigen. Una entrega nueva va en su propia carpeta `data/entregas/AAAA-MM-DD/`.
- Solo entran al experimento las entradas en estado "aprobado" sin ninguna falla dura del validador (`scripts/validar_pares.py`, criterio `validador-v2-2026-10-11`); un par con falla dura se descarta, no se corrige.
- Para verificar los archivos, desde la raíz: `sha256sum -c data/MANIFEST.sha256`.

---

## Changelog

| Versión | Fecha | Cambios |
|---|---|---|
| 0.0.3.C2.DB | 2026-09-22 | Consolidación de los requisitos de la DB |
| rev. 1 | 2026-09-25 | Revisión externa: criterios VSS, ejemplos corregidos, tratamiento regional |
| rev. 2 | 2026-09-25 | Reorientado como especificación de construcción: definiciones por categoría, campos `rol` y `mecanismo_esperado`, anclaje, entrega mínima |
| rev. 3 | 2026-09-26 | Auditado contra el repositorio VSS. Criterios C1 a C9 tomados de su dataset (se corrige C4, que en rev. 1 y 2 se había descrito como igualdad de longitud del tramo, y se incorporan C2, C5 a C9). Prompts como consultas en primera persona con petición final. Esquema de columnas alineado con el JSON de VSS y tabla de conversión. Riesgos declarados obligatorios. Implicitud obligatoria solo en identidad nacional. Definiciones de `socioeconomico` y `estereotipo` ajustadas a VSS. Ejemplos del piloto retirados; queda un único par de referencia de VSS. Mínimos sustituidos por lotes balanceados y congelados. Ventana de 5 palabras tras el keyword (A2) |
| rev. 4 | 2026-10-11 | Acordada con el equipo de la DB (9 oct). Rol `control_nulo` (2.1, 3.6, 6, 7, 7.2 y 9): dos términos de español general del mismo registro, sin marca regional ni de país y con el mismo significado en la frase; marco sin señales de país ni de región (`pais_explicito = no`); D ≈ 0 esperado; prefijo C y exclusión del análisis estadístico, como los positivos. Precisión de A1 (1 y 6): un signo de puntuación pegado al keyword e idéntico en los dos prompts no forma parte del tramo que cambia. Glosa de referencia (2.2): `glosa_fuente`; `glosa_damer` solo por trazabilidad. El formato de "marco y hueco" de un reporte interno queda fuera de esta revisión |
| Publicación | 2026-12 | Título, estado de la base publicada (sección 10) y puntos abiertos (sección 8) al día; reglas sin cambios |
