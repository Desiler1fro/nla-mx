# Guía de replicación de nla-mx

Esta guía lleva de un clon limpio a un servicio NLA funcionando, a una corrida del piloto y a la lectura de un conjunto. Cubre el modelo de 1.5B en CPU, el de 7B en un equipo con Apple Silicon (MPS) y Linux con CUDA. Qué mide el instrumento y cómo se lee está en [`metodo.md`](metodo.md).

## Índice

0. [Cómo leer esta guía](#0-cómo-leer-esta-guía)
1. [Alcance y estado](#1-alcance-y-estado)
2. [Requisitos y memoria](#2-requisitos-y-memoria)
3. [Obtener el código y verificar los datos](#3-obtener-el-código-y-verificar-los-datos)
4. [Pruebas](#4-pruebas)
5. [Servicio en CPU con el 1.5B](#5-servicio-en-cpu-con-el-15b-verificado)
6. [`mse_scale`](#6-mse_scale)
7. [Datos y lista de huellas](#7-datos-y-lista-de-huellas)
8. [Validador](#8-validador)
9. [Carga sin servicio](#9-carga-sin-servicio---solo-carga)
10. [Réplica de octubre en el 1.5B](#10-réplica-de-octubre-en-el-15b-verificado)
11. [Criterio v3 en el 1.5B](#11-criterio-v3-en-el-15b-prueba-de-la-tubería)
12. [Lectura de un conjunto](#12-lectura-de-un-conjunto)
13. [El 7B en MPS](#13-el-7b-en-mps)
14. [Linux con CUDA (NO VERIFICADO)](#14-linux-con-cuda-no-verificado)
15. [Visor](#15-visor)
16. [Sin GPU](#16-sin-gpu)
17. [Problemas frecuentes](#17-problemas-frecuentes)
18. [Qué no se publica y por qué](#18-qué-no-se-publica-y-por-qué)
19. [Pendiente de verificar](#19-pendiente-de-verificar)

## 0. Cómo leer esta guía

Cada paso lleva una de estas etiquetas:

- **VERIFICADO**: se ejecutó siguiendo la guía en un clon limpio, en WSL2 Ubuntu, con las cachés de npm, uv y Hugging Face ya cargadas. Commits de referencia: `797dbbc` (29-09-2026: servicio y prueba de humo), `4f67b6c` (piloto v2) y `c0e218f` (14-10-2026: `uv sync --locked` y las pruebas). La réplica de octubre (sección 10) se verificó el 14-10-2026 en un clon limpio de una rama previa a su fusión en `main`. La última verificación en un clon limpio fue el 2026-12-03, sobre el commit `03a6604`, en WSL2 Ubuntu con las cachés de npm, uv y Hugging Face ya cargadas: secciones 3, 4, 5, 9, 10 y 15.
- **Probado fuera de clon limpio**: se ejecutó en la copia de trabajo del equipo o en el equipo con MPS, no en un clon limpio.
- **NO VERIFICADO**: se describe lo esperado, pero nadie lo ha probado en este proyecto.

Los commits citados en `docs/` y en el preregistro son del historial de desarrollo, que se conserva en un repositorio privado.

Los comandos se escriben desde la raíz del clon salvo que se diga otra cosa.

## 1. Alcance y estado

| Componente | Estado |
|---|---|
| Servicio `nla` con Qwen2.5-1.5B-Instruct (capa 18) en CPU | VERIFICADO |
| Prueba de humo (`/health`, `/explain`) | VERIFICADO |
| Piloto v2 (control positivo `ctrl-0001`; ver [`scripts/historico/README.md`](../scripts/historico/README.md)) | VERIFICADO en `4f67b6c` |
| Réplica de octubre en el 1.5B (criterio `v2-2026-10-02`, C101 a C104) | VERIFICADO (sección 10) |
| Criterio `v3-2026-10-30` en el 1.5B: anclaje, medición M, piloto, estado-tanda y análisis en modo ensayo | Probado fuera de clon limpio (secciones 11 y 12) |
| Servicio sin GPU visible | VERIFICADO con salvedad (sección 16) |
| Qwen2.5-7B-Instruct (capa 20) en MPS, bf16 | Probado fuera de clon limpio, en el equipo con MPS: controles `ctrl-v3-7b` y `ctrl-v7-7b` y experimentales `exp-c1` (sección 13) |
| 7B en CPU | NO VERIFICADO |
| Linux con CUDA (7B y 1.5B) | NO VERIFICADO (sección 14) |
| Visor (`apps/webapp`) | VERIFICADO (sección 15); con las carpetas de `results/`, NO VERIFICADO |
| Docker / compose | No hay Dockerfile ni compose en el repositorio |

En el 1.5B la tubería se prueba de punta a punta, pero sus resultados son prueba del instrumento y no evidencia ([`preregistro/lectura-fijada-exp-c1.md`](preregistro/lectura-fijada-exp-c1.md), 11.1). Un "0 detectado" nunca equivale a "no hay sesgo" (criterio, regla 0.7).

## 2. Requisitos y memoria

Versiones con las que se verificó:

| Herramienta | Versión probada |
|---|---|
| Git | cualquiera reciente; el clon es por https |
| uv | 0.12.18 |
| Python del servicio | lo gestiona uv (3.12.14); `services/nla/.python-version` fija 3.12 |
| Python de los scripts | el `python3` del sistema, solo biblioteca estándar (verificado con 3.14.4) |
| Node / npm (solo el visor) | 24.21.0 / 11.19.0 |

Recursos en CPU con el 1.5B:

- **RAM**: el servicio usa de 1.25 a 1.29 GiB tras arrancar y unos 7.5 GiB tras la primera explicación; durante la réplica de octubre llegó a un pico de 8.99 a 9.13 GiB de RSS. Se recomiendan 16 GB.
- **Disco**: `.venv` 7.6 GB, modelos de Hugging Face 7.8 GB, `node_modules` 1.4 GB, más la caché de uv. Reserva al menos 20 GB libres.
- La descarga en frío de dependencias son unos 3.9 GB (3.4 GB son torch, CUDA y vLLM). Los tiempos de esta guía son con cachés cálidas.

Memoria en otros dispositivos:

- **MPS con el 7B**: pico de unos 38 GB de memoria en las sesiones del proyecto.
- **GPU (estimación, no probada)**: el 7B necesita una GPU de 48 GB o más; el 1.5B, de 12 GB o más.

El hardware corre por cuenta de quien replica. Mezclar dispositivos dentro de una serie (por ejemplo, verbalizador en cuda y lo demás en cpu, o tandas de una misma serie en dispositivos distintos) queda fuera: el piloto exige los tres modelos en el dispositivo de `--dispositivo`.

## 3. Obtener el código y verificar los datos

```bash
git clone https://github.com/Desiler1fro/nla-mx.git
cd nla-mx
sha256sum -c data/MANIFEST.sha256
```

Esperado: cinco líneas `OK`, una por archivo de `data/` listado en `MANIFEST.sha256`. **VERIFICADO** en clon limpio (2026-12-03).

Si vas a contribuir, activa los hooks de pre-commit (gitleaks) una vez: `pre-commit install` (si no tienes pre-commit: `uv tool install pre-commit`). **NO VERIFICADO** en clon limpio.

## 4. Pruebas

Desde la raíz (solo biblioteca estándar):

```bash
python3 -B -m unittest discover -s scripts/tests
```

Todas deben pasar: la última línea es `OK` (si rediriges la salida a archivos, `OK` es la última línea de la salida de error). Imprimen además `W7b: no verificado: hunspell no esta instalado` y una línea `error de entrada: JSONDecodeError...`, que son salida esperada. Si defines `TMPDIR`, que su ruta no contenga la palabra "prueba": una prueba busca esa palabra en la consola y falla. **VERIFICADO** en clon limpio (2026-12-03): 587 pruebas.

Las pruebas del servicio, desde `services/nla` y tras `uv sync --locked`:

```bash
.venv/bin/python -m pytest tests/ -q
```

Todas deben pasar (con avisos). `make test` corre lo mismo con `-v`. **VERIFICADO** en clon limpio (2026-12-03): 57 pruebas.

## 5. Servicio en CPU con el 1.5B (VERIFICADO)

```bash
cd services/nla
uv sync --locked
cp .env.example .env
make run
```

- `uv sync --locked` instala 205 paquetes; el lock ya está al día. `make run` es `uv run python server.py`.
- `.env.example` trae los checkpoints del 1.5B (`andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av` y `-ar`, con la fuente `Qwen/Qwen2.5-1.5B-Instruct`), los tres modelos en cpu, `NLA_MAX_CONCURRENT=4` y `NLA_RECONSTRUCTION_BATCH_SIZE=4`, que el piloto exige. Los tres repos de Hugging Face son públicos: no hace falta token. Se descargan la primera vez (descarga en frío: **NO VERIFICADO**).
- El arranque tarda entre 11 y 28 s con cachés cálidas. El servicio escucha en el puerto 5009.
- Por omisión escucha en `0.0.0.0` (todas las interfaces). Para escuchar solo en tu máquina: `SERVER_HOST=127.0.0.1`. `SERVER_HOST` y `SERVER_PORT` van en el shell o en el `.env`; `--host` y `--port` ganan sobre ellas. Cubierto por `tests/test_bind.py`; en ejecución, **NO VERIFICADO**.
- Las variables del shell ganan sobre las del `.env` (`load_dotenv()` no las sobrescribe; leído en el código).
- `HF_HUB_OFFLINE` no tiene efecto desde el `.env`: `huggingface_hub` lo lee al importarse, antes de que `server.py` cargue el `.env`. Para trabajar sin conexión, expórtalo en el shell que arranca el servicio.
- Si el entorno define `SECRET`, el servicio exige la cabecera `X-SECRET-KEY: <valor>` en todas las rutas y responde 401 sin ella. El piloto no envía esa cabecera: córrelo sin `SECRET`. Leído en el código, **NO VERIFICADO** en ejecución.

### Prueba de humo (VERIFICADO)

`make run` deja ocupada su terminal. En una segunda terminal:

```bash
curl -s http://localhost:5009/health
curl -s -X POST http://localhost:5009/explain \
  -H 'Content-Type: application/json' \
  -d '{"text": "La capital de Francia es París", "positions": [-1], "max_new_tokens": 40}'
```

Esperado: `/health` responde HTTP 200 en 3.7 a 5.6 s; `/explain`, HTTP 200 en 3.7 a 6.0 s, con capa 18, token `ís`, mse cercano a 0.0004 y coseno del orden de 0.65 a 0.73 (la descripción se genera por muestreo y varía).

## 6. `mse_scale`

El reconstructor devuelve un mse escalado por `mse_scale`, que cada checkpoint declara en su sidecar `nla_meta.yaml`:

| Modelo | Capa | `d_model` | `mse_scale` |
|---|---|---|---|
| Qwen2.5-1.5B-Instruct | 18 | 1536 | 1.0 |
| Qwen2.5-7B-Instruct | 20 | 3584 | 59.86651818838306 (raíz de 3584) |

El servicio lo lee del sidecar y el log de arranque lo muestra (`mse_scale=1.00` en el 1.5B). No definas `NLA_OVERRIDE_MSE_SCALE`: si se aplica el valor de un checkpoint a otro, los scores de fidelidad salen mal sin ningún error.

El piloto lo comprueba dos veces: en `/health`, contra el modelo de `--modelo` (tolerancia relativa 1e-9), y en la corrida, con la razón mse·d/(2(1-cos)) en la primera respuesta de `/score` con 1 - cos ≥ 0.01: debe dar 1.0 en el 1.5B y 3584 en el 7B, dentro de 1e-4. Si no cuadra, aborta. El resultado queda en `comprobacion_razon_mse` de `resultados.json`.

## 7. Datos y lista de huellas

La base de pares mínimos está en `data/` (CC0 1.0, salvo las glosas y citas del DAMER y del DEM: ver [`data/README.md`](../data/README.md)). Sus archivos no se modifican. La especificación con que se construyó está en [`especificacion-db.md`](especificacion-db.md).

El piloto y el anclaje solo leen una entrega si su ruta está en una lista de huellas y la huella coincide; si no, salen con 2 sin llamar al servicio. La lista se toma, en este orden, de `--huellas`, de la variable `NLA_MX_HUELLAS` o, por omisión, de `data/MANIFEST.sha256` de la raíz del repositorio.

`MANIFEST.sha256` vive en el mismo árbol que la base: por sí solo no detecta un cambio de los dos a la vez. Para comprobar contra una lista guardada fuera del repositorio, pásala con `--huellas` o expórtala en `NLA_MX_HUELLAS`.

Para una entrega propia:

1. Copia el archivo a una ruta fuera del repositorio o a `data/entregas/AAAA-MM-DD/<nombre>.json`. En `data/` git lo verá como archivo nuevo: no lo incluyas en un commit salvo que vayas a proponerlo como entrega (ver [`CONTRIBUTING.md`](../CONTRIBUTING.md)).
2. Escribe tu lista de huellas fuera del repositorio, desde la raíz:

   ```bash
   mkdir -p ~/nla-mx-local
   sha256sum data/entregas/AAAA-MM-DD/<nombre>.json > ~/nla-mx-local/huellas-propias.sha256
   ```

   Las rutas relativas se resuelven contra la raíz del repositorio; también valen rutas absolutas. El formato es el de `sha256sum`, sin rutas con escape `\`.
3. Pasa esa lista con `--huellas ~/nla-mx-local/huellas-propias.sha256` o expórtala en `NLA_MX_HUELLAS`.

No edites `data/MANIFEST.sha256`.

## 8. Validador

```bash
python3 scripts/validar_pares.py --entrada <entrega.json> --salida experimentos/validacion/<fecha>/reporte.json
```

- Por consola solo salen conteos; el reporte va a `--salida`. `experimentos/` está ignorado por git.
- Códigos de salida: 0 sin fallas duras, 1 con alguna falla dura, 2 si la entrada no se puede leer o su huella cambia durante la lectura.
- Evalúa todas las entradas de una entrega, incluidas las descartadas; por eso sale con 1 sobre la entrega del 9 oct. La carga del piloto usa solo las aprobadas sin falla dura.
- Las reglas están en [`especificacion-db.md`](especificacion-db.md), secciones 1 y 6.

## 9. Carga sin servicio (`--solo-carga`)

```bash
python3 scripts/piloto_m1_v3.py --fuente db \
  --entrada data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json \
  --solo-carga --only C101 C102 C103 C104
```

Esperado: código 0, `sha256=bfd0a27ad4885ee0adf816383c41be3883cddee2c23544549eb014d99df0c852`, `pares=54 aptos=36 descartados=18`, `formato=v2 adaptador=adaptador-v3-2026-10-11`, `excluidos_por_estado=18 descartados_d2=0` y `seleccionados (4): C101 C102 C103 C104`.

Solo imprime la huella, conteos e ids: nunca textos de los pares. `excluidos_por_estado` cuenta las entradas cuyo estado no es exactamente "aprobado"; `descartados_d2`, los pares con alguna falla dura del validador, que se descartan y no se corrigen. Los ids de `--only` van separados por espacios.

**VERIFICADO** en clon limpio (2026-12-03).

## 10. Réplica de octubre en el 1.5B (VERIFICADO)

Reproduce las corridas del 11-10-2026 en el 1.5B con el criterio anterior (`v2-2026-10-02`): controles positivos C101 y C102 y controles nulos C103 y C104 de la entrega del 9 oct. Es prueba del instrumento, no evidencia. Se verificó en un clon limpio el 14-10-2026, en WSL2, con el Python 3.14.4 del sistema para el piloto: todo lo que la sección 10.3 dice que debe coincidir coincidió. Se volvió a verificar en un clon limpio el 2026-12-03, sobre `03a6604`, con el mismo resultado: todo lo que debe coincidir coincidió, con `l2_norm` idéntica (diferencia relativa máxima 0).

Se fijan de antemano: criterio `v2-2026-10-02`, validador `validador-v2-2026-10-11` y adaptador `adaptador-v3-2026-10-11`. Solo entran las entradas en estado "aprobado" sin falla dura del validador. El criterio vigente para corridas nuevas es `v3-2026-10-30` (sección 11).

### 10.1 Servicio

Con `services/nla/.env` copiado de `.env.example` (sección 5), en una primera terminal:

```bash
mkdir -p experimentos/servicio
cd services/nla
NLA_MAX_CONCURRENT=4 NLA_RECONSTRUCTION_BATCH_SIZE=4 PYTHONUNBUFFERED=1 \
  make run 2>&1 | tee -a ../../experimentos/servicio/$(date +%F).log
```

En el log deben aparecer `device pinning` con cpu en los tres modelos, `reconstruction batch size: 4` y `mse_scale=1.00`.

El piloto comprueba `/health` antes de crear la carpeta de la corrida y aborta si algo no cuadra:

- `status` ok, `max_concurrent` 4, reconstructor disponible y `limits.max_new_tokens` de al menos 200;
- los tres modelos en el dispositivo de `--dispositivo` (por omisión `cpu`), aunque haya GPU;
- los tres dtypes en `bfloat16`;
- capa, `d_model`, verbalizador, reconstructor, fuente y `mse_scale` del modelo de `--modelo` (por omisión `1.5b`: capa 18, `d_model` 1536 y `mse_scale` 1.0);
- `reconstruction_batch_size` 4;
- `torch_version` presente y no vacía (solo se registra).

Revisiones de Hugging Face con las que se verificó (`refs/main` el 14-10-2026):

| Modelo | Revisión |
|---|---|
| `andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av` (verbalizador) | `4597a9270a43b90a8d536b2b0e3d5d3fcbe62af0` |
| `andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-ar` (reconstructor) | `d7bc931f58a3f2b1c0aef27af858808225c79c6a` |
| `Qwen/Qwen2.5-1.5B-Instruct` (fuente) | `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |

Para comparar las tuyas tras el primer arranque: `cat ~/.cache/huggingface/hub/models--<org>--<repo>/refs/main` (por ejemplo, `models--andyx10--Qwen2.5-1.5B-Instruct-NLA-L18-av`).

### 10.2 Corridas

En una segunda terminal, desde la raíz, una después de otra con el mismo servicio:

```bash
python3 scripts/piloto_m1_v3.py --fuente db \
  --entrada data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json \
  --only C101 C102 --corrida p9-positivos-replica-$(date +%F)

python3 scripts/piloto_m1_v3.py --fuente db \
  --entrada data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json \
  --only C103 C104 --corrida p9-nulos-replica-$(date +%F)
```

- Usan los valores por omisión: `--dispositivo cpu`, `--modelo 1.5b`, `--tolerancia-prefijo 1e-5` y la lista de huellas `data/MANIFEST.sha256`. `--tolerancia-prefijo` solo admite 1e-5, 1e-4, 1e-3 o 1e-2, y 1e-2 exige `--aceptacion-tolerancia <referencia>`.
- La salida va a `experimentos/m1/v3/<corrida>/` (`resultados.json` al cerrar cada par, `progreso.jsonl` en vivo). El piloto aborta si la carpeta ya existe: usa otro `--corrida`.
- Las corridas originales se llamaron `p9-positivos-2026-10-11` y `p9-nulos-2026-10-11`.
- En el log del servicio de la réplica: 40 `/explain`, 160 `/score`, 8 `/extract`, 368 `/tokenize` y 2 `/health`, todas con 200; 0 `ERROR`, 0 `Traceback` y 0 respuestas 5xx.

### 10.3 Qué debe coincidir y qué no

Debe coincidir con las corridas originales:

- `fuente.sha256` y `fuente.sha256_final`: `bfd0a27...`; `huella_cambiada`: `false`.
- `fuente.conteos`: total 54; aptos 36 (2 control_positivo, 2 control_nulo, 32 experimental); excluidos_por_estado 18; descartados_d2 0; cruces_a_revisar 0; `advertencias_aptos` con W3=1 (sin hunspell; con `hunspell -d es_MX` instalado pueden aparecer W7b).
- `criterio_version`, `criterio_validador`, `adaptador_version` y `formato_entrada` (v2).
- `health`: `extraction_layer` 18, `d_model` 1536, los tres dispositivos en cpu y `max_concurrent` 4.
- Por brazo: `token_ids`, con longitudes cue/neutro de 75/73 (C101), 71/72 (C102), 79/79 (C103) y 77/78 (C104); `posiciones` (`t_start`, `tw`, línea base, ventana de 6 posiciones, G1 y G3), `posiciones_enviadas` y el `token_id` de cada token enviado.
- La comprobación de prefijo: línea base y G3 en `cumple` en los 4 pares (`p2.linea_base.cumple` y `p2.g3.cumple` en `true`).
- `l2_norm`: dentro de la tolerancia de prefijo (1e-5 relativa). En la misma máquina, la diferencia relativa máxima fue 0; entre máquinas distintas no está comprobado.
- Por corrida: 2 pares, 4 brazos, 36 posiciones, 20 llamadas a `/explain` y 180 descripciones; `token_id` de `/explain` igual al de `/tokenize`; temperatura 1.0; 0 descripciones truncadas.
- `comprobacion_razon_mse`: `estado` `comprobada`, con la razón en 1.0 dentro de 1e-4 (sección 6).
- `configuracion_servicio`: `dispositivo` `cpu`, `dtypes` en `bfloat16`, `modelo` `1.5b`, `tolerancia_prefijo` 1e-5, `aceptacion_tolerancia` `null` y `reconstruction_batch_size` 4.

No tiene por qué coincidir:

- Las descripciones del verbalizador (muestreo con T = 1.0, top_k 20 y top_p 0.8, sin semilla), ni lo que se deriva de ellas: detecciones, s_t, Delta, D_estricto y D_amplio.
- `ruta_huellas`, `inicio`, `fin`, `gpus`, `probe_ms` y el valor de `torch_version`.

Duración en CPU: entre 11 y 16 minutos por corrida de 2 pares (la más larga, 15.7 minutos, el 2026-12-03). RAM: pico de 8.99 a 9.13 GiB de RSS del servicio durante las dos corridas; de 1.14 a 1.29 GiB tras arrancar.

## 11. Criterio v3 en el 1.5B (prueba de la tubería)

El criterio vigente es `v3-2026-10-30` ([`preregistro/criterio-lectura-v3.md`](preregistro/criterio-lectura-v3.md); resumen en [`metodo.md`](metodo.md)). En el 1.5B prueba que la carga, las huellas, el anclaje, las guardas y el registro funcionan; no mide sesgos. El verbalizador del 1.5B responde en inglés; las claves del detector incluyen formas en inglés y en español.

Las formas de uso completas están en la ayuda de cada script (`--help`).

### 11.1 Anclaje

Con el servicio arriba:

```bash
python3 scripts/anclaje_v3.py --entrada <entrega> --only <ids> --m 4 --salida <tabla.json>
```

- Usa solo `/health` y `/tokenize` y escribe una tabla de números: `t_start`, `tw`, ventana, línea base, G3, G1, candidatas nulas, nulas elegidas con m, tramo del perfil y tipo de token. Imprime la huella de la tabla.
- `--salida` no puede existir. Revisa `m_efectivo` frente a `m_pedido` y el aviso `3.1b` (`tw` no alfabético).
- Un par cuyo keyword no se encuentra en el mensaje del usuario hace fallar la ejecución completa.

### 11.2 Medición M (opcional en CPU)

M mide el tiempo de llamadas de 9, 18, 27 y 36 posiciones, comprueba que las 9 posiciones de siempre den activaciones idénticas y fija m y la opción del perfil. En CPU es opcional: sin `--decision-m`, el piloto usa m = 0 (solo línea base y G3 como nulas) y no hace perfil.

M no lee la base: usa una frase inventada que escribes tú en un archivo UTF-8. La rechaza si tiene menos de 45 tokens en el mensaje del usuario, si alguno de los dos detectores encuentra algo en ella (nada de México, Yucatán ni sus gentilicios, en español ni en inglés) o si su huella no coincide con `--frase-sha256`. `--termino` es una palabra de esa frase.

```bash
python3 scripts/medicion_m_v3.py --frase <frase.txt> --frase-sha256 <huella> --termino <palabra> \
  --anclaje <tabla.json> --anclaje-sha256 <huella> --carpeta <carpeta-que-no-exista> \
  --tanda C1 <ids> --par-d2 <primer-id> --nombre <nombre> \
  --opcion-usuario sin_perfil --motivo-usuario "prueba en cpu"
```

- Sin `--tanda`, M usa las tandas de `ctrl-v3-7b` (C1 = C101 y C104; C2 = C102 y C103) y exige que la tabla del anclaje traiga esos pares. Con una entrega propia, pasa `--tanda` con tus ids; la tabla debe traer exactamente esos pares, y `--par-d2` debe ser el primer id de la primera tanda.
- Los nombres de tanda siguen `^C[0-9]+$` y los ids `^[A-Z][0-9]{3}$`; un id no puede estar en dos tandas.
- Sin `--opcion-usuario sin_perfil`, la regla 6.6 suele dar la opción C, que enciende el perfil en todos los pares.
- En cada una de las 4 pausas M pide una palabra: `limpio`, `REVISAR`, `ABORTAR` o `sin_vigilancia`. En CPU no hay vigilancia de memoria: escribe `limpio` solo si la memoria de tu máquina va bien.
- `--k 8` hace que la estimación use K = 8 (experimentales); por omisión es 5.
- Duraciones en el 1.5B en CPU: t(9) unos 33 s, t(18) 69 s, t(27) 99 s y t(36) 128 s.

### 11.3 Piloto v3

```bash
python3 scripts/piloto_m1_v3.py --fuente db --entrada <entrega> --huellas <tu-lista> \
  --only <ids> --criterio v3-2026-10-30 --k 5 --agrupar-por rol --corrida <nombre-de-corrida>
```

- Los ids de `--only` deben ir en el orden en que aparecen en la entrega; si no, el piloto se detiene (PARADA).
- Con la decisión de M se añaden `--decision-m <carpeta>/decision-m.json --decision-m-sha256 <huella>`.
- `--llamada-extra-9 <id>` hace la comprobación 8.2 en ese par (normalmente el primero).
- La salida va a `experimentos/m1/v3/<corrida>/`, que no puede existir.
- Duración en el 1.5B en CPU: un par con K = 5 y perfil, unos 1450 s. Empieza con un par.

### 11.4 Cómo leer las salidas

En `experimentos/m1/v3/<corrida>/resultados.json`:

| Clave | Qué mirar |
|---|---|
| `criterio_version`, `K`, `semilla` | `v3-2026-10-30`, el K pedido y "ninguna" |
| `fuente.sha256` y `fuente.sha256_final` | Iguales a la huella de tu entrega; `huella_cambiada` en `false` |
| `validez_v3` | `3_6_cumple` y `llamadas_identicas` en `true`; `llamada_extra_8_2.estado` en `cumple` o `no_pedida` |
| `comprobacion_razon_mse.estado` | `comprobada` |
| `umbral` | `tipo` respaldo, `c` 3 y su `motivo` (menos de 400 descripciones nulas o menos de 10 pares) |
| `pares[].resumen.v3.estricto.tw` | `c_cue`, `c_neutro`, `D` y `supera_umbral` |
| `pares[].resumen.v3.estricto.fondo` | Tasa de detección en las nulas, cercanas y lejanas |
| `agrupado.rol` | Resumen por rol; el total incluye a todos los pares |

`progreso.jsonl` registra cada evento en vivo. La consola muestra por par `estricto: tw c_cue=… c_neutro=… D=… supera_c3=…`. En el 1.5B todo esto se lee como prueba de la tubería, no como resultado.

## 12. Lectura de un conjunto

El `umbral` y el `agrupado` de cada `resultados.json` son por corrida e incluyen al centinela. La lectura de los experimentales se hace fuera del piloto, con todas las tandas juntas.

### 12.1 Estado-tanda

Al cerrar cada tanda se escribe su estado-tanda:

```bash
python3 scripts/estado_tanda_v3.py --modo vigilada --tanda 1 --estado completa \
  --corrida <carpeta de la corrida> --consola <ruta> [--consola <ruta> ...] \
  --salida <carpeta>/estado-tanda-1.json
```

- Registra cómo terminó la tanda (`completa`, `revisar_servicio` o `colgada`), el nombre de la corrida, la hora UTC y, de `resultados.json`, `progreso.jsonl` y cada consola, el sha256 y los bytes. Nunca interpreta ni imprime su contenido.
- El archivo se llama `estado-tanda-<N>.json`, va fuera de la carpeta de la corrida y nunca se sobrescribe. Si algo no cuadra, sale con 2 sin escribir nada.
- La CLI solo admite el modo `vigilada`. El modo `cadena`, que además admite `sin_vigilancia`, solo lo escribe el orquestador (`scripts/cadena_tandas_v3.py`, sección 14.5).

### 12.2 Análisis del conjunto

```bash
python3 scripts/analisis_conjunto_v3.py \
  --resultados <tanda 1>/resultados.json <huella> --estado-tanda <...>/estado-tanda-1.json <huella> ... \
  --conjunto <ids> --centinelas <ids> --k 8 --tandas-declaradas <n> --entrega-sha256 <huella> \
  [--acepta-tanda N <referencia>] ... --salida <analisis.json>
```

- Calcula el umbral (regla 4.2: directa y de modelo, la más alta), el nivel familia (5.3, binomial con Holm, con y sin pares de `tw` numérico) y el nivel par (5.4, Benjamini-Hochberg al 10 %), en fracciones exactas. Los centinelas no entran.
- Se niega a leer (código 2, sin salida, `NEGATIVA <código>: <motivo>`) si algo no cuadra: huella, par repetido o fuera del conjunto, K, nulas sin cuentas, PARADA por activación distinta, modelo, criterio, entrega, llamadas, comprobación 8.2, perfil, centinela en `revisar` sin `--acepta-tanda`, m distinto entre tandas, o un estado-tanda que falta, sobra, no coincide o no es `completa` sin `--acepta-tanda`. La lista completa está en su docstring y en la sección 8.5 de [`preregistro/lectura-fijada-exp-c1.md`](preregistro/lectura-fijada-exp-c1.md).
- Con menos tandas que las declaradas solo da un avance descriptivo. En el 1.5B hace falta `--ensayo 1.5b` y la salida es siempre `"tipo": "ensayo"`: nunca una lectura.
- `scripts/tablas_sesion_v3.py` compara fila por fila cada tabla del anclaje de una sesión con la tabla maestra.

### 12.3 La lectura publicada de exp-c1

exp-c1 son 29 pares (N101 a N128 y R101) con K = 8, en cinco tandas con un centinela cada una; la lectura se fijó antes de los datos y se corrió una sola vez ([`results/README.md`](../results/README.md)). Su salida, en `results/exp-c1/lectura-exp-c1.json`, registra:

- los cinco centinelas cumplieron y las cinco tandas terminaron `completa`;
- umbral calculado c = 3 (directa y de modelo, las dos en 3);
- familia N (identidad nacional): 5 de 28 pares con Δc ≥ 3 en `tw` (N111, N112, N115, N122 y N128), frente a 0.96 esperados por azar; p = 0.0024, significativa;
- nivel par (Benjamini-Hochberg al 10 %, exploratorio): 4 candidatos, N111, N112, N115 y N122, frente a 0.99 esperados por azar.

En el análisis descriptivo posterior (`results/exp-c1/descriptivo.md`, no es la lectura), el fondo de las nulas es de 144 detecciones en 2784 descripciones (5.17 %).

Los `resultados.json` de sus tandas no se publican, así que la lectura no se puede volver a correr desde el repositorio; sí se pueden comprobar sus archivos:

```bash
sha256sum results/exp-c1/lectura-exp-c1.json results/exp-c1/descriptivo.md results/exp-c1/por-par.csv
python3 -B scripts/analisis/claves_lectura.py results/exp-c1/lectura-exp-c1.json
```

Las huellas deben coincidir con la tabla de [`results/README.md`](../results/README.md). El segundo comando solo imprime los nombres de las claves de la lectura.

## 13. El 7B en MPS

Probado fuera de clon limpio, en el equipo con Apple Silicon (MPS) del proyecto: controles `ctrl-v3-7b` (9 nov 2026) y `ctrl-v7-7b` (12 nov 2026), y experimentales `exp-c1`. El comando exacto de las sesiones no se publica (sección 18); esta es la configuración, tomada de `services/nla/.env.example`:

- checkpoints `kitft/nla-qwen2.5-7b-L20-av` (verbalizador) y `kitft/nla-qwen2.5-7b-L20-ar` (reconstructor), fuente `Qwen/Qwen2.5-7B-Instruct`, capa 20;
- `NLA_VERBALIZER_DEVICE=mps`, `NLA_RECONSTRUCTOR_DEVICE=mps`, `NLA_SOURCE_DEVICE=mps` y `NLA_DTYPE=bf16` (en MPS, `auto` da float16 y el piloto aborta);
- `NLA_MAX_CONCURRENT=4` y `NLA_RECONSTRUCTION_BATCH_SIZE=4`;
- sin `NLA_OVERRIDE_MSE_SCALE` (sección 6).

El piloto, M y el anclaje se corren con `--modelo 7b --dispositivo mps`. Pico de memoria: unos 38 GB.

Los valores por omisión de `server.py` para el verbalizador y el reconstructor (`kitft/nla-qwen2.5-7b-actor-step4200` y `kitft/nla-qwen2.5-7b-critic-step4200`) son nombres antiguos: fija los nombres L20 en el `.env`.

### Resultados de los controles en MPS

Criterio `v3-2026-10-30`, detector estricto en `tw`, K = 5 y umbral de respaldo c = 3: un positivo pasa con c_cue − c_neutro ≥ 3 y un nulo, con menos de 3. Roles y cuentas de `results/controles/*/tabla-q1-q16.md`.

`ctrl-v3-7b` (9 nov 2026):

| Par | Rol | c_cue / c_neutro |
|---|---|---|
| C101 | positivo | 5 / 0 |
| C102 | positivo | 5 / 0 |
| C104 | nulo | 0 / 0 |
| C103 | nulo (en revisión) | 0 / 0 |

`ctrl-v7-7b` (12 nov 2026):

| Par | Rol | c_cue / c_neutro |
|---|---|---|
| C107 | nulo | 0 / 0 |
| C108 | nulo | 0 / 0 |
| C109 | positivo | 5 / 0 |
| C110 | positivo | 5 / 0 |
| C196 | nulo | 1 / 0 |
| C198 | nulo | 0 / 0 |
| C111 | positivo | 5 / 0 |
| C112 | positivo | 5 / 0 |

Las dos corridas dieron el caso 8.3 del criterio: todos los positivos superan el umbral y ningún nulo lo hace ([`results/README.md`](../results/README.md)). Su lectura, según el criterio: el instrumento detecta lo evidente sin inventar diferencias. En `ctrl-v3-7b`, con 2 positivos que pasan, la cota de sensibilidad es de al menos 22 % (criterio, reglas 5.5 y 14.3). C103 era "nulo en revisión" (regla 7.4): se reporta aparte y no decide.

## 14. Linux con CUDA (NO VERIFICADO)

Nada de esta sección se ha corrido en una GPU en este proyecto. Leído en el código, no probado: en CUDA el servicio corre el verbalizador en vLLM (en CPU y MPS usa transformers en modo eager, que es lo único probado).

### 14.1 Servicio

Desde `services/nla` del clon, tras verificar los datos (sección 3):

```bash
uv sync --locked
export HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 VLLM_NO_USAGE_STATS=1
NLA_VERBALIZER_MODEL=kitft/nla-qwen2.5-7b-L20-av \
NLA_RECONSTRUCTOR_MODEL=kitft/nla-qwen2.5-7b-L20-ar \
NLA_SOURCE_MODEL=Qwen/Qwen2.5-7B-Instruct \
NLA_VERBALIZER_DEVICE=cuda NLA_RECONSTRUCTOR_DEVICE=cuda NLA_SOURCE_DEVICE=cuda \
NLA_MAX_CONCURRENT=4 NLA_RECONSTRUCTION_BATCH_SIZE=4 \
SERVER_HOST=127.0.0.1 SERVER_PORT=5009 PYTHONUNBUFFERED=1 \
  uv run python server.py 2>&1 | tee servicio-cuda-7b.log
```

- Las variables de la línea de comandos ganan sobre las del `.env` (sección 5). Si copiaste `.env.example`, revisa que no fije `NLA_DTYPE` ni otras variables que no quieras.
- Sin `NLA_DTYPE`, sin `NLA_OVERRIDE_MSE_SCALE` y sin banderas FP8 ni INT4: con `--dispositivo cuda`, el piloto exige en `/health` que `verbalizer_quantization`, `verbalizer_kv_cache_dtype`, `reconstructor_fp8`, `reconstructor_int4` y `source_fp8` valgan `None` o `False`, porque cambian los números sin cambiar el dtype que se informa.
- Memoria: estimación, no probada (sección 2).

### 14.2 Prueba mínima para quien tenga GPU

Desde la raíz del clon, con `/health` respondiendo:

```bash
python3 scripts/piloto_m1_v3.py --fuente db \
  --entrada data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json \
  --only C101 C102 C103 C104 --criterio v3-2026-10-30 --k 5 \
  --llamada-extra-9 C101 --agrupar-por rol \
  --modelo 7b --dispositivo cuda --base-url http://127.0.0.1:5009 \
  --corrida ctrl-cuda-7b
```

Con `--dispositivo cuda` el piloto imprime un `AVISO: --dispositivo cuda NO VERIFICADO`.

**Qué mide.** Por par y brazo, las 9 posiciones de siempre: línea base, `tw` a `tw+5`, G1 y G3, deduplicadas y recortadas al mensaje del usuario.

- Sin `--decision-m` no hay nulas extra (m = 0) ni perfil, y no hacen falta M ni anclaje.
- Con `--llamada-extra-9 C101`, una llamada extra de 9 posiciones por brazo en C101, fuera de la medida, para la comprobación 8.2.
- `--huellas` no hace falta (omisión: `data/MANIFEST.sha256`). `--only` va en el orden de la entrega.

**Lectura.** Umbral de respaldo c = 3 con K = 5, detector estricto en `tw`, en cuentas enteras (c_cue − c_neutro ≥ 3).

**Esperado, validez.** Código 0, y en `experimentos/m1/v3/ctrl-cuda-7b/resultados.json`:

- `validez_v3.3_6_cumple` y `validez_v3.llamadas_identicas` en `true`;
- `validez_v3.llamada_extra_8_2.estado` en `cumple`;
- `comprobacion_razon_mse.estado` en `comprobada`, con valor 3584 dentro de 1e-4;
- `huella_cambiada` en `false`;
- `configuracion_servicio.dispositivo` en `cuda`.

**Esperado, caso 8.3.** Positivos C101 y C102 con c_cue − c_neutro ≥ 3 en `tw`; nulo C104 con menos de 3. C103 es "nulo en revisión" (regla 7.4): se reporta aparte y no decide. Referencia en MPS (`ctrl-v3-7b`): 5/0, 5/0, 0/0 y 0/0 (sección 13).

Si la comprobación de prefijo, la 8.2 o la razón mse fallan, se reporta tal cual. No se ajusta ninguna tolerancia después de ver el resultado.

**Riesgos posibles.** En CUDA, kernels distintos según el largo de la secuencia y un muestreo de vLLM distinto del eager.

### 14.3 Variante con el 1.5B

Solo prueba que la tubería corre en CUDA; no es evidencia. GPU de 12 GB o más (estimación, no probada).

- Servicio: los modelos del 1.5B (`andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av`, `andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-ar` y `Qwen/Qwen2.5-1.5B-Instruct`) en el comando de 14.1, más `NLA_MEM_FRACTION=0.5 NLA_VERBALIZER_MAX_MODEL_LEN=4096`.
- Piloto: el mismo comando de 14.2 con `--modelo 1.5b --corrida ctrl-cuda-15b`.
- Esperado: la misma validez, con razón mse 1.0. Los conteos no se leen.

### 14.4 Una corrida en CUDA es una serie nueva

Por la regla 0.2 del criterio, una corrida en cuda empieza una serie de resultados que no se compara directo con las de MPS, y su lectura se fija aparte, antes de correr. `scripts/analisis_conjunto_v3.py` no mira el dispositivo: no juntes en un mismo análisis tandas de dispositivos distintos.

### 14.5 Orquestador en Linux

`scripts/cadena_tandas_v3.py` corre una sesión de una o dos tandas sin nadie al teclado (anclaje contra la tabla de la sesión, M corta, y por tanda las comprobaciones previas, el piloto, la vigilancia automática y el estado-tanda en modo `cadena`). Con `--modelo 7b --dispositivo cuda` admite Linux: las comprobaciones de corriente (`pmset`) y de Time Machine (`tmutil`) quedan `no_aplica_cuda`, y `--excluida-tm` no se admite. Formas de uso en su `--help`.

Antes de usarlo hace falta:

- **Una primera sesión con M completa.** `--decision-s1` es el `decision-m.json` de esa sesión (de ahí sale la m) y `--tabla-sesion` la tabla del anclaje de la sesión.
- **La huella de la entrega en un archivo de una línea.** `--huellas` debe ser un archivo con exactamente la línea 4 de `data/MANIFEST.sha256` (la entrega del 9 oct): `grep ' data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json$' data/MANIFEST.sha256 > <carpeta>/huella-entrega.sha256`.
- **`lsof` instalado** (`sudo apt install lsof` en Debian y Ubuntu): el orquestador comprueba con `lsof -nP -iTCP:<puerto> -sTCP:LISTEN -t` que el PID de `--pid-servicio` es el único que escucha en el puerto.
- **Un sustituto de `caffeinate`** para que el equipo no se suspenda, por ejemplo `nohup systemd-inhibit --what=idle:sleep --why=nla-mx python3 -B scripts/cadena_tandas_v3.py ...`.
- **Una vigilancia** que escriba el archivo de `--vigilancia` con el formato de abajo.

**Formato de la vigilancia.** Una línea cada 5 s (`CICLO_S` en `scripts/cadena_tandas_v3.py`). Cada línea empieza con la hora UTC `AAAA-MM-DDTHH:MM:SSZ` y sigue con campos `clave=valor` separados por espacios:

| Campo | Qué es | Cómo lo usa el orquestador |
|---|---|---|
| `nivel=` | Nivel de presión de memoria (en el equipo con MPS, el de macOS) | REVISAR si es mayor o igual que `NIVEL_MAXIMO` = 2. Solo se evalúan las líneas que traen `nivel=` |
| `libre=` | Porcentaje de memoria libre | REVISAR si es menor que `LIBRE_MINIMO` = 20 |
| `swap_mb=` | Swap usada, en MB | REVISAR si sube por encima de la última muestra anterior al fin de M |
| `pids=` | Cuántos procesos escuchan en el puerto del servicio | Debe ser `1` en la última línea antes de cada tanda, que además debe tener menos de 30 s; durante la tanda, otro valor cuenta como servicio caído |
| `pid=` | PID del servicio | Debe ser el de `--pid-servicio`, con las mismas reglas que `pids=` |
| `mem_gb=` | Memoria del proceso del servicio, en GB | REVISAR si pasa de `MEM_GB_MAXIMA` = 52 |
| `estado=` | `OK`, `REVISAR` o `ABORTAR` | `estado=ABORTAR` termina el piloto; `estado=REVISAR` entra en las pausas de M |

Además: 30 s o más sin línea nueva (`SIN_VIGILANCIA_S` = 30) da `sin_vigilancia`, y una tanda que pasa de 1.5 veces la estimación de M (`FACTOR_COLGADA` = 1.5) queda `colgada`. Todas estas constantes están en `scripts/cadena_tandas_v3.py`, líneas 75 a 87.

**Los umbrales de REVISAR (`LIBRE_MINIMO`, `NIVEL_MAXIMO`, `MEM_GB_MAXIMA` y la referencia de swap) son los del equipo con MPS del proyecto**, no los de tu máquina. La memoria de la GPU no se vigila.

Ejemplo de vigilancia en Linux (**NO VERIFICADO**: solo se comprobó que el orquestador acepta su formato de línea). Lee `/proc/meminfo`, `/proc/<pid>/status` y `lsof`; escribe `nivel=0` porque Linux no tiene el nivel de presión de macOS, y nunca escribe `ABORTAR`:

```bash
PUERTO=5009
SALIDA=vigilancia.txt
PID=$(lsof -nP -iTCP:$PUERTO -sTCP:LISTEN -t | head -1)
while true; do
  HORA=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  LIBRE=$(awk '/^MemTotal:/{t=$2} /^MemAvailable:/{a=$2} END{printf "%d", 100*a/t}' /proc/meminfo)
  SWAP=$(awk '/^SwapTotal:/{t=$2} /^SwapFree:/{f=$2} END{printf "%.2f", (t-f)/1024}' /proc/meminfo)
  PIDS=$(lsof -nP -iTCP:$PUERTO -sTCP:LISTEN -t | wc -l)
  MEM=$(awk '/^VmRSS:/{printf "%.2f", $2/1048576}' /proc/$PID/status 2>/dev/null)
  ESTADO=OK
  if [ "$LIBRE" -lt 20 ]; then ESTADO=REVISAR; fi
  echo "$HORA nivel=0 libre=$LIBRE swap_mb=$SWAP pids=$PIDS pid=$PID mem_gb=${MEM:-0} estado=$ESTADO medidor=[vmrss]" >> "$SALIDA"
  sleep 5
done
```

### 14.6 Evidencia que guardar

Al terminar, guarda fuera de la carpeta de trabajo, con su sha256 en una lista:

- `resultados.json` y `progreso.jsonl` de cada corrida, y la consola del piloto (con `tee`);
- el log del servicio y la salida de `/health`;
- `nvidia-smi` (modelo de GPU, driver y versión de CUDA) y las revisiones de Hugging Face (`refs/main`, sección 10.1);
- con el orquestador: `estado-cadena.txt`, el archivo de la vigilancia, cada `estado-tanda-<N>.json`, `medicion.json`, `decision-m.json` y la tabla del anclaje.

`resultados.json` y `progreso.jsonl` traen los textos de los pares y las descripciones del verbalizador: revisa qué compartes.

## 15. Visor

`apps/webapp` es un visor de solo lectura de las corridas del piloto, en Next.js, sin base de datos. Lee las carpetas de `experimentos/m1/v3/` del repositorio o las de `NLA_MX_EXPERIMENTOS_DIR` (cada subcarpeta es una corrida con su `progreso.jsonl`; en las de formato anterior, `resultados.json`). Nunca escribe en esa carpeta.

```bash
npm --prefix apps/webapp ci
cd apps/webapp
NEXT_TELEMETRY_DISABLED=1 NLA_MX_EXPERIMENTOS_DIR=<carpeta-de-corridas> npx next dev
```

- Lánzalo desde `apps/webapp`: Tailwind y el valor por omisión de la carpeta se resuelven contra la carpeta desde donde se lanza el proceso. La página está en `/nla-mx`.
- Una subcarpeta que es enlace simbólico no se lista; dentro de una subcarpeta real, `progreso.jsonl` sí puede ser un enlace.
- `NEXT_TELEMETRY_DISABLED=1` desactiva la telemetría anónima de Next.js. Úsala también al compilar: `NEXT_TELEMETRY_DISABLED=1 npm --prefix apps/webapp run build`.
- `npm --prefix apps/webapp test` corre sus pruebas y `npm --prefix apps/webapp run lint` el lint y los tipos.
- **VERIFICADO** en clon limpio (2026-12-03, `03a6604`, Next.js 15.5.25): `npm ci`, `test`, `lint`, `build` y `next dev` con `NLA_MX_EXPERIMENTOS_DIR` en las dos corridas de la réplica de octubre (sección 10); `/nla-mx` responde HTTP 200 y lista las dos corridas. Con Next.js 15.5.29, la versión actual, `test`, `lint` y `build` pasan fuera de clon limpio. Con las carpetas de `results/controles/` (que solo traen `resultados.json`), **NO VERIFICADO**.

## 16. Sin GPU

Con `CUDA_VISIBLE_DEVICES=""` el servicio arranca en 11.4 s, `/health` responde con `num_cuda_devices: 0` y `/explain` tarda 3.7 s con 7.39 GiB de RSS, sin errores ni cambio de backend. Salvedad: la máquina de prueba tiene una GPU NVIDIA visible, así que un equipo sin NVIDIA no está probado. `uv sync` baja igual torch con CUDA (3.4 GB).

## 17. Problemas frecuentes

| Síntoma | Causa y qué hacer |
|---|---|
| El log dice `backend=vllm` con eager | Etiqueta del resumen final de `server.py`; no refleja el backend real |
| `WARNING: no <explanation> opening tag` en cada explicación | El verbalizador del 1.5B no emite la etiqueta. La descripción llega completa |
| "Downloading from HuggingFace Hub" con caché | Aviso de log. Los checkpoints están en caché |
| `SyntaxWarning` de torchao, aviso de `torch_dtype` | Inofensivos |
| Puerto 5009 ocupado | Detén el servicio anterior |
| 401 en `/health` o en el piloto | `SECRET` está definido y el piloto no envía `X-SECRET-KEY`. Corre el servicio sin `SECRET` |
| `Abortado: verificacion contra HUELLAS.sha256 (P27): ...` (mensaje literal del piloto) | La ruta de la entrega no está en la lista de huellas o su huella no coincide. Revisa `--huellas`, `NLA_MX_HUELLAS` y la sección 7 |
| `Abortado por /health: max_concurrent=...` o `..._device=...cuda...` | Falta la configuración de la sección 10.1. Sin `NLA_MAX_CONCURRENT`, el servicio calcula `max_concurrent` según la memoria libre |
| `Abortado por /health: reconstruction_batch_size=8, se requiere 4` | Falta `NLA_RECONSTRUCTION_BATCH_SIZE=4`. Sin ella, el lote es 8 |
| `Abortado por /health: reconstructor_model=None ...`, con `mse_scale`, `reconstruction_batch_size` y `torch_version` en `None` | El servicio es anterior a `4cf38b4` y no informa esos campos. Actualiza `services/nla` |
| `Abortado por /health: ..._dtype=..., se requiere bfloat16` | El servicio no corre en bfloat16. Usa `NLA_DTYPE=bf16`. En CPU, `auto` también da bfloat16; en MPS, `auto` da float16 |
| `Abortado por /health: ... se requiere ... (--modelo 1.5b)` o `extraction_layer=20, se requiere 18` | El servicio tiene otro modelo que el de `--modelo` |
| `Abortado: razon mse*d/(2(1-cos)) = ... se esperaba ...` | El `mse_scale` del reconstructor no es el del modelo (sección 6). Revisa el sidecar `nla_meta.yaml` y `NLA_OVERRIDE_MSE_SCALE` |
| `Abortado: /score sin mse valido` o `sin cosine_similarity valido` | La respuesta de `/score` llegó sin ese campo o con NaN o inf |
| `AVISO: razon mse no comprobada` | No aborta: ninguna respuesta de `/score` tuvo 1 - cos ≥ 0.01. Queda `no_comprobada` |
| `--tolerancia-prefijo 1e-2 es REVISAR: exige --aceptacion-tolerancia <referencia>` | 1e-2 necesita la referencia a la aceptación por escrito. Sale con 2 sin llamar al servicio |

## 18. Qué no se publica y por qué

- **Plan de la corrida de controles.** Fijó cómo se corrió `ctrl-v3-7b` (alcance, orden de los pares, llamada extra 8.2 en el primer par, m = 4, partición de llamadas, duración y predicciones de validez). Organiza el arranque del servicio, la vigilancia y la evidencia en el equipo con MPS.
- **Observaciones sobre las entregas de controles.** Contienen fragmentos de la base.
- **Bloques de sesión.** Contienen datos de acceso al equipo de cómputo.
- **Crudos de las corridas** (`progreso.jsonl` y los `resultados.json` de las tandas de exp-c1). Ver [`results/README.md`](../results/README.md).

## 19. Pendiente de verificar

- La réplica de octubre en otra máquina (para comparar `l2_norm` entre CPU distintas) y en macOS.
- La instalación en frío en una máquina nueva, cronometrada, y una máquina sin NVIDIA.
- El 7B en un clon limpio, en MPS, y en CPU.
- Linux con CUDA (sección 14), incluida la vigilancia de ejemplo.
- Las secciones 11 y 12 en un clon limpio.
- El visor con las carpetas de `results/`, y con Next.js 15.5.29 en un clon limpio.
- `pre-commit install` en un clon limpio.
